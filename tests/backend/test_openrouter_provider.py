"""Stage MR: the OpenRouter adapter, its settings and its factory wiring -- all OFFLINE.

No test here reaches a socket, let alone openrouter.ai: every socket is refused and recorded, and
a test fails at teardown if any attempt was made. The adapter's transport is either a stand-in
(`FakeTransport`) or the REAL `urllib` opener with an in-memory HTTPS handler
(`CannedHTTPSHandler`) that answers without a connection -- so the request building, the header
placement, the proxy policy and the redirect refusal are exercised through the standard library.

Nothing here establishes how a real hosted model answers: tool choice, accuracy and latency of
the default free model remain unverified until a run with a real key.
"""

from __future__ import annotations

import email.message
import io
import json
import socket
import urllib.error
import urllib.request
import urllib.response
from collections.abc import Iterator
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.config import (
    DEFAULT_MODELS,
    IMPLICIT_PROVIDER_REFUSAL,
    LLM_BASE_URL_WITH_OPENROUTER_REFUSAL,
    Settings,
)
from app.llm.base import Budget, ChatRequest, Message, ToolCall, ToolSpec
from app.llm.boundary import GuardedChatModel
from app.llm.errors import LlmInvalidResponseError, LlmRateLimitedError, LlmUnavailableError
from app.llm.factory import build_chat_model
from app.llm.providers.openrouter_provider import (
    CHAT_COMPLETIONS_URL,
    MAX_RESPONSE_BYTES,
    MISSING_KEY_MESSAGE,
    PROVIDER_NAME,
    OpenRouterChatModel,
    UrllibTransport,
    build_direct_opener,
)

MODEL = "nvidia/nemotron-3.5-super-vl:free"
KEY = "sk-or-test-key-never-a-real-one-3c9e"

KPI_TOOL = ToolSpec(
    name="get_hotel_kpis",
    description="Occupancy and room nights for a period.",
    input_schema={
        "type": "object",
        "properties": {"date_from": {"type": "string"}, "date_to": {"type": "string"}},
        "required": ["date_from", "date_to"],
        "additionalProperties": False,
    },
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Sockets refused AND recorded, as in `test_llm_boundary.py` (R2.7A)."""
    attempts: list[str] = []

    def refuse(*args: object, **kwargs: object) -> None:
        attempts.append(repr(args[:1]))
        raise AssertionError("a test attempted to open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    yield
    assert attempts == [], f"a test attempted to open a socket: {attempts}"


@pytest.fixture(autouse=True)
def no_ambient_llm_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The parent shell must not decide a default under test."""
    for name in (
        "LLM_ENABLED",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "LLM_API_KEY",
        "LLM_BASE_URL",
        "LLM_THINKING",
        "HTTPS_PROXY",
        "https_proxy",
        "ALL_PROXY",
    ):
        monkeypatch.delenv(name, raising=False)


# --- helpers -----------------------------------------------------------------------------------


def ask(*extra: Message, tools: tuple[ToolSpec, ...] = (KPI_TOOL,)) -> ChatRequest:
    return ChatRequest(
        prompt_id="mr.openrouter",
        prompt_version="1",
        messages=(
            Message(role="system", content="Answer from tool results only."),
            Message(role="user", content="What was occupancy in May 2026?"),
            *extra,
        ),
        budget=Budget(timeout_seconds=42.0, max_output_tokens=777),
        tools=tools,
    )


def answer(
    content: str | None = "",
    *,
    tool_calls: list[dict[str, Any]] | None = None,
    finish_reason: str = "stop",
    model: str | None = MODEL,
    usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A chat completions response body, as the OpenRouter documentation describes it."""
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    body: dict[str, Any] = {
        "id": "gen-1",
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": message}],
        "usage": usage if usage is not None else {"prompt_tokens": 321, "completion_tokens": 45},
    }
    if model is not None:
        body["model"] = model
    return body


def call(name: str = "get_hotel_kpis", arguments: Any = None, call_id: str | None = "c1") -> dict:
    entry: dict[str, Any] = {
        "type": "function",
        "function": {
            "name": name,
            "arguments": json.dumps({"date_from": "2026-05-01", "date_to": "2026-05-31"})
            if arguments is None
            else arguments,
        },
    }
    if call_id is not None:
        entry["id"] = call_id
    return entry


class FakeTransport:
    """Answers in order and keeps every request: URL, decoded body, timeout and headers."""

    def __init__(self, *replies: dict[str, Any] | bytes | BaseException) -> None:
        self._replies = list(replies)
        self.sent: list[tuple[str, dict[str, Any], float, dict[str, str]]] = []

    def post_json(self, url: str, body: bytes, timeout: float, headers: Any) -> bytes:
        self.sent.append((url, json.loads(body), timeout, dict(headers)))
        reply = self._replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, bytes) else json.dumps(reply).encode("utf-8")


def adapter(*replies: Any, **kwargs: Any) -> tuple[OpenRouterChatModel, FakeTransport]:
    transport = FakeTransport(*replies)
    return OpenRouterChatModel(api_key=KEY, model=MODEL, transport=transport, **kwargs), transport


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        CHAT_COMPLETIONS_URL, code, "refused", email.message.Message(), None
    )


class CannedHTTPSHandler(urllib.request.HTTPSHandler):
    """Serves canned responses INSIDE urllib, with no socket. Records each request it sees."""

    def __init__(self, *replies: tuple[int, dict[str, str], bytes]) -> None:
        super().__init__()
        self._replies = list(replies)
        self.seen: list[urllib.request.Request] = []

    def https_open(self, req: urllib.request.Request) -> urllib.response.addinfourl:  # type: ignore[override]
        self.seen.append(req)
        status, headers, body = self._replies.pop(0)
        message = email.message.Message()
        for name, value in headers.items():
            message[name] = value
        response = urllib.response.addinfourl(io.BytesIO(body), message, req.full_url, status)
        response.msg = "canned"  # type: ignore[attr-defined]
        return response


def enabled(**overrides: Any) -> Settings:
    return Settings(_env_file=None, environment="test", llm_enabled=True, **overrides)


# --- settings ----------------------------------------------------------------------------------


def test_the_default_model_is_free() -> None:
    assert DEFAULT_MODELS["openrouter"] == MODEL
    assert MODEL.endswith(":free")
    settings = Settings(_env_file=None, llm_provider="openrouter")
    assert settings.effective_llm_model == MODEL


def test_an_explicit_model_wins() -> None:
    settings = Settings(
        _env_file=None, llm_provider="openrouter", llm_model="google/gemma-4-31b-it:free"
    )

    assert settings.effective_llm_model == "google/gemma-4-31b-it:free"


def test_an_enabled_openrouter_copilot_needs_a_key() -> None:
    with pytest.raises(ValidationError, match="LLM_API_KEY is not set"):
        enabled(llm_provider="openrouter")


def test_a_whitespace_key_counts_as_none() -> None:
    with pytest.raises(ValidationError, match="LLM_API_KEY is not set"):
        enabled(llm_provider="openrouter", llm_api_key="   ")


def test_a_disabled_openrouter_copilot_needs_nothing() -> None:
    assert Settings(_env_file=None, llm_provider="openrouter").llm_enabled is False


def test_a_base_url_beside_openrouter_is_refused_and_not_echoed() -> None:
    with pytest.raises(ValidationError) as refused:
        enabled(
            llm_provider="openrouter",
            llm_api_key=KEY,
            llm_base_url="https://gateway.example.test/secret-path",
        )

    assert LLM_BASE_URL_WITH_OPENROUTER_REFUSAL in str(refused.value)
    assert "secret-path" not in LLM_BASE_URL_WITH_OPENROUTER_REFUSAL


def test_a_key_without_a_provider_is_still_refused_and_names_openrouter() -> None:
    with pytest.raises(ValidationError) as refused:
        enabled(llm_api_key=KEY)

    assert IMPLICIT_PROVIDER_REFUSAL in str(refused.value)
    assert "openrouter" in IMPLICIT_PROVIDER_REFUSAL


# --- the factory --------------------------------------------------------------------------------


def test_the_factory_builds_the_openrouter_adapter_behind_the_guard() -> None:
    guarded = build_chat_model(enabled(llm_provider="openrouter", llm_api_key=KEY))

    assert isinstance(guarded, GuardedChatModel)
    inner = guarded._inner
    assert isinstance(inner, OpenRouterChatModel)


def test_the_adapter_refuses_an_empty_key_itself() -> None:
    with pytest.raises(ValueError, match=MISSING_KEY_MESSAGE):
        OpenRouterChatModel(api_key=" ", model=MODEL)


def test_the_adapter_refuses_an_unknown_thinking_mode() -> None:
    with pytest.raises(ValueError, match="LLM_THINKING"):
        OpenRouterChatModel(api_key=KEY, model=MODEL, thinking="maximum")


def test_the_key_is_not_in_the_adapters_repr() -> None:
    assert KEY not in repr(OpenRouterChatModel(api_key=KEY, model=MODEL))


# --- the request ----------------------------------------------------------------------------------


def test_the_request_goes_to_the_one_fixed_endpoint_with_the_budget_as_timeout() -> None:
    model, transport = adapter(answer("42%"))
    model.complete(ask())

    url, _body, timeout, _headers = transport.sent[0]
    assert url == CHAT_COMPLETIONS_URL == "https://openrouter.ai/api/v1/chat/completions"
    assert timeout == 42.0


def test_the_key_travels_only_in_the_authorization_header() -> None:
    model, transport = adapter(answer("42%"))
    model.complete(ask())

    url, body, _timeout, headers = transport.sent[0]
    assert headers == {"Authorization": f"Bearer {KEY}"}
    assert KEY not in url
    assert KEY not in json.dumps(body)


def test_the_payload_is_pinned() -> None:
    model, transport = adapter(answer("42%"))
    model.complete(ask())

    body = transport.sent[0][1]
    assert body == {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Answer from tool results only."},
            {"role": "user", "content": "What was occupancy in May 2026?"},
        ],
        "max_tokens": 777,
        "temperature": 0.0,
        "seed": 7151,
        "stream": False,
        "reasoning": {"enabled": False},
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "get_hotel_kpis",
                    "description": "Occupancy and room nights for a period.",
                    "parameters": dict(KPI_TOOL.input_schema),
                },
            }
        ],
    }


def test_provider_default_thinking_sends_no_reasoning_parameter() -> None:
    model, transport = adapter(answer("42%"), thinking="provider_default")
    model.complete(ask())

    assert "reasoning" not in transport.sent[0][1]


def test_a_request_without_tools_offers_none() -> None:
    model, transport = adapter(answer("42%"))
    model.complete(ask(tools=()))

    assert "tools" not in transport.sent[0][1]


def test_a_tool_exchange_is_replayed_in_the_openai_shape() -> None:
    made = ToolCall(id="c1", name="get_hotel_kpis", arguments={"date_from": "2026-05-01"})
    model, transport = adapter(answer("Occupancy was 61%."))
    model.complete(
        ask(
            Message(role="assistant", content="", tool_calls=(made,)),
            Message(role="tool", content='{"occupancy": 0.61}', tool_call_id="c1"),
        )
    )

    messages = transport.sent[0][1]["messages"]
    assert messages[2] == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "c1",
                "type": "function",
                "function": {"name": "get_hotel_kpis", "arguments": '{"date_from": "2026-05-01"}'},
            }
        ],
    }
    assert messages[3] == {"role": "tool", "tool_call_id": "c1", "content": '{"occupancy": 0.61}'}


def test_a_tool_result_for_no_earlier_call_is_a_programming_error() -> None:
    model, _transport = adapter(answer("x"))

    with pytest.raises(ValueError, match="no earlier call"):
        model.complete(ask(Message(role="tool", content="{}", tool_call_id="ghost")))


# --- the response ---------------------------------------------------------------------------------


def test_a_text_answer_is_translated() -> None:
    model, _transport = adapter(answer("Occupancy was 61%."))
    response = model.complete(ask())

    assert response.text == "Occupancy was 61%."
    assert response.tool_calls == ()
    assert response.finish_reason == "stop"
    assert (response.usage.input_tokens, response.usage.output_tokens) == (321, 45)
    assert response.provider == PROVIDER_NAME == "openrouter"
    assert response.model == MODEL
    assert (response.prompt_id, response.prompt_version) == ("mr.openrouter", "1")


def test_tool_calls_are_translated_with_their_arguments_parsed() -> None:
    model, _transport = adapter(answer(None, tool_calls=[call()], finish_reason="tool_calls"))
    response = model.complete(ask())

    assert response.finish_reason == "tool_use"
    assert response.tool_calls == (
        ToolCall(
            id="c1",
            name="get_hotel_kpis",
            arguments={"date_from": "2026-05-01", "date_to": "2026-05-31"},
        ),
    )


def test_a_call_without_an_id_gets_a_deterministic_one() -> None:
    model, _transport = adapter(answer(None, tool_calls=[call(call_id=None)]))
    response = model.complete(ask())

    assert response.tool_calls[0].id == "call_2_0"


@pytest.mark.parametrize("arguments", ["not json", "[1, 2]", ""])
def test_arguments_that_are_not_an_object_become_empty(arguments: str) -> None:
    model, _transport = adapter(answer(None, tool_calls=[call(arguments=arguments)]))

    assert model.complete(ask()).tool_calls[0].arguments == {}


def test_missing_usage_counts_as_zero() -> None:
    body = answer("ok")
    del body["usage"]
    model, _transport = adapter(body)

    usage = model.complete(ask()).usage
    assert (usage.input_tokens, usage.output_tokens) == (0, 0)


@pytest.mark.parametrize(
    ("finish", "expected"),
    [
        ("stop", "stop"),
        ("length", "length"),
        ("content_filter", "content_filter"),
        ("odd", "unknown"),
    ],
)
def test_finish_reasons_are_normalised(finish: str, expected: str) -> None:
    model, _transport = adapter(answer("partial", finish_reason=finish))

    assert model.complete(ask()).finish_reason == expected


# --- invalid responses ----------------------------------------------------------------------------


def rejected_reason(reply: Any) -> str:
    model, _transport = adapter(reply)
    with pytest.raises(LlmInvalidResponseError) as rejected:
        model.complete(ask())
    return rejected.value.diagnostics.reason


def test_malformed_json_is_rejected() -> None:
    assert rejected_reason(b"{not json") == "malformed_json"


def test_a_body_that_is_not_an_object_is_rejected() -> None:
    assert rejected_reason(b"[]") == "malformed_structure"


@pytest.mark.parametrize("choices", [None, [], ["text"], [{"finish_reason": "stop"}]])
def test_a_body_without_a_usable_choice_is_rejected(choices: Any) -> None:
    assert rejected_reason({"choices": choices}) == "malformed_structure"


def test_non_string_content_is_rejected() -> None:
    assert rejected_reason(answer([{"type": "text", "text": "x"}])) == "non_string_text"  # type: ignore[arg-type]


def test_an_answer_with_neither_text_nor_calls_is_rejected() -> None:
    assert rejected_reason(answer("")) == "empty_response"


def test_a_call_cut_off_by_the_token_limit_is_rejected() -> None:
    assert rejected_reason(answer(None, tool_calls=[call()], finish_reason="length")) == (
        "length_with_tool_calls"
    )


def test_duplicate_call_ids_are_rejected() -> None:
    assert rejected_reason(answer(None, tool_calls=[call(), call()])) == "duplicate_tool_call_ids"


@pytest.mark.parametrize("entry", [["x"], [{"id": "c1"}], [{"function": {"name": ""}}]])
def test_malformed_calls_are_rejected(entry: Any) -> None:
    assert rejected_reason(answer(None, tool_calls=entry)) == "malformed_tool_calls"


def test_an_oversized_body_is_rejected_not_truncated() -> None:
    assert rejected_reason(b" " * (MAX_RESPONSE_BYTES + 1)) == "oversized_response"


def test_a_rejection_carries_no_content() -> None:
    model, _transport = adapter(answer(None, tool_calls=[call(), call()]))
    with pytest.raises(LlmInvalidResponseError) as rejected:
        model.complete(ask())

    rendered = repr(rejected.value.diagnostics) + str(rejected.value)
    assert "2026-05-01" not in rendered
    assert KEY not in rendered


# --- failures ----------------------------------------------------------------------------------


def test_a_429_is_a_rate_limit() -> None:
    model, _transport = adapter(http_error(429))

    with pytest.raises(LlmRateLimitedError):
        model.complete(ask())


@pytest.mark.parametrize("code", [400, 401, 402, 403, 408, 500, 502, 503])
def test_any_other_status_is_unavailable(code: int) -> None:
    model, _transport = adapter(http_error(code))

    with pytest.raises(LlmUnavailableError):
        model.complete(ask())


def test_a_transport_fault_is_unavailable() -> None:
    model, _transport = adapter(TimeoutError("slow"))

    with pytest.raises(LlmUnavailableError):
        model.complete(ask())


def test_a_200_carrying_an_error_is_unavailable() -> None:
    model, _transport = adapter({"error": {"code": 502, "message": "upstream said no"}})

    with pytest.raises(LlmUnavailableError) as failed:
        model.complete(ask())
    assert "upstream said no" not in str(failed.value)


def test_a_200_carrying_a_rate_limit_error_is_a_rate_limit() -> None:
    model, _transport = adapter({"error": {"code": 429, "message": "slow down"}})

    with pytest.raises(LlmRateLimitedError):
        model.complete(ask())


def test_a_choice_that_finished_with_an_error_is_unavailable() -> None:
    model, _transport = adapter(answer("partial", finish_reason="error"))

    with pytest.raises(LlmUnavailableError):
        model.complete(ask())


# --- the real urllib transport, without a socket -------------------------------------------------


def test_the_real_transport_sends_https_post_with_json_and_the_bearer_header() -> None:
    handler = CannedHTTPSHandler(
        (200, {"Content-Type": "application/json"}, json.dumps(answer("ok")).encode())
    )
    model = OpenRouterChatModel(
        api_key=KEY, model=MODEL, transport=UrllibTransport(build_direct_opener(handler))
    )

    assert model.complete(ask()).text == "ok"
    (sent,) = handler.seen
    assert sent.full_url == CHAT_COMPLETIONS_URL
    assert sent.get_method() == "POST"
    assert sent.get_header("Authorization") == f"Bearer {KEY}"
    assert sent.get_header("Content-type") == "application/json"


def test_the_opener_ignores_every_proxy_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    """With proxy variables set, a DEFAULT opener would route through them (shown first); the
    adapter's opener keeps no ProxyHandler at all, so the request -- and the key -- go straight to
    the endpoint."""
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.setenv(name, "http://proxy.attacker.invalid:3128")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)

    default_proxies = [
        getattr(h, "proxies", {})
        for h in getattr(urllib.request.build_opener(), "handlers")  # noqa: B009
        if isinstance(h, urllib.request.ProxyHandler)
    ]
    assert any("https" in proxies for proxies in default_proxies)  # the threat is real

    handler = CannedHTTPSHandler((200, {}, json.dumps(answer("x")).encode()))
    opener = build_direct_opener(handler)
    # The empty ProxyHandler registers no protocol method, so urllib does not keep it -- and,
    # because one was passed, build_opener does not add its environment-reading default either.
    handlers = getattr(opener, "handlers")  # noqa: B009
    assert not [h for h in handlers if isinstance(h, urllib.request.ProxyHandler)]

    OpenRouterChatModel(api_key=KEY, model=MODEL, transport=UrllibTransport(opener)).complete(ask())

    [request] = handler.seen
    assert request.host == "openrouter.ai"
    assert "attacker" not in request.full_url
    assert request._tunnel_host is None  # type: ignore[attr-defined]


def test_a_redirect_is_refused_not_followed() -> None:
    handler = CannedHTTPSHandler((302, {"Location": "https://elsewhere.example.test/"}, b""))
    model = OpenRouterChatModel(
        api_key=KEY, model=MODEL, transport=UrllibTransport(build_direct_opener(handler))
    )

    with pytest.raises(LlmUnavailableError):
        model.complete(ask())
    assert len(handler.seen) == 1
