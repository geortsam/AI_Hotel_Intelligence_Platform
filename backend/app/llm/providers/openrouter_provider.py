"""The OpenRouter adapter: hosted models behind one OpenAI-compatible API (Stage MR; R2.3 reopened).

OpenRouter routes one request format to many model vendors, and several of its models are offered
at no cost (their ids end in ``:free``). That is what makes it the copilot's hosted option here:
a deployment with no GPU gets a working assistant without a paid plan. Which model is used is
``LLM_MODEL``; the default (`app.core.config.DEFAULT_MODELS`) is a free one that can call tools.

Like the other adapters, this module is translation and nothing else: no retry, no deadline of its
own, no structured-output validation and no budget -- `app.llm.boundary.GuardedChatModel` applies
all four once for every provider.

## The second module in `app.llm` that opens a connection itself

There is no SDK for this provider in the repository: the adapter speaks the documented HTTP API,
``POST /api/v1/chat/completions``, with the standard library's `urllib.request`, so the deployed
image gains no dependency. It is the second named exemption to the package's transport ban
(`tests/backend/test_llm_boundary.py`), as narrow as the first:

- **One endpoint.** The URL is a constant, https, on ``openrouter.ai``. Nothing in the settings
  can point it elsewhere: ``LLM_BASE_URL`` is refused beside this provider when the settings load.
- **No proxy.** The opener is built with an EMPTY `ProxyHandler`, so no proxy setting -- from the
  process environment or the operating system -- can route a request, and the key, elsewhere.
- **No redirect.** A 3xx is refused, not followed: a request carrying the key is never re-sent.
- **The key goes in one header.** ``Authorization: Bearer ...`` and nowhere else -- never in a
  URL, a body, a log line, an error or a diagnostic. TLS certificates are verified (the standard
  library's default context).

## Translation

Request: system turns join into one leading ``system`` message; an assistant turn that made calls
carries ``tool_calls`` with JSON-encoded arguments; a ``tool`` turn carries ``tool_call_id``.
``max_tokens`` is the request's output budget; ``temperature`` and ``seed`` are fixed for
repeatability. With thinking disabled (the default) ``reasoning: {"enabled": false}`` is sent:
reasoning tokens count against ``max_tokens``, and a budget spent thinking is an empty answer.

Response: ``choices[0].message.content`` is the text; ``reasoning`` is never text. Each tool call
becomes a `ToolCall`: the provider's id, else a deterministic ``call_<n>_<i>``. Arguments are
parsed as JSON; anything that is not then a JSON object becomes ``{}``, which the registry's
schema check refuses. A call cut off by the token limit, duplicate call ids, or an answer with
neither text nor calls is the invalid-response failure.

## Failures

A 429 is `LlmRateLimitedError` (never retried by the boundary). Any other non-2xx -- a bad key,
no credits, a model that is down -- a refused redirect, a timeout or any other transport fault is
`LlmUnavailableError`, as is a 200 that carries an ``error`` object or a choice that finished with
``error`` (OpenRouter reports a provider failing after the headers were sent that way). A body
that is not the documented shape, or exceeds `MAX_RESPONSE_BYTES`, is `LlmInvalidResponseError`
with an `InvalidResponseDiagnostics` reason -- never the body, the text or an argument.

What a real model answers, how well and how fast is NOT established by any test here; free
models also come and go, and their providers may keep what is sent to them.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Protocol

from app.llm.base import (
    RESPONSE_MODEL_KEY,
    ChatRequest,
    ChatResponse,
    FinishReason,
    Message,
    TokenUsage,
    ToolCall,
)
from app.llm.errors import (
    InvalidResponseDiagnostics,
    LlmError,
    LlmInvalidResponseError,
    LlmRateLimitedError,
    LlmUnavailableError,
    safe_completion_reason,
)

#: The provider's name for itself, reported on every response for attribution.
PROVIDER_NAME = "openrouter"

#: The one endpoint this adapter ever calls.
CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"

#: Supported `LLM_THINKING` values, as in the other adapters. The first is the default.
THINKING_MODES = ("disabled", "provider_default")

#: Why a thinking mode was refused. Fixed text, naming only the supported values.
INVALID_THINKING_MESSAGE = "LLM_THINKING must be one of: disabled, provider_default."

#: Why a missing key was refused. Fixed text.
MISSING_KEY_MESSAGE = "The openrouter provider needs LLM_API_KEY."

#: Sampling, fixed for repeatability: the same question over the same data, the same answer.
TEMPERATURE = 0.0
SEED = 7151

#: The largest response body read. Anything longer is refused as malformed, not truncated.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024

#: The HTTP status OpenRouter uses for a rate limit.
RATE_LIMITED_STATUS = 429


class Transport(Protocol):
    """Sends one JSON body with the given headers and returns the raw response body."""

    def post_json(
        self, url: str, body: bytes, timeout: float, headers: Mapping[str, str]
    ) -> bytes: ...


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the 3xx then surfaces as an `HTTPError` and is refused."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def build_direct_opener(*handlers: urllib.request.BaseHandler) -> urllib.request.OpenerDirector:
    """The only opener this adapter uses: no proxy from anywhere, and no redirect followed.

    Extra *handlers* exist for tests, which serve canned responses without a socket; they never
    replace the two rules above.
    """
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _RefuseRedirects(), *handlers
    )


class UrllibTransport:
    """POST over the direct opener. Adds no header of its own beyond the content type."""

    def __init__(self, opener: urllib.request.OpenerDirector | None = None) -> None:
        self._opener = opener if opener is not None else build_direct_opener()

    def post_json(self, url: str, body: bytes, timeout: float, headers: Mapping[str, str]) -> bytes:
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                **headers,
            },
        )
        with self._opener.open(request, timeout=timeout) as response:
            raw: bytes = response.read(MAX_RESPONSE_BYTES + 1)
        return raw


class OpenRouterChatModel:
    """A `ChatModel` backed by OpenRouter's chat completions API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        thinking: str = "disabled",
        transport: Transport | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError(MISSING_KEY_MESSAGE)
        if thinking not in THINKING_MODES:
            raise ValueError(INVALID_THINKING_MESSAGE)
        self._api_key = api_key.strip()
        self._model = model
        self._thinking = thinking
        self._transport: Transport = transport if transport is not None else UrllibTransport()

    def __repr__(self) -> str:
        """Names the model and never the key, so a debugger or a log of the object shows no
        secret."""
        return f"OpenRouterChatModel(model={self._model!r})"

    # --- the protocol -------------------------------------------------------------------------

    def complete(self, request: ChatRequest) -> ChatResponse:
        """One call. No retry, no deadline of its own, no validation -- the boundary owns them."""
        body = json.dumps(self.payload(request), ensure_ascii=False).encode("utf-8")
        headers = {"Authorization": f"Bearer {self._api_key}"}
        started = time.perf_counter()
        try:
            raw = self._transport.post_json(
                CHAT_COMPLETIONS_URL, body, request.budget.timeout_seconds, headers
            )
        except urllib.error.HTTPError as failure:
            if failure.code == RATE_LIMITED_STATUS:
                raise LlmRateLimitedError() from failure
            # Any other non-2xx -- a refused redirect included: the service answered, not usefully.
            raise LlmUnavailableError() from failure
        except Exception as failure:
            # Refused or dropped connection, timeout, a truncated read: the declared failure.
            raise LlmUnavailableError() from failure
        elapsed_ms = (time.perf_counter() - started) * 1000

        if len(raw) > MAX_RESPONSE_BYTES:
            raise _rejection("oversized_response")
        return self._response(request, self._decode(raw), elapsed_ms)

    # --- request ------------------------------------------------------------------------------

    def payload(self, request: ChatRequest) -> dict[str, Any]:
        """The exact JSON body sent for *request*. Public so a test can pin it."""
        body: dict[str, Any] = {
            "model": self._model,
            "messages": self._messages(request.messages),
            "max_tokens": request.budget.max_output_tokens,
            "temperature": TEMPERATURE,
            "seed": SEED,
            "stream": False,
        }
        if self._thinking == "disabled":
            body["reasoning"] = {"enabled": False}
        if request.tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": dict(spec.input_schema),
                    },
                }
                for spec in request.tools
            ]
        return body

    @staticmethod
    def _messages(messages: tuple[Message, ...]) -> list[dict[str, Any]]:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        out: list[dict[str, Any]] = [{"role": "system", "content": system}] if system else []
        asked: set[str] = set()
        for m in messages:
            if m.role == "system":
                continue
            if m.role == "assistant" and m.tool_calls:
                asked.update(call.id for call in m.tool_calls)
                out.append(
                    {
                        "role": "assistant",
                        "content": m.content or None,
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.name,
                                    "arguments": json.dumps(
                                        dict(call.arguments), ensure_ascii=False
                                    ),
                                },
                            }
                            for call in m.tool_calls
                        ],
                    }
                )
            elif m.role == "tool":
                if m.tool_call_id not in asked:
                    # The loop always sends a result after the call it answers; one that names
                    # no earlier call is a programming error, not something to guess around.
                    raise ValueError("A tool result names no earlier call in this request.")
                out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
            else:
                out.append({"role": m.role, "content": m.content})
        return out

    # --- response -----------------------------------------------------------------------------

    @staticmethod
    def _decode(raw: bytes) -> Mapping[str, Any]:
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as malformed:
            raise _rejection("malformed_json") from malformed
        if not isinstance(body, dict):
            raise _rejection("malformed_structure")
        if "error" in body:
            # A 200 that is a failure: the upstream model failed after the headers were sent.
            raise _upstream_failure(body.get("error"))
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise _rejection("malformed_structure", body)
        choice = choices[0]
        if "error" in choice or choice.get("finish_reason") == "error":
            raise _upstream_failure(choice.get("error"))
        if not isinstance(choice.get("message"), dict):
            raise _rejection("malformed_structure", body)
        return body

    def _response(
        self, request: ChatRequest, body: Mapping[str, Any], elapsed_ms: float
    ) -> ChatResponse:
        choice: Mapping[str, Any] = body["choices"][0]
        message: Mapping[str, Any] = choice["message"]
        text = message.get("content") or ""
        if not isinstance(text, str):
            raise _rejection("non_string_text", body)

        try:
            calls = self._calls(message.get("tool_calls"), turn=len(request.messages))
        except LlmInvalidResponseError as rejected:
            raise LlmInvalidResponseError(
                diagnostics=replace(
                    rejected.diagnostics,
                    completion_reason=safe_completion_reason(choice.get("finish_reason")),
                    output_tokens=_reported(_usage(body).get("completion_tokens")),
                    has_text=bool(text),
                )
            ) from rejected

        finish = choice.get("finish_reason")
        if calls and finish == "length":
            # Cut off while writing a call: its arguments may be truncated.
            raise _rejection(
                "length_with_tool_calls",
                body,
                tool_calls_parsed=len(calls),
                has_tool_calls=True,
                has_text=bool(text),
            )
        if not text and not calls:
            raise _rejection(
                "empty_response", body, tool_calls_parsed=0, has_tool_calls=False, has_text=False
            )

        usage = _usage(body)
        returned = body.get("model")
        named = returned if isinstance(returned, str) and returned else None
        return ChatResponse(
            text=text,
            parsed=None,
            usage=TokenUsage(
                input_tokens=_count(usage.get("prompt_tokens")),
                output_tokens=_count(usage.get("completion_tokens")),
            ),
            latency_ms=elapsed_ms,
            provider=PROVIDER_NAME,
            model=named or self._model,
            finish_reason=_finish_reason(finish, bool(calls)),
            prompt_id=request.prompt_id,
            prompt_version=request.prompt_version,
            tool_calls=calls,
            diagnostics={} if named is None else {RESPONSE_MODEL_KEY: named},
        )

    @staticmethod
    def _calls(raw: object, *, turn: int) -> tuple[ToolCall, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, list):
            raise _rejection("malformed_tool_calls", has_tool_calls=True)
        calls: list[ToolCall] = []
        for index, entry in enumerate(raw):
            function = entry.get("function") if isinstance(entry, dict) else None
            if not isinstance(function, dict):
                raise _rejection(
                    "malformed_tool_calls", tool_calls_parsed=len(calls), has_tool_calls=True
                )
            name = function.get("name")
            if not isinstance(name, str) or not name:
                raise _rejection(
                    "malformed_tool_calls", tool_calls_parsed=len(calls), has_tool_calls=True
                )
            given = entry.get("id")
            call_id = given if isinstance(given, str) and given else f"call_{turn}_{index}"
            calls.append(
                ToolCall(id=call_id, name=name, arguments=_arguments(function.get("arguments")))
            )
        if len({call.id for call in calls}) != len(calls):
            raise _rejection(
                "duplicate_tool_call_ids", tool_calls_parsed=len(calls), has_tool_calls=True
            )
        return tuple(calls)


def _usage(body: Mapping[str, Any]) -> Mapping[str, Any]:
    usage = body.get("usage")
    return usage if isinstance(usage, dict) else {}


def _upstream_failure(error: object) -> LlmError:
    """The declared failure for an ``error`` object in a 200: a rate limit, or unavailable.

    Only the numeric code is read; the message -- which may quote the request -- never is.
    """
    code = error.get("code") if isinstance(error, dict) else None
    if code == RATE_LIMITED_STATUS:
        return LlmRateLimitedError()
    return LlmUnavailableError()


def _reported(raw: object) -> int | None:
    """A count the provider reported, or `None` when it reported none -- never a default."""
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0 else None


def _rejection(
    reason: str,
    body: Mapping[str, Any] | None = None,
    *,
    tool_calls_parsed: int | None = None,
    has_tool_calls: bool | None = None,
    has_text: bool | None = None,
) -> LlmInvalidResponseError:
    """The declared failure for *reason*, with what the parsed *body* safely says: its finish
    reason if it is a short identifier, and its output-token count. No content."""
    finish: object = None
    if body is not None:
        choices = body.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            finish = choices[0].get("finish_reason")
    return LlmInvalidResponseError(
        diagnostics=InvalidResponseDiagnostics(
            reason=reason,
            provider=PROVIDER_NAME,
            completion_reason=None if body is None else safe_completion_reason(finish),
            output_tokens=None
            if body is None
            else _reported(_usage(body).get("completion_tokens")),
            tool_calls_parsed=tool_calls_parsed,
            has_tool_calls=has_tool_calls,
            has_text=has_text,
        )
    )


def _arguments(raw: object) -> dict[str, Any]:
    """An argument object, or `{}` -- which the registry's schema check then refuses."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except ValueError:
            return {}
    return dict(raw) if isinstance(raw, dict) else {}


def _count(raw: object) -> int:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0 else 0


def _finish_reason(finish: object, has_calls: bool) -> FinishReason:
    if has_calls:
        return "tool_use"
    if finish == "stop":
        return "stop"
    if finish == "length":
        return "length"
    if finish == "content_filter":
        return "content_filter"
    return "unknown"


__all__ = [
    "CHAT_COMPLETIONS_URL",
    "INVALID_THINKING_MESSAGE",
    "MAX_RESPONSE_BYTES",
    "MISSING_KEY_MESSAGE",
    "PROVIDER_NAME",
    "SEED",
    "TEMPERATURE",
    "THINKING_MODES",
    "OpenRouterChatModel",
    "Transport",
    "UrllibTransport",
    "build_direct_opener",
]
