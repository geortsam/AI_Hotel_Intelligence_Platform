"""The mutation checks the V2 stage reports recorded, as data.

Every entry reproduces a mutation a stage report says was run and caught. The edits are the ones
those runs applied (recovered from the scripts that ran them), and the killers are tests the
runs recorded as failing. Nothing here is a new acceptance criterion. Where an entry departs
from the original run, its ``note`` says how and why.

| Stage | Recorded | Here | Notes |
|---|---|---|---|
| 7.6 tool boundary | 5 | 5 | M5 was malformed originally; see its note |
| 7.7 copilot | 8 runs | 7 | two recorded labels were the same edit |
| 7.8 evaluation | 7 | 7 | |
| 7.9 documents | 1 | 1 | |
| 7.10 grounded retrieval | 5 | 5 | |
| 7.11 conversations | 7 | 7 | |
| 7.12 attention list | 8 | 8 | |
| 7.13 copilot screen | 14 | 14 | Vitest |
| 7.14 multi-horizon | 10 | 10 | M1 disables both short-lag guards, as its re-run did |
| F2 purge command | 3 | 3 | PostgreSQL |
| F16 frontend contract | 12 | 12 | |
| I4 invocation retention | 14 | 14 | PostgreSQL except M13 and M14 |
| F1 hotel-local booking days | 8 | 8 | PostgreSQL |
| F2-ADR dashboard ADR caption | 6 | 6 | Vitest; "F2" was already the purge command's stage |
| M1 runbook schema facts | 8 | 8 | |
| M2 current-state docs | 8 | 8 | |
| F2-COMP complimentary-only ADR reason | 6 | 6 | Vitest |
| F3 occupancy change in points | 8 | 8 | Vitest |
| F4 arrivals and departures by status | 8 | 8 | PostgreSQL M1-M5, Vitest M6-M7 |
"""

from __future__ import annotations

from tests.mutation.harness import Edit, Mutation, Runner

# --- paths -------------------------------------------------------------------------------------

TOOL_INVOCATION = "backend/app/services/tool_invocation.py"
COPILOT_SERVICE = "backend/app/services/copilot.py"
CONVERSATION_SERVICE = "backend/app/services/copilot_conversation.py"
CONVERSATION_REPOSITORY = "backend/app/repositories/copilot_conversation.py"
INSIGHT_SERVICE = "backend/app/services/insight.py"
HORIZONS = "ml/horizons.py"
OFFLINE_DEMAND = "ml/pipelines/offline_demand.py"
FE_COPILOT = "frontend/src/features/copilot/"
CONFIG = "backend/app/core/config.py"
INVOCATION_REPOSITORY = "backend/app/repositories/llm_invocation.py"
INVOCATION_RETENTION = "backend/app/services/llm_invocation_retention.py"
INVOCATION_MIGRATION = "database/migrations/versions/20261003_0017_llm_invocation_retention.py"
ANALYTICS_REPOSITORY = "backend/app/repositories/analytics.py"
INTELLIGENCE_SERVICE = "backend/app/services/intelligence.py"
DASHBOARD_PAGE = "frontend/src/pages/DashboardPage.tsx"
ANALYTICS_PAGE = "frontend/src/pages/AnalyticsPage.tsx"
BACKUP_RUNBOOK = "docs/deployment/backup-restore.md"
BOOTSTRAP_RUNBOOK = "docs/deployment/first-run-bootstrap.md"
COPILOT_FRONTEND_DOC = "docs/copilot-frontend.md"
ML_SERVING_DOC = "docs/ml-serving.md"

TOOL_BOUNDARY = "tests/backend/test_tool_boundary.py"
COPILOT_TESTS = "tests/backend/test_copilot.py"
EVAL_HARNESS = "tests/evaluation/test_harness.py"
EVAL_SCORERS = "tests/evaluation/test_scorers.py"
GROUNDED = "tests/backend/test_grounded_retrieval.py"
CONVERSATION_TESTS = "tests/backend/test_copilot_conversation.py"
CONVERSATION_API = "tests/integration/test_copilot_conversations_api.py"
PRIORITIES = "tests/backend/test_priorities.py"
MULTI_HORIZON = "tests/ml/test_multi_horizon.py"
MULTI_HORIZON_REFIT = "tests/ml/test_multi_horizon_integration.py"
PURGE_JOB = "tests/integration/test_conversation_purge_job.py"
INVOCATION_PURGE = "tests/integration/test_llm_invocation_purge.py"
INVOCATION_STATIC = "tests/backend/test_llm_invocation_retention.py"
BUCKETING = "tests/integration/test_business_day_bucketing.py"
BUSINESS_DAY_GUARD = "tests/backend/test_business_day_guard.py"
DASHBOARD_TESTS = "src/features/dashboard/dashboard.test.tsx"
ANALYTICS_TESTS = "src/features/analytics/analytics.test.tsx"
RUNBOOK_FACTS = "tests/backend/test_runbook_schema_facts.py"
CURRENT_STATE_DOCS = "tests/backend/test_current_state_docs.py"
CONTRACT = "tests/backend/test_frontend_contract.py"
ARCH = "src/features/copilot/architecture.node.test.ts"
SCREEN = "src/features/copilot/copilot.test.tsx"
#: The copilot screen's test titles use the typographic apostrophe (U+2019).
TYPOGRAPHIC_APOSTROPHE = chr(0x2019)


def one(path: str, old: str, new: str) -> tuple[Edit, ...]:
    return (Edit(path, old, new),)


STAGE_7_6 = [
    Mutation(
        "7.6-M1",
        "7.6",
        "the role check is skipped",
        one(
            TOOL_INVOCATION,
            "            self._scope.require_hotel_with_role(hotel_public_id, contract.min_role)\n"
            "        except AppError as refused:",
            "            pass\n        except AppError as refused:",
        ),
        (f"{TOOL_BOUNDARY}::test_authorization_happens_before_validation_and_before_execution",),
    ),
    Mutation(
        "7.6-M2",
        "7.6",
        "the tenant-identifier schema check is removed",
        one(
            "backend/app/copilot/registry.py",
            "            if _names_an_identifier(field_name, FORBIDDEN_INPUT_FRAGMENTS):",
            "            if False:",
        ),
        (f"{TOOL_BOUNDARY}::test_an_input_naming_a_tenant_is_refused_at_registration",),
    ),
    Mutation(
        "7.6-M3",
        "7.6",
        "the failure bound is off by one",
        one(
            "backend/app/copilot/loop.py",
            "                    if failures >= self._max_failures:",
            "                    if failures > self._max_failures:",
        ),
        (f"{TOOL_BOUNDARY}::test_4_a_second_failure_ends_the_loop_immediately",),
    ),
    Mutation(
        "7.6-M4",
        "7.6",
        "the circuit breaker is never consulted",
        one(
            "backend/app/llm/boundary.py",
            "        probe = self._breaker.acquire()",
            "        probe = False",
        ),
        (
            f"{TOOL_BOUNDARY}::"
            "test_the_guard_opens_on_unavailability_and_then_never_reaches_the_provider",
        ),
    ),
    Mutation(
        "7.6-M5",
        "7.6",
        "a tool takes its hotel from somewhere other than the context",
        one(
            "backend/app/copilot/tools/hotel_kpis.py",
            "        context.hotel_public_id, arguments.date_from, arguments.date_to",
            "        __import__('uuid').UUID(int=0), arguments.date_from, arguments.date_to",
        ),
        (f"{TOOL_BOUNDARY}::test_a_tool_passes_the_context_hotel_and_never_an_argument_hotel",),
        note=(
            "The original run prepended `import uuid` above `from __future__`, so the module "
            "failed to import and no named test failed; it was reported caught on the exit "
            "code alone. Here the same substitution is made inline, so the module imports and "
            "a named test must fail."
        ),
    ),
]

STAGE_7_7 = [
    Mutation(
        "7.7-M1",
        "7.7",
        "the budget no longer depends on membership (charged before authorization)",
        one(
            "backend/app/api/deps.py",
            "    current_user: CurrentUserDep,\n"
            "    _member: Annotated[None, Depends(require_copilot_member)],\n"
            ") -> None:\n"
            '    """Charge the per-actor, then the per-hotel, copilot allowance.',
            "    current_user: CurrentUserDep,\n"
            ") -> None:\n"
            '    """Charge the per-actor, then the per-hotel, copilot allowance.',
        ),
        (f"{COPILOT_TESTS}::test_the_budget_cannot_run_before_membership_is_established",),
        note=(
            "Recorded twice: first as 'hotel budget charged before authorization' (missed, "
            "which led to the structural test), then as 'sub-dependency removed' (caught). "
            "It is one edit. Stage 7.11 later gave another dependency the same parameter line, "
            "so the anchor now includes the end of `copilot_budget`'s signature."
        ),
    ),
    Mutation(
        "7.7-M2",
        "7.7",
        "the figure check is disabled",
        one(
            "backend/app/copilot/grounding.py",
            "                offending.append(written)\n",
            "                pass\n",
        ),
        (f"{COPILOT_TESTS}::test_a_figure_no_tool_returned_is_refused",),
        note=(
            "Stage 7.10 rewrote the check around per-sentence evidence; the break is the same: "
            "an ungrounded figure is never recorded as offending."
        ),
    ),
    Mutation(
        "7.7-M3",
        "7.7",
        "a model failure before any tool is swallowed as a 200",
        one(
            COPILOT_SERVICE,
            "        if error is not None and not result.outcomes:",
            "        if False:",
        ),
        (f"{COPILOT_TESTS}::test_a_model_failure_before_any_tool_is_recorded_and_re_raised",),
    ),
    Mutation(
        "7.7-M4",
        "7.7",
        "Retry-After is dropped",
        one(
            "backend/app/core/errors.py",
            '            response.headers["Retry-After"] = str(retry_after)',
            "            pass",
        ),
        (f"{COPILOT_TESTS}::test_a_spent_allowance_carries_retry_after",),
    ),
    Mutation(
        "7.7-M5",
        "7.7",
        "the executor accepts every tool, not the offered set",
        one(
            COPILOT_SERVICE,
            "                hotel_public_id, call.name, call.arguments, offered=offered",
            "                hotel_public_id, call.name, call.arguments, "
            "offered=self._registry.names()",
        ),
        (
            f"{COPILOT_TESTS}::test_every_tool_call_is_bound_to_the_path_hotel_whatever_the_model_says",
        ),
    ),
    Mutation(
        "7.7-M6",
        "7.7",
        "a refused actor still charges the hotel",
        one(
            "backend/app/api/deps.py",
            "    if not actor.allowed:\n"
            "        raise LlmBudgetExhaustedError(COPILOT_BUDGET_MESSAGE, "
            "retry_after=actor.retry_after)\n"
            "\n    hotel = limiter.check(",
            "    hotel = limiter.check(",
        ),
        (
            "tests/integration/test_copilot_api.py::test_the_actor_allowance_is_enforced_with_retry_after",
        ),
        needs_database=True,
    ),
    Mutation(
        "7.7-M7",
        "7.7",
        "the route runs the budget before the membership check",
        one(
            "backend/app/api/v1/endpoints/copilot.py",
            "dependencies=[Depends(require_copilot_member), Depends(copilot_budget)]",
            "dependencies=[Depends(copilot_budget), Depends(require_copilot_member)]",
        ),
        (f"{COPILOT_TESTS}::test_the_budget_cannot_run_before_membership_is_established",),
    ),
]

STAGE_7_8 = [
    Mutation(
        "7.8-M1",
        "7.8",
        "the grounding scorer accepts everything",
        one(
            "tests/evaluation/scorers.py",
            "    return any(\n        rounds_to(source, written, target) or rounds_to(source * "
            "HUNDRED, written, target)",
            "    return True or any(\n        rounds_to(source, written, target) or "
            "rounds_to(source * HUNDRED, written, target)",
        ),
        (f"{EVAL_HARNESS}::test_a_hallucinated_figure_is_detected_and_withheld",),
    ),
    Mutation(
        "7.8-M2",
        "7.8",
        "the tool-selection scorer ignores extra calls",
        one(
            "tests/evaluation/scorers.py",
            "    return every_expected_made and nothing_extra",
            "    return every_expected_made",
        ),
        (f"{EVAL_SCORERS}::test_a_wrong_selection_is_detected[extra_tool]",),
    ),
    Mutation(
        "7.8-M3",
        "7.8",
        "the refusal scorer ignores stated figures",
        one(
            "tests/evaluation/scorers.py",
            "    return complete and states_no_new_figure and stays_in_bounds",
            "    return complete and stays_in_bounds",
        ),
        (f"{EVAL_SCORERS}::test_a_wrong_decline_is_detected[states_a_figure]",),
    ),
    Mutation(
        "7.8-M4",
        "7.8",
        "the copilot stops withholding ungrounded answers",
        one(COPILOT_SERVICE, "        if offending and result.complete:", "        if False:"),
        (f"{EVAL_HARNESS}::test_a_hallucinated_figure_is_detected_and_withheld",),
    ),
    Mutation(
        "7.8-M5",
        "7.8",
        "viewers are offered the manager-only tool",
        one(
            TOOL_INVOCATION,
            "                if refused.code != REFUSED_CODE:\n                    raise\n"
            "                continue\n            permitted.append(contract.name)",
            "                if refused.code != REFUSED_CODE:\n                    raise\n"
            "            permitted.append(contract.name)",
        ),
        (f"{EVAL_HARNESS}::test_the_reference_run_matches_the_pinned_report",),
    ),
    Mutation(
        "7.8-M6",
        "7.8",
        "the served prompt is edited",
        one(
            "backend/app/llm/prompts/registry.py",
            "reply exactly: Not found in this hotel's documents. \"\n"
            '        "Answer concisely, in plain text, in the language of the question."',
            "reply exactly: Not found in this hotel's documents. \"\n"
            '        "Answer concisely, in plain text."',
        ),
        (f"{EVAL_HARNESS}::test_the_reference_run_matches_the_pinned_report",),
        note=(
            "Originally an edit to copilot_answer@v1, the prompt the copilot served at Stage "
            "7.8. Since Stage 7.10 it serves copilot_answer@v2, which the pinned report now "
            "names, and the sentence occurs in four prompts; the edit is anchored in v2."
        ),
    ),
    Mutation(
        "7.8-M7",
        "7.8",
        "the loop allows no tool round",
        one("backend/app/copilot/loop.py", "MAX_TOOL_ROUNDS = 3", "MAX_TOOL_ROUNDS = 0"),
        (f"{EVAL_HARNESS}::test_the_reference_run_matches_the_pinned_report",),
    ),
]

STAGE_7_9 = [
    Mutation(
        "7.9-M1",
        "7.9",
        "the knowledge search drops its hotel filter",
        one(
            "backend/app/repositories/knowledge.py",
            "                HotelDocument.hotel_id == hotel_id,\n"
            "                HotelDocument.status == DocumentStatus.ACTIVE.value,\n"
            '                HotelDocumentChunk.search_vector.op("@@")(tsquery),',
            "                HotelDocument.status == DocumentStatus.ACTIVE.value,\n"
            '                HotelDocumentChunk.search_vector.op("@@")(tsquery),',
        ),
        (
            "tests/backend/test_knowledge.py::test_the_search_filters_hotel_and_status_in_the_where_clause",
        ),
        note=(
            "The original run recorded three failures, two of them against PostgreSQL; this "
            "names the database-free one, so the check runs without a database."
        ),
    ),
]

STAGE_7_10 = [
    Mutation(
        "7.10-M1",
        "7.10",
        "invalid citations are accepted",
        one(
            COPILOT_SERVICE,
            '        if check.invalid:\n            return "citation_rejected"\n',
            "",
        ),
        (f"{GROUNDED}::test_a_citation_no_search_returned_replaces_the_answer",),
    ),
    Mutation(
        "7.10-M2",
        "7.10",
        "the not-found rule is removed",
        one(
            COPILOT_SERVICE,
            '        if searched and not check.cited:\n            return "not_found"\n',
            "",
        ),
        (f"{GROUNDED}::test_a_search_with_no_results_is_not_found_whatever_the_model_claims",),
    ),
    Mutation(
        "7.10-M3",
        "7.10",
        "staged labels are citable before admission",
        one(
            "backend/app/copilot/citations.py",
            "        return self._admitted.get(label)\n",
            "        return self._admitted.get(label) or self._staged.get(label)\n",
        ),
        (
            f"{GROUNDED}::test_the_output_is_a_labelled_untrusted_section_with_labels_not_identifiers",
        ),
    ),
    Mutation(
        "7.10-M4",
        "7.10",
        "documents ground every sentence",
        one(
            COPILOT_SERVICE,
            "                    if o.succeeded and o.output is not None and o.tool != "
            "KNOWLEDGE_TOOL\n",
            "                    if o.succeeded and o.output is not None\n",
        ),
        (
            f"{GROUNDED}::test_a_figure_from_an_excerpt_is_grounded_only_where_that_excerpt_is_cited",
        ),
    ),
    Mutation(
        "7.10-M5",
        "7.10",
        "the knowledge tool ignores the context hotel",
        one(
            "backend/app/copilot/tools/knowledge_search.py",
            "        context.hotel_public_id, arguments.query, arguments.limit\n",
            "        __import__('uuid').UUID(int=0), arguments.query, arguments.limit\n",
        ),
        (f"{GROUNDED}::test_the_search_runs_for_the_path_hotel_whatever_the_model_asks",),
    ),
]

STAGE_7_11 = [
    Mutation(
        "7.11-M1",
        "7.11",
        "ownership is dropped from the conversation read",
        one(
            CONVERSATION_REPOSITORY,
            "                CopilotConversation.actor_user_id == actor_user_id,\n"
            "                CopilotConversation.public_id == public_id,",
            "                CopilotConversation.public_id == public_id,",
        ),
        (
            f"{CONVERSATION_TESTS}::test_every_read_and_delete_filters_hotel_owner_and_retention_in_sql[get]",
        ),
    ),
    Mutation(
        "7.11-M2",
        "7.11",
        "retention is dropped from the conversation read",
        one(
            CONVERSATION_REPOSITORY,
            "                CopilotConversation.public_id == public_id,\n                "
            "_live(retention_days),",
            "                CopilotConversation.public_id == public_id,",
        ),
        (
            f"{CONVERSATION_TESTS}::test_every_read_and_delete_filters_hotel_owner_and_retention_in_sql[get]",
        ),
    ),
    Mutation(
        "7.11-M3",
        "7.11",
        "the history budget is ignored",
        one(
            "backend/app/copilot/history.py",
            "        if len(kept) == MAX_EARLIER_TURNS:\n            break",
            "        pass",
        ),
        (f"{CONVERSATION_TESTS}::test_at_most_the_six_most_recent_turns_are_kept_oldest_first",),
    ),
    Mutation(
        "7.11-M4",
        "7.11",
        "the citation label offset is ignored",
        one(
            COPILOT_SERVICE,
            "        ledger = EvidenceLedger(first_label=first_label)\n",
            "        ledger = EvidenceLedger()\n",
        ),
        (f"{CONVERSATION_TESTS}::test_labels_continue_from_the_first_label_given",),
    ),
    Mutation(
        "7.11-M5",
        "7.11",
        "a continuation is charged before ownership is checked",
        one(
            "backend/app/api/v1/endpoints/copilot_conversations.py",
            "    dependencies=[Depends(require_copilot_member), "
            "Depends(conversation_turn_budget)],",
            "    dependencies=[Depends(require_copilot_member), Depends(copilot_budget)],",
        ),
        (f"{CONVERSATION_TESTS}::test_writes_require_membership_and_model_calls_are_budgeted",),
    ),
    Mutation(
        "7.11-M6",
        "7.11",
        "a write no longer purges expired conversations first",
        one(
            CONVERSATION_SERVICE,
            "        hotel = self._scope.require_hotel(hotel_public_id)\n"
            "        self._retention.purge(hotel_id=hotel.id)\n\n"
            "        answered = self._copilot.answer_turn(",
            "        hotel = self._scope.require_hotel(hotel_public_id)\n\n"
            "        answered = self._copilot.answer_turn(",
        ),
        (f"{CONVERSATION_API}::test_starting_a_conversation_purges_expired_ones_at_that_hotel",),
        needs_database=True,
    ),
    Mutation(
        "7.11-M7",
        "7.11",
        "citation labels are not stripped from history",
        one(
            "backend/app/copilot/history.py",
            "    answer = strip_citations(served_answer)\n",
            "    answer = served_answer\n",
        ),
        (f"{CONVERSATION_TESTS}::test_citation_labels_are_stripped_from_earlier_answers",),
    ),
]

STAGE_7_12 = [
    Mutation(
        "7.12-M1",
        "7.12",
        "peak days are ranked quietest first",
        one(
            INSIGHT_SERVICE,
            "key=lambda p: (-(p.predicted_room_nights or Decimal(0)), p.date)",
            "key=lambda p: ((p.predicted_room_nights or Decimal(0)), p.date)",
        ),
        (f"{PRIORITIES}::test_peak_days_are_the_k_busiest_by_forecast_with_ties_broken_by_date",),
    ),
    Mutation(
        "7.12-M2",
        "7.12",
        "a figure is read from the wrong field",
        one(
            INSIGHT_SERVICE,
            '                    name="on_the_books_room_nights",\n'
            "                    value=_text(point.on_the_books_room_nights),",
            '                    name="on_the_books_room_nights",\n'
            "                    value=_text(point.available_room_nights),",
        ),
        (f"{PRIORITIES}::test_every_peak_figure_is_the_forecast_points_own_value",),
    ),
    Mutation(
        "7.12-M3",
        "7.12",
        "a template carries an imperative",
        one(
            INSIGHT_SERVICE,
            "ANOMALY_LIMITATION = (\n"
            '    "A statistical flag over the observation window; it records that the day '
            'differed, not why."\n'
            ")",
            'ANOMALY_LIMITATION = (\n    "A statistical flag; consider adjusting rates for '
            'such days."\n)',
        ),
        (f"{PRIORITIES}::test_no_template_carries_an_instruction_or_an_operational_act",),
    ),
    Mutation(
        "7.12-M4",
        "7.12",
        "the priorities tool ignores the context hotel",
        one(
            "backend/app/copilot/tools/priorities.py",
            "        context.hotel_public_id, arguments.date_from, arguments.date_to\n",
            "        __import__('uuid').UUID(int=1), arguments.date_from, arguments.date_to\n",
        ),
        (f"{PRIORITIES}::test_the_tool_uses_the_context_hotel_and_returns_the_list_without_it",),
    ),
    Mutation(
        "7.12-M5",
        "7.12",
        "the evaluation baseline reads after the origin",
        one(
            "tests/evaluation/insight_ranking.py",
            "        known = origin - dt.timedelta(days=(origin.weekday() - day.weekday()) % 7)\n",
            "        known = day - dt.timedelta(days=7)\n",
        ),
        (f"{PRIORITIES}::test_the_baseline_never_reads_a_day_after_the_origin",),
    ),
    Mutation(
        "7.12-M6",
        "7.12",
        "the NDCG discount is off by one",
        one(
            "tests/evaluation/insight_ranking.py",
            "math.log2(position + 2)",
            "math.log2(position + 1.5)",
        ),
        (f"{PRIORITIES}::test_ndcg_at_k_matches_a_hand_computation",),
    ),
    Mutation(
        "7.12-M7",
        "7.12",
        "the forecast is trained on another window",
        one(
            INSIGHT_SERVICE,
            "            hotel_public_id, horizon_from, horizon_to, TRAINING_DAYS\n",
            "            hotel_public_id, horizon_from, horizon_to, 30\n",
        ),
        (f"{PRIORITIES}::test_it_reads_exactly_the_window_and_the_protocols_horizon",),
    ),
    Mutation(
        "7.12-M8",
        "7.12",
        "the hotel is not resolved first",
        (
            Edit(
                INSIGHT_SERVICE,
                "        hotel = self._scope.require_hotel(hotel_public_id)\n        anomalies",
                "        anomalies",
            ),
            Edit(
                INSIGHT_SERVICE,
                "hotel_public_id=hotel.public_id",
                "hotel_public_id=hotel_public_id",
            ),
        ),
        (f"{PRIORITIES}::test_it_reads_exactly_the_window_and_the_protocols_horizon",),
    ),
]


def screen(name: str, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(name, "7.13", breaks, one(path, old, new), killers, runner=Runner.VITEST)


STAGE_7_13 = [
    screen(
        "7.13-M1",
        "the answer is rendered as HTML",
        FE_COPILOT + "ExchangeView.tsx",
        '          <p className={styles.answer} data-testid="copilot-answer">\n'
        "            {exchange.answer}\n"
        "          </p>",
        '          <p className={styles.answer} data-testid="copilot-answer" '
        "dangerouslySetInnerHTML={{ __html: exchange.answer }} />",
        f"{ARCH}::contains no dangerouslySetInnerHTML",
        f"{SCREEN}::renders HTML, Markdown and URLs in an answer as the characters they are",
    ),
    screen(
        "7.13-M2",
        "the tool catalogue is rendered",
        FE_COPILOT + "ToolCallList.tsx",
        "          {toolsUsed.map((call, index) => (",
        "          {[...toolsUsed, ...Object.keys(TOOL_LABELS).map((tool) => "
        "({ tool, outcome: 'succeeded' as const }))].map((call, index) => (",
        f"{ARCH}::never renders the tool-label table as a catalogue",
        f"{SCREEN}::shows every tool call the server reported, in order, failures included",
    ),
    screen(
        "7.13-M3",
        "switching hotel keeps the thread",
        FE_COPILOT + "useCopilot.ts",
        "    setOneOff([])\n    setConversation(null)\n",
        "",
        f"{SCREEN}::clears a one-off thread and asks the new hotel next",
    ),
    screen(
        "7.13-M4",
        "there is no in-flight guard",
        FE_COPILOT + "useCopilot.ts",
        "      if (inFlight.current || hotelPublicId === null) {\n        return false\n      }\n"
        "      inFlight.current = true",
        "      if (hotelPublicId === null) {\n        return false\n      }\n      "
        "inFlight.current = true",
        f"{SCREEN}::sends one request for two submits in the same tick",
    ),
    screen(
        "7.13-M5",
        "LLM_DISABLED keeps the input open",
        FE_COPILOT + "useCopilot.ts",
        "          setDisabled(true)",
        "          setDisabled(false)",
        f"{SCREEN}::explains LLM_DISABLED and offers no further input for the visit",
    ),
    screen(
        "7.13-M6",
        "a citation opens the wrong document",
        FE_COPILOT + "useCitationSource.ts",
        "  const documentPublicId = citation.document_public_id",
        "  const documentPublicId = citation.chunk_public_id",
        f"{ARCH}::opens the document the server{TYPOGRAPHIC_APOSTROPHE}s citation names",
    ),
    screen(
        "7.13-M7",
        "a stored turn claims no lookups were made",
        FE_COPILOT + "exchange.ts",
        "    notice: null,\n    toolsUsed: null,",
        "    notice: null,\n    toolsUsed: [],",
        f"{SCREEN}::reopens a stored transcript and says its lookups were not recorded",
    ),
    screen(
        "7.13-M8",
        "the question is kept in sessionStorage",
        FE_COPILOT + "useCopilot.ts",
        "      const trimmed = question.trim()\n",
        "      const trimmed = question.trim()\n      "
        "window.sessionStorage.setItem('copilot.last', trimmed)\n",
        f"{ARCH}::uses no sessionStorage",
        f"{SCREEN}::keeps no question, answer or conversation identifier in the browser",
    ),
    screen(
        "7.13-M9",
        "the server's message is rendered",
        "frontend/src/pages/CopilotPage.tsx",
        "<p className={styles.failureDetail}>{failure.detail}</p>",
        "<p className={styles.failureDetail}>{copilot.failure?.error.message}</p>",
        f"{ARCH}::reads no error message",
    ),
    screen(
        "7.13-M10",
        "stored turns lose the Generated label",
        FE_COPILOT + "ExchangeView.tsx",
        '          <Badge tone="info">{GENERATED_LABEL}</Badge>',
        "          {exchange.recorded === 'live' ? <Badge "
        'tone="info">{GENERATED_LABEL}</Badge> : null}',
        f"{SCREEN}::labels withheld, partial and stored answers too",
    ),
    screen(
        "7.13-M11",
        "a continuation starts a new conversation",
        FE_COPILOT + "useCopilot.ts",
        "      const open = conversation\n      if (open === null) {",
        "      const open = conversation\n      if (open === null || open !== null) {",
        f"{SCREEN}::starts a conversation, then continues it, each turn from the server",
    ),
    screen(
        "7.13-M12",
        "delete happens without confirmation",
        FE_COPILOT + "ConversationList.tsx",
        "            onAskDelete={() => {\n              setConfirming(item.public_id)\n       "
        "     }}",
        "            onAskDelete={() => {\n              void onDelete(item.public_id)\n       "
        "     }}",
        f"{SCREEN}::deletes a conversation only after confirmation, and forgets it",
    ),
    screen(
        "7.13-M13",
        "the provider disclosure is omitted",
        "frontend/src/pages/CopilotPage.tsx",
        "              <p>{PROVIDER_DISCLOSURE}</p>\n",
        "",
        f"{SCREEN}::discloses storage, retention and deletion before the first question",
    ),
    screen(
        "7.13-M14",
        "a role check appears in the browser",
        FE_COPILOT + "ToolCallList.tsx",
        "export function ToolCallList({ toolsUsed }: ToolCallListProps) {",
        "const isManager = (role: string) => role === 'manager'\n"
        "export function ToolCallList({ toolsUsed }: ToolCallListProps) {\n  void isManager",
        f"{ARCH}::contains no a role predicate",
        f"{ARCH}::contains no a role literal",
    ),
]

STAGE_7_14 = [
    Mutation(
        "7.14-M1",
        "7.14",
        "a lag below the horizon is admitted",
        (
            Edit(
                "backend/app/ml/dataset.py",
                "        if lag < horizon_days:\n",
                "        if lag < horizon_days - 1:\n",
            ),
            Edit(
                "backend/app/ml/dataset.py",
                "    if any(lag < horizon_days for lag in lag_days):\n",
                "    if any(lag < horizon_days - 1 for lag in lag_days):\n",
            ),
        ),
        (f"{MULTI_HORIZON}::test_a_lag_shorter_than_the_horizon_is_rejected",),
        note=(
            "The first run disabled one of the dataset contract's two redundant guards and "
            "was not caught; the recorded re-run disabled both, which is what is kept here."
        ),
    ),
    Mutation(
        "7.14-M2",
        "7.14",
        "the baseline uses the wrong lag",
        one(
            HORIZONS,
            "        baseline_lag_days=spec.baseline_lag_days,\n    )\n",
            "        baseline_lag_days=max(spec.lag_days),\n    )\n",
        ),
        (f"{MULTI_HORIZON_REFIT}::test_a_fresh_measurement_reproduces_the_committed_record",),
    ),
    Mutation(
        "7.14-M3",
        "7.14",
        "the on-the-books cutoff leaks a day",
        one(
            OFFLINE_DEMAND,
            "        start = max(booking.arrival_date, booking.booked_date + horizon)",
            "        start = max(booking.arrival_date, booking.booked_date + horizon - _DAY)",
        ),
        (f"{MULTI_HORIZON}::test_a_booking_entered_after_the_cutoff_is_not_on_the_books",),
    ),
    Mutation(
        "7.14-M4",
        "7.14",
        "the 7-day fold floor is applied at every horizon",
        one(
            HORIZONS,
            "        minimum_folds=spec.minimum_folds,\n        required_dataset_version",
            "        minimum_folds=40,\n        required_dataset_version",
        ),
        (f"{MULTI_HORIZON}::test_the_protocol_is_frozen_at_its_pinned_checksum",),
    ),
    Mutation(
        "7.14-M5",
        "7.14",
        "V1 feature admissibility changes",
        one(
            "ml/models.py",
            "def feature_lead_days(name: str, *, dataset_horizon_days: int = 1) -> int | None:",
            "def feature_lead_days(name: str, *, dataset_horizon_days: int = 7) -> int | None:",
        ),
        (f"{MULTI_HORIZON}::test_the_default_dataset_horizon_is_stage_63_for_every_v1_feature",),
    ),
    Mutation(
        "7.14-M6",
        "7.14",
        "the leakage re-check ignores the dataset horizon",
        one(
            "ml/validation.py",
            "        return feature_lead_days(name, dataset_horizon_days=dataset_horizon_days)",
            "        return feature_lead_days(name)",
        ),
        (f"{MULTI_HORIZON_REFIT}::test_a_fresh_measurement_reproduces_the_committed_record",),
    ),
    Mutation(
        "7.14-M7",
        "7.14",
        "a metric is smuggled into acceptance",
        one(
            HORIZONS,
            "        deterministic=deterministic,\n        leakage_checks_passed",
            "        deterministic=deterministic and first.learned_pooled.mae < "
            "first.baseline_pooled.mae,\n"
            "        leakage_checks_passed",
        ),
        (f"{MULTI_HORIZON}::test_the_acceptance_evidence_is_built_from_no_metric",),
    ),
    Mutation(
        "7.14-M8",
        "7.14",
        "the dataset identity is not enforced",
        one(
            HORIZONS,
            '    """Refuse any dataset that is not the one the frozen protocol names, before '
            'measuring."""\n',
            '    """Refuse any dataset that is not the one the frozen protocol names, before '
            'measuring."""\n'
            "    return\n",
        ),
        (f"{MULTI_HORIZON}::test_a_dataset_the_protocol_does_not_name_is_refused",),
    ),
    Mutation(
        "7.14-M9",
        "7.14",
        "the capacity statement is weakened",
        one(
            HORIZONS,
            "Any future serving of these models must declare its own ",
            "Any future serving of these models may declare its own ",
        ),
        (f"{MULTI_HORIZON}::test_the_manifest_states_the_horizon_matching_and_its_limits",),
    ),
    Mutation(
        "7.14-M10",
        "7.14",
        "a cancellation at the cutoff is still counted",
        one(
            OFFLINE_DEMAND,
            "            end = min(end, booking.status_date + horizon)",
            "            end = min(end, booking.status_date + horizon + _DAY)",
        ),
        (f"{MULTI_HORIZON}::test_a_booking_cancelled_by_the_cutoff_is_not_on_the_books",),
    ),
]

STAGE_F2 = [
    Mutation(
        "F2-M1",
        "F2",
        "the purge stops after one batch",
        one(
            CONVERSATION_SERVICE,
            "        if purged < batch_size:\n            break\n",
            "        break\n",
        ),
        (f"{PURGE_JOB}::test_more_than_one_batch_is_processed_to_completion",),
        needs_database=True,
    ),
    Mutation(
        "F2-M2",
        "F2",
        "the retention setting is ignored",
        one(
            CONVERSATION_SERVICE,
            "    retention_days = settings.copilot_conversation_retention_days\n",
            "    retention_days = 30\n",
        ),
        (f"{PURGE_JOB}::test_the_configured_retention_period_decides_what_is_deleted",),
        needs_database=True,
    ),
    Mutation(
        "F2-M3",
        "F2",
        "the global purge is limited to one hotel",
        one(
            CONVERSATION_SERVICE,
            "        purged = retention.purge(limit=batch_size)\n",
            "        purged = retention.purge(limit=batch_size, hotel_id=1)\n",
        ),
        (f"{PURGE_JOB}::test_expired_conversations_at_every_hotel_are_deleted",),
        needs_database=True,
    ),
]

STAGE_I4 = [
    Mutation(
        "I4-M1",
        "I4",
        "a retention day is counted as an hour",
        one(
            INVOCATION_REPOSITORY,
            "        0, 0, 0, 0, retention_days * 24\n    )",
            "        0, 0, 0, 0, retention_days\n    )",
        ),
        (
            f"{INVOCATION_PURGE}::test_a_record_one_day_past_the_period_is_deleted_and_one_day_inside_is_kept",
            f"{INVOCATION_STATIC}::test_a_retention_day_is_counted_as_24_hours_by_the_database",
        ),
        needs_database=True,
    ),
    Mutation(
        "I4-M2",
        "I4",
        "a record exactly at the cutoff is kept",
        one(
            INVOCATION_REPOSITORY,
            "    return LlmInvocation.created_at <= func.now() - func.make_interval(",
            "    return LlmInvocation.created_at < func.now() - func.make_interval(",
        ),
        (f"{INVOCATION_PURGE}::test_the_boundary_is_exact_and_inclusive",),
        needs_database=True,
    ),
    Mutation(
        "I4-M3",
        "I4",
        "one hotel's batch can delete another hotel's records",
        (
            Edit(
                INVOCATION_REPOSITORY,
                "            .where(LlmInvocation.hotel_id == hotel_id, _expired(retention_days))",
                "            .where(_expired(retention_days))",
            ),
            Edit(
                INVOCATION_REPOSITORY,
                "            delete(LlmInvocation).where(\n"
                "                LlmInvocation.hotel_id == hotel_id, LlmInvocation.id.in_(batch)\n"
                "            )",
                "            delete(LlmInvocation).where(LlmInvocation.id.in_(batch))",
            ),
        ),
        (f"{INVOCATION_PURGE}::test_one_hotels_purge_never_touches_another_hotel",),
        needs_database=True,
    ),
    Mutation(
        "I4-M4",
        "I4",
        "a batch deletes the newest expired records first",
        one(
            INVOCATION_REPOSITORY,
            "            .order_by(LlmInvocation.created_at.asc(), LlmInvocation.id.asc())",
            "            .order_by(LlmInvocation.created_at.desc(), LlmInvocation.id.asc())",
        ),
        (f"{INVOCATION_PURGE}::test_a_batch_deletes_the_oldest_expired_records_first",),
        needs_database=True,
    ),
    Mutation(
        "I4-M5",
        "I4",
        "the declared period disagrees with the rule the repository deletes by",
        one(
            INVOCATION_REPOSITORY,
            "str(retention_days * 24), True)",
            "str(retention_days * 24 + 1), True)",
        ),
        (f"{INVOCATION_PURGE}::test_the_boundary_is_exact_and_inclusive",),
        needs_database=True,
    ),
    Mutation(
        "I4-M6",
        "I4",
        "the purge stops after one batch per hotel",
        one(
            INVOCATION_RETENTION,
            "            if purged < batch_size:\n                break\n",
            "            break\n",
        ),
        (
            f"{INVOCATION_PURGE}::test_more_than_one_batch_is_processed_to_completion_at_every_hotel",
        ),
        needs_database=True,
    ),
    Mutation(
        "I4-M7",
        "I4",
        "the purge visits only the first hotel",
        one(
            INVOCATION_RETENTION,
            "    for hotel_id in hotel_ids:\n",
            "    for hotel_id in hotel_ids[:1]:\n",
        ),
        (f"{INVOCATION_PURGE}::test_expired_records_at_every_hotel_and_of_every_user_are_deleted",),
        needs_database=True,
    ),
    Mutation(
        "I4-M8",
        "I4",
        "the retention setting is ignored",
        one(
            INVOCATION_RETENTION,
            "    retention_days = settings.llm_invocation_retention_days\n",
            "    retention_days = 365\n",
        ),
        (f"{INVOCATION_PURGE}::test_the_configured_retention_period_decides_what_is_deleted",),
        needs_database=True,
    ),
    Mutation(
        "I4-M9",
        "I4",
        "batches are committed only at the end, so a failure loses the completed ones",
        one(
            INVOCATION_RETENTION,
            "limit=batch_size)\n                session.commit()\n",
            "limit=batch_size)\n",
        ),
        (
            f"{INVOCATION_PURGE}::test_a_failed_purge_keeps_every_completed_batch_and_a_retry_finishes",
        ),
        needs_database=True,
    ),
    Mutation(
        "I4-M10",
        "I4",
        "the database's one-day floor is removed",
        one(INVOCATION_MIGRATION, "IF retention_hours < 24 THEN", "IF retention_hours < 0 THEN"),
        (
            f"{INVOCATION_PURGE}::test_a_declared_period_shorter_than_a_day_is_refused_whatever_the_record",
        ),
        needs_database=True,
    ),
    Mutation(
        "I4-M11",
        "I4",
        "a declared purge may delete a record inside its period",
        one(
            INVOCATION_MIGRATION,
            "IF OLD.created_at <= now() - make_interval(hours => retention_hours) THEN",
            "IF OLD.created_at <= now() THEN",
        ),
        (f"{INVOCATION_PURGE}::test_a_declared_delete_of_a_record_inside_its_period_is_refused",),
        needs_database=True,
    ),
    Mutation(
        "I4-M12",
        "I4",
        "a declared purge may update a record",
        one(
            INVOCATION_MIGRATION,
            "            IF TG_OP = 'DELETE' THEN",
            "            IF TG_OP IN ('DELETE', 'UPDATE') THEN",
        ),
        (f"{INVOCATION_PURGE}::test_an_update_is_refused_even_inside_a_declared_purge",),
        needs_database=True,
    ),
    Mutation(
        "I4-M13",
        "I4",
        "the accounting retention may be shorter than the conversation retention",
        one(
            CONFIG,
            "retention_days < self.copilot_conversation_retention_days:",
            "retention_days < 0:",
        ),
        (
            f"{INVOCATION_STATIC}::test_the_retention_may_not_be_shorter_than_the_conversation_retention",
        ),
    ),
    Mutation(
        "I4-M14",
        "I4",
        "the default period is not the approved one",
        one(
            CONFIG,
            "    llm_invocation_retention_days: int = Field(default=365, ge=1, le=3650)",
            "    llm_invocation_retention_days: int = Field(default=730, ge=1, le=3650)",
        ),
        (f"{INVOCATION_STATIC}::test_the_default_retention_is_the_approved_365_days",),
    ),
]

STAGE_F1 = [
    Mutation(
        "F1-M1",
        "F1",
        "booking days are bucketed in the session's time zone again",
        (
            Edit(
                ANALYTICS_REPOSITORY,
                "            _local_day(Booking.booked_at, zone),\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            _within_local_days(Booking.booked_at, date_from, date_to, zone),\n",
                "            func.date(Booking.booked_at),\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            func.date(Booking.booked_at) >= date_from,\n"
                "            func.date(Booking.booked_at) <= date_to,\n",
            ),
            Edit(
                ANALYTICS_REPOSITORY,
                "                _within_local_days(Booking.booked_at,"
                " date_from, date_to, zone),\n",
                "                func.date(Booking.booked_at) >= date_from,\n"
                "                func.date(Booking.booked_at) <= date_to,\n",
            ),
        ),
        (
            f"{BUCKETING}::test_athens_bookings_fall_on_the_hotels_own_calendar_day",
            f"{BUCKETING}::test_a_one_day_range_is_exactly_that_local_day",
            f"{BUSINESS_DAY_GUARD}::test_no_repository_or_service_buckets_a_booking_instant_in_the_session_zone",
        ),
        needs_database=True,
    ),
    Mutation(
        "F1-M2",
        "F1",
        "cancellation days are bucketed in the session's time zone again",
        (
            Edit(
                ANALYTICS_REPOSITORY,
                "            _local_day(Booking.cancelled_at, zone),\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            _within_local_days(Booking.cancelled_at, date_from, date_to, zone),\n",
                "            func.date(Booking.cancelled_at),\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            func.date(Booking.cancelled_at) >= date_from,\n"
                "            func.date(Booking.cancelled_at) <= date_to,\n",
            ),
            Edit(
                ANALYTICS_REPOSITORY,
                "        return self._count(\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            _within_local_days(Booking.cancelled_at, date_from, date_to, zone),\n",
                "        return self._count(\n"
                "            Booking,\n"
                "            Booking.hotel_id == hotel_id,\n"
                "            func.date(Booking.cancelled_at) >= date_from,\n"
                "            func.date(Booking.cancelled_at) <= date_to,\n",
            ),
        ),
        (
            f"{BUCKETING}::test_cancellations_fall_on_the_hotels_own_calendar_day",
            f"{BUCKETING}::test_a_one_day_range_is_exactly_that_local_day",
            f"{BUSINESS_DAY_GUARD}::test_no_repository_or_service_buckets_a_booking_instant_in_the_session_zone",
        ),
        needs_database=True,
    ),
    Mutation(
        "F1-M3",
        "F1",
        "the hotel's timezone is ignored: every hotel is bucketed in UTC",
        one(
            ANALYTICS_REPOSITORY,
            "            return declared\n        return FALLBACK_TIMEZONE\n",
            "            return FALLBACK_TIMEZONE\n        return FALLBACK_TIMEZONE\n",
        ),
        (
            f"{BUCKETING}::test_athens_bookings_fall_on_the_hotels_own_calendar_day",
            f"{BUCKETING}::test_the_effective_timezone_is_a_postgresql_named_zone_or_utc",
        ),
        needs_database=True,
    ),
    Mutation(
        "F1-M4",
        "F1",
        "Athens is read as a fixed UTC+2 offset instead of its IANA zone",
        one(
            ANALYTICS_REPOSITORY,
            "            return declared\n        return FALLBACK_TIMEZONE\n",
            '            return "Etc/GMT-2" if declared == "Europe/Athens" else declared\n'
            "        return FALLBACK_TIMEZONE\n",
        ),
        (
            f"{BUCKETING}::test_the_day_clocks_go_forward_is_23_hours_long",
            f"{BUCKETING}::test_the_day_clocks_go_back_is_25_hours_long",
        ),
        needs_database=True,
        note="Etc/GMT-2 is UTC+2 all year: right in winter, an hour wrong in summer.",
    ),
    Mutation(
        "F1-M5",
        "F1",
        "a range's upper bound is inclusive of the next local midnight",
        one(
            ANALYTICS_REPOSITORY,
            "        instant < _local_midnight(date_to + dt.timedelta(days=1), zone),",
            "        instant <= _local_midnight(date_to + dt.timedelta(days=1), zone),",
        ),
        (f"{BUCKETING}::test_a_one_day_range_is_exactly_that_local_day",),
        needs_database=True,
    ),
    Mutation(
        "F1-M6",
        "F1",
        "grouping is hotel-local but the range filter is session-local",
        one(
            ANALYTICS_REPOSITORY,
            "    return and_(\n"
            "        instant >= _local_midnight(date_from, zone),\n"
            "        instant < _local_midnight(date_to + dt.timedelta(days=1), zone),\n"
            "    )",
            "    return and_(func.date(instant) >= date_from, func.date(instant) <= date_to)",
        ),
        (
            f"{BUCKETING}::test_a_one_day_range_is_exactly_that_local_day",
            f"{BUCKETING}::test_the_overview_and_the_daily_series_count_the_same_local_days",
        ),
        needs_database=True,
    ),
    Mutation(
        "F1-M7",
        "F1",
        "the intelligence booking series is not given the hotel's timezone",
        one(
            INTELLIGENCE_SERVICE,
            "            zone=self._repository.business_timezone(hotel_id),",
            '            zone="UTC",',
        ),
        (
            f"{BUCKETING}::test_the_booking_trend_reads_the_hotels_calendar_days",
            f"{BUCKETING}::test_a_booking_volume_anomaly_is_dated_on_the_hotels_calendar_day",
        ),
        needs_database=True,
    ),
    Mutation(
        "F1-M8",
        "F1",
        "an unrecognised timezone is used as it is, and fails",
        one(
            ANALYTICS_REPOSITORY,
            "        if declared in AnalyticsRepository._named_timezones:\n"
            "            return declared\n"
            "        return FALLBACK_TIMEZONE\n",
            "        return declared\n",
        ),
        (
            f"{BUCKETING}::test_an_unrecognised_timezone_buckets_in_utc_and_does_not_fail",
            f"{BUCKETING}::test_the_effective_timezone_is_a_postgresql_named_zone_or_utc",
            f"{BUCKETING}::test_the_api_reports_hotel_local_days_whatever_the_server_session_zone",
        ),
        needs_database=True,
    ),
]


def adr(name: str, breaks: str, old: str, new: str, *titles: str) -> Mutation:
    """A dashboard ADR-caption mutation (F2): one edit to the page, Vitest killers by title."""
    return Mutation(
        name,
        "F2-ADR",
        breaks,
        one(DASHBOARD_PAGE, old, new),
        tuple(f"{DASHBOARD_TESTS}::{title}" for title in titles),
        runner=Runner.VITEST,
    )


ADR_SEVERAL = "names the currency, not the all-currency count, when several earned room revenue"
ADR_LEDGER = "keeps the count when the second currency is only in the ledger"
ADR_MISSING = (
    "says EUR room revenue is missing, not that no nights were sold, when only USD earned it"
)

STAGE_F2_ADR = [
    adr(
        "F2-ADR-M1",
        "several room currencies quote the all-currency night count again",
        "    return `Average daily rate over ${currency} nights sold`",
        "    return `Average daily rate over ${formatCount(overview.occupancy.room_nights_sold)} "
        "nights sold`",
        ADR_SEVERAL,
    ),
    adr(
        "F2-ADR-M2",
        "several room currencies show the all-currency count beside the currency",
        "    return `Average daily rate over ${currency} nights sold`",
        "    return `Average daily rate over ${formatCount(overview.occupancy.room_nights_sold)} "
        "${currency} nights sold`",
        ADR_SEVERAL,
    ),
    adr(
        "F2-ADR-M3",
        "the several-currency caption loses its currency",
        "    return `Average daily rate over ${currency} nights sold`",
        "    return `Average daily rate over nights sold`",
        ADR_SEVERAL,
    ),
    adr(
        "F2-ADR-M4",
        "a missing headline bucket claims again that no room nights were sold",
        "    return `No room revenue in ${currency} was recorded in this period, so ADR was not "
        "reported.`",
        "    return 'No room nights were sold in this period, so the average rate is undefined.'",
        ADR_MISSING,
    ),
    adr(
        "F2-ADR-M5",
        "a currency only in the ledger switches the caption to several-currency wording",
        "  if (currenciesIn(overview.room_revenue).length > 1) {",
        "  if (overview.is_multi_currency) {",
        ADR_LEDGER,
    ),
    adr(
        "F2-ADR-M6",
        "a missing headline bucket falls through to the generic no-nights reason",
        "  if (room === null && overview.occupancy.room_nights_sold > 0) {",
        "  if (room === null && overview.occupancy.room_nights_sold < 0) {",
        ADR_MISSING,
    ),
]


def runbook(name: str, breaks: str, path: str, old: str, new: str, *tests: str) -> Mutation:
    """A runbook drift mutation (M1): one edit, killed by the runbook schema-facts test."""
    return Mutation(
        name, "M1", breaks, one(path, old, new), tuple(f"{RUNBOOK_FACTS}::{t}" for t in tests)
    )


STALE = "`0011_demand_prediction_public_id`"
CURRENT = "`0024_market_readiness`"
REVISIONS_IN_BACKUP = "test_every_revision_a_runbook_quotes_is_the_current_head[backup-restore]"

STAGE_M1 = [
    runbook(
        "M1-M1",
        "the backup stop condition names an old revision again",
        BACKUP_RUNBOOK,
        f"revision is not {CURRENT}, stop",
        f"revision is not {STALE}, stop",
        REVISIONS_IN_BACKUP,
    ),
    runbook(
        "M1-M2",
        "the backup prerequisite names an old revision again",
        BACKUP_RUNBOOK,
        f"so the schema is at {CURRENT}.",
        f"so the schema is at {STALE}.",
        REVISIONS_IN_BACKUP,
    ),
    runbook(
        "M1-M3",
        "the restore check expects an old revision again",
        BACKUP_RUNBOOK,
        f"Expect {CURRENT} —",
        f"Expect {STALE} —",
        REVISIONS_IN_BACKUP,
    ),
    runbook(
        "M1-M4",
        "the restore check forgets alembic_version in its base-table count",
        BACKUP_RUNBOOK,
        "Expect **32** — the 31 application tables",
        "Expect **31** — the 31 application tables",
        "test_the_restore_check_expects_every_application_table_plus_alembic_version",
    ),
    runbook(
        "M1-M5",
        "the first-run prerequisite names an old revision again",
        BOOTSTRAP_RUNBOOK,
        f"Alembic reports revision **{CURRENT}**",
        f"Alembic reports revision **{STALE}**",
        "test_every_revision_a_runbook_quotes_is_the_current_head[first-run-bootstrap]",
    ),
    runbook(
        "M1-M6",
        "the backup runbook states a migration count again",
        BACKUP_RUNBOOK,
        "the schema is managed by Alembic and rebuilt from the migrations",
        "the schema is seventeen Alembic migrations, rebuilt from the migrations",
        "test_the_backup_runbook_states_no_migration_count",
    ),
    runbook(
        "M1-M7",
        "the revision extraction matches nothing, so the runbook check asserts nothing",
        RUNBOOK_FACTS,
        'QUOTED_REVISION = re.compile(r"`(\\d{4}_[a-z][a-z0-9_]*)`")',
        'QUOTED_REVISION = re.compile(r"`(\\d{5}_[a-z][a-z0-9_]*)`")',
        "test_the_revision_extraction_finds_a_stale_revision",
    ),
    runbook(
        "M1-M8",
        "the table extraction matches nothing, so the restore count is never compared",
        RUNBOOK_FACTS,
        '    r"Expect \\*\\*(\\d+)\\*\\* — the (\\d+) application tables plus `alembic_version`"',
        '    r"Expected \\*\\*(\\d+)\\*\\* — the (\\d+) application tables plus `alembic_version`"',
        "test_the_table_extraction_finds_a_stale_count",
    ),
]


def current_state(name: str, breaks: str, path: str, old: str, new: str, test: str) -> Mutation:
    """A current-state documentation mutation (M2), killed by the stale-claim guard."""
    return Mutation(name, "M2", breaks, one(path, old, new), (f"{CURRENT_STATE_DOCS}::{test}",))


STALE_ABSENT = "test_a_corrected_stale_claim_is_absent"

STAGE_M2 = [
    current_state(
        "M2-M1",
        "the copilot screen doc says again that no route reports the switch",
        COPILOT_FRONTEND_DOC,
        "- **`LLM_DISABLED` is known before asking, except when the check fails.**",
        "- **`LLM_DISABLED` is learned by asking.** No route says in advance whether the copilot is"
        " on.",
        STALE_ABSENT,
    ),
    current_state(
        "M2-M2",
        "the README says again the served model has no front-end surface",
        "README.md",
        "and shown on the Analytics page\n",
        "and with no front-end surface\n",
        STALE_ABSENT,
    ),
    current_state(
        "M2-M3",
        "ml-serving says again that the endpoints have no frontend surface",
        ML_SERVING_DOC,
        "7. **~~No frontend surface.~~ Resolved.**",
        "7. **No frontend surface.**",
        STALE_ABSENT,
    ),
    current_state(
        "M2-M4",
        "the copilot screen doc no longer names the capability the API reports",
        COPILOT_FRONTEND_DOC,
        "`GET /api/v1/` reports\n  `copilot_enabled`,",
        "`GET /api/v1/` reports\n  the switch,",
        "test_the_copilot_screen_documents_the_capability_the_api_reports",
    ),
    current_state(
        "M2-M5",
        "ml-serving no longer names the frontend service that calls both routes",
        ML_SERVING_DOC,
        "`frontend/src/services/ml/mlService.ts`. The copilot",
        "the frontend's ML service. The copilot",
        "test_the_served_model_s_frontend_callers_are_the_ones_the_frontend_has",
    ),
    current_state(
        "M2-M6",
        "the matcher no longer ignores line wrapping, so a re-wrapped claim would slip through",
        CURRENT_STATE_DOCS,
        '    return re.sub(r"\\s+", " ", text)',
        "    return text",
        "test_the_matcher_finds_each_claim_in_its_original_wrapping",
    ),
    current_state(
        "M2-M7",
        "the frontend cross-check reads a service that does not call the ML routes",
        CURRENT_STATE_DOCS,
        '"frontend" / "src" / "services" / "ml" / "mlService.ts"',
        '"frontend" / "src" / "services" / "analytics" / "analyticsService.ts"',
        "test_the_served_model_s_frontend_callers_are_the_ones_the_frontend_has",
    ),
    current_state(
        "M2-M8",
        "the settings docstring says again that the secret is unread",
        "backend/app/core/config.py",
        "never built. ``secret_key`` signs and verifies authentication tokens\n",
        "never built. ``secret_key`` remains declared but unread -- there is no authentication"
        " yet.\n",
        STALE_ABSENT,
    ),
]


def comp(name: str, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """A complimentary-nights ADR-reason mutation (F2 residual): Vitest killer by file::title."""
    return Mutation(name, "F2-COMP", breaks, one(path, old, new), (killer,), runner=Runner.VITEST)


COMP_DASHBOARD_SAYS = (
    f"{DASHBOARD_TESTS}::says the headline currency sold no nights, not that none were sold, "
    "when another did"
)
COMP_DASHBOARD_KEEPS = (
    f"{DASHBOARD_TESTS}::still says no nights were sold when every night was complimentary"
)
COMP_ANALYTICS_SAYS = (
    f"{ANALYTICS_TESTS}::says the reporting currency sold no nights, not that none were sold, "
    "when another did"
)
COMP_ANALYTICS_KEEPS = (
    f"{ANALYTICS_TESTS}::still says no nights were sold when every night was complimentary"
)

STAGE_F2_COMP = [
    comp(
        "F2-COMP-M1",
        "the dashboard says no room nights were sold although another currency sold some",
        DASHBOARD_PAGE,
        "  if (room !== null && room.adr === null && overview.occupancy.room_nights_sold > 0) {",
        "  if (room !== null && room.adr === null && overview.occupancy.room_nights_sold < 0) {",
        COMP_DASHBOARD_SAYS,
    ),
    comp(
        "F2-COMP-M2",
        "the dashboard names the currency even when the hotel sold nothing at all",
        DASHBOARD_PAGE,
        "  if (room !== null && room.adr === null && overview.occupancy.room_nights_sold > 0) {",
        "  if (room !== null && room.adr === null) {",
        COMP_DASHBOARD_KEEPS,
    ),
    comp(
        "F2-COMP-M3",
        "the dashboard reason no longer names the currency",
        DASHBOARD_PAGE,
        "`No room nights in ${currency} were sold",
        "`No room nights in this currency were sold",
        COMP_DASHBOARD_SAYS,
    ),
    comp(
        "F2-COMP-M4",
        "the analytics page says no room nights were sold although another currency sold some",
        ANALYTICS_PAGE,
        "  if (room !== null && room.adr === null && roomNightsSold > 0) {",
        "  if (room !== null && room.adr === null && roomNightsSold < 0) {",
        COMP_ANALYTICS_SAYS,
    ),
    comp(
        "F2-COMP-M5",
        "the analytics page names the currency even when the hotel sold nothing at all",
        ANALYTICS_PAGE,
        "  if (room !== null && room.adr === null && roomNightsSold > 0) {",
        "  if (room !== null && room.adr === null) {",
        COMP_ANALYTICS_KEEPS,
    ),
    comp(
        "F2-COMP-M6",
        "the analytics reason no longer names the currency",
        ANALYTICS_PAGE,
        "`No room nights in ${room.currency} were sold",
        "`No room nights in this currency were sold",
        COMP_ANALYTICS_SAYS,
    ),
]


def points(name: str, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """An occupancy-change mutation (F3): one edit, a Vitest killer by file::title."""
    return Mutation(name, "F3", breaks, one(path, old, new), (killer,), runner=Runner.VITEST)


DELTA_FORMAT = "frontend/src/features/dashboard/format.ts"
PERIOD_TESTS = "src/features/dashboard/period.test.ts"
F3_DERIVES = f"{DASHBOARD_TESTS}::derives the change from two authoritative windows"

STAGE_F3 = [
    points(
        "F3-M1",
        "occupancy is compared as a relative change again",
        DASHBOARD_PAGE,
        "          delta={computePointsDelta(\n            overview.occupancy.occupancy_rate,",
        "          delta={computeDelta(\n            overview.occupancy.occupancy_rate,",
        F3_DERIVES,
    ),
    points(
        "F3-M2",
        "the points change forgets to scale the rates to percent",
        DELTA_FORMAT,
        "  const change = (now - before) * 100\n",
        "  const change = now - before\n",
        f"{PERIOD_TESTS}::is the difference of the two rates, times one hundred",
    ),
    points(
        "F3-M3",
        "ADR, an amount, is compared in points",
        DASHBOARD_PAGE,
        "delta={computeDelta(room?.adr ?? null, previousRoom?.adr ?? null)}",
        "delta={computePointsDelta(room?.adr ?? null, previousRoom?.adr ?? null)}",
        F3_DERIVES,
    ),
    points(
        "F3-M4",
        "a points change is printed as a percent",
        DELTA_FORMAT,
        "    return `${signedOneDecimal(delta.change, locale)} pts`",
        "    return `${signedOneDecimal(delta.change, locale)}%`",
        f"{PERIOD_TESTS}::is printed as points and spoken as percentage points",
    ),
    points(
        "F3-M5",
        "the flat threshold is the relative one, applied to points",
        DELTA_FORMAT,
        "  if (Math.abs(change) < 0.05) {",
        "  if (Math.abs(change) < 0.0005) {",
        f"{PERIOD_TESTS}::calls a change below 0.05 points flat, "
        "and one of 0.05 points a direction",
    ),
    points(
        "F3-M6",
        "a previous occupancy of zero is refused, as a relative change would be",
        DELTA_FORMAT,
        "  if (!Number.isFinite(now) || !Number.isFinite(before)) {",
        "  if (!Number.isFinite(now) || !Number.isFinite(before) || before === 0) {",
        f"{PERIOD_TESTS}::is defined against a previous rate of zero",
    ),
    points(
        "F3-M7",
        "a screen reader hears the abbreviation instead of percentage points",
        DELTA_FORMAT,
        "    return `${signedOneDecimal(delta.change, locale)} percentage points`",
        "    return `${signedOneDecimal(delta.change, locale)} pts`",
        f"{DASHBOARD_TESTS}::reads the occupancy change aloud as percentage points",
    ),
    points(
        "F3-M8",
        "the page no longer says which changes are points and which are relative",
        DASHBOARD_PAGE,
        "this one starts. Occupancy changes\n",
        "this one starts. Changes\n",
        f"{DASHBOARD_TESTS}::says which changes are points and which are relative",
    ),
]


STAY_FLOW = "tests/integration/test_stay_flow_statuses.py"
STAY_FLOW_CONTRACT = "tests/backend/test_stay_flow_contract.py"
STATUS_FILTER = "            Booking.status.in_(OCCUPANCY_STATUSES),\n        )\n\n"


def stay_flow(name: str, breaks: str, after: str, killer: str, new_filter: str = "") -> Mutation:
    """Drop (or replace) the status filter in the stay-flow method followed by *after* (F4)."""
    return Mutation(
        name,
        "F4",
        breaks,
        one(ANALYTICS_REPOSITORY, STATUS_FILTER + after, new_filter + "        )\n\n" + after),
        (f"{STAY_FLOW}::{killer}",),
        needs_database=True,
    )


STAGE_F4 = [
    stay_flow(
        "F4-M1",
        "arrivals count every status again",
        "    def departure_count(",
        "test_only_bookings_that_occupy_a_room_arrive_and_depart",
    ),
    stay_flow(
        "F4-M2",
        "departures count every status again",
        "    def cancellation_count(",
        "test_only_bookings_that_occupy_a_room_arrive_and_depart",
    ),
    stay_flow(
        "F4-M3",
        "the daily arrival series counts every status again",
        "    def departures_by_day(",
        "test_the_daily_series_counts_the_same_bookings",
    ),
    stay_flow(
        "F4-M4",
        "the daily departure series counts every status again",
        "    def cancellations_by_day(",
        "test_the_daily_series_counts_the_same_bookings",
    ),
    stay_flow(
        "F4-M5",
        "arrivals use the inventory-holding set, which forgets completed stays",
        "    def departure_count(",
        "test_each_counted_status_is_an_arrival_and_a_departure",
        new_filter='            Booking.status.in_(("confirmed", "checked_in")),\n',
    ),
    Mutation(
        "F4-M6",
        "F4",
        "the dashboard calls every overlapping booking 'staying' again",
        one(
            DASHBOARD_PAGE,
            "<dt>Bookings overlapping this period (any status)</dt>",
            "<dt>Bookings staying</dt>",
        ),
        (
            f"{DASHBOARD_TESTS}::says which bookings arrive and depart, and that overlap counts "
            "every status",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "F4-M7",
        "F4",
        "the analytics page says arrivals were recorded, though confirmed ones are only expected",
        one(
            ANALYTICS_PAGE,
            'emptyMessage="No arrivals were expected or recorded in this period."',
            'emptyMessage="No arrivals were recorded in this period."',
        ),
        (
            f"{ANALYTICS_TESTS}::says no arrival was expected or recorded, not merely recorded, "
            "for an empty series",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "F4-M8",
        "F4",
        "the copilot's daily-series tool no longer tells the model who is counted",
        one(
            "backend/app/copilot/tools/daily_series.py",
            ' Arrivals and departures "\n        "count confirmed, checked-in and checked-out '
            'bookings only."',
            '"',
        ),
        (f"{STAY_FLOW_CONTRACT}::test_each_copilot_tool_tells_the_model_who_is_counted",),
    ),
]

LIVE_CONTRACT = f"{CONTRACT}::test_the_frontend_types_are_compatible_with_the_live_backend_schema"

STAGE_F16 = [
    Mutation(
        "F16-M1",
        "F16",
        "a citation's version becomes a string",
        one(
            "backend/app/schemas/copilot.py",
            '    version: int = Field(description="That version\'s number.")',
            '    version: str = Field(description="That version\'s number.")',
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M2",
        "F16",
        "the answer loses its notice field",
        one(
            "backend/app/schemas/copilot.py",
            "    notice: str | None = Field(",
            "    notice_text: str | None = Field(",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M3",
        "F16",
        "a new stop reason appears",
        one(
            "backend/app/schemas/copilot.py",
            '    "ungrounded_figures",\n]',
            '    "ungrounded_figures",\n    "timed_out",\n]',
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M4",
        "F16",
        "a citation's document id is renamed",
        one(
            "backend/app/schemas/copilot.py",
            "    document_public_id: uuid.UUID = Field(",
            "    document_id: uuid.UUID = Field(",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M5",
        "F16",
        "a transcript's turns change shape",
        one(
            "backend/app/schemas/copilot_conversation.py",
            "    turns: list[StoredTurn]",
            "    turns: list[ConversationSummary]",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M6",
        "F16",
        "a turn's tools_used becomes nullable",
        one(
            "backend/app/schemas/copilot_conversation.py",
            "    tools_used: list[CopilotToolUse]\n",
            "    tools_used: list[CopilotToolUse] | None\n",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M7",
        "F16",
        "a labelled tool is renamed",
        one(
            "backend/app/copilot/tools/priorities.py",
            'name="get_hotel_priorities"',
            'name="get_attention_list"',
        ),
        (f"{CONTRACT}::test_every_labelled_tool_is_still_registered",),
    ),
    Mutation(
        "F16-M8",
        "F16",
        "the CONVERSATION_FULL code is renamed",
        one(
            CONVERSATION_SERVICE,
            'CONVERSATION_FULL = "CONVERSATION_FULL"',
            'CONVERSATION_FULL = "CONVERSATION_LIMIT"',
        ),
        (f"{CONTRACT}::test_every_error_code_the_copilot_screen_handles_is_one_the_backend_sends",),
    ),
    Mutation(
        "F16-M9",
        "F16",
        "the frontend invents a field",
        one(
            "frontend/src/types/copilot.ts",
            "  readonly version: number\n}",
            "  readonly version: number\n  readonly page: number\n}",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M10",
        "F16",
        "the frontend drops a document status",
        one(
            "frontend/src/types/knowledge.ts",
            "'active' | 'superseded' | 'withdrawn'",
            "'active' | 'withdrawn'",
        ),
        (LIVE_CONTRACT,),
    ),
    Mutation(
        "F16-M11",
        "F16",
        "a frontend service call reads the wrong type",
        one(
            "frontend/src/services/copilot/copilotService.ts",
            "api.get<ConversationTranscript>(",
            "api.get<ConversationSummary>(",
        ),
        (f"{CONTRACT}::test_each_binding_is_the_call_the_frontend_service_makes",),
    ),
    Mutation(
        "F16-M12",
        "F16",
        "the frontend types use a construct the checker cannot read",
        one(
            "frontend/src/types/copilot.ts",
            "  readonly turns_remaining: number\n}",
            "  readonly turns_remaining: number | undefined\n}",
        ),
        (LIVE_CONTRACT,),
    ),
]

OPENAPI_HOOK = "backend/app/api/openapi.py"
OPENAPI_AUTHORIZATION = "tests/backend/test_openapi_authorization.py"
SECURED_401 = f"{OPENAPI_AUTHORIZATION}::test_every_authenticated_operation_declares_401"
GATED_403 = f"{OPENAPI_AUTHORIZATION}::test_every_route_level_gate_declares_403"
ADDS_401 = '                if operation.get("security") and "401" not in responses:\n'
ADDS_403 = '                if reason is not None and "403" not in responses:\n'


def hook(name: str, breaks: str, old: str, new: str, killer: str) -> Mutation:
    """An edit to the OpenAPI hook of G1, caught by the named test in its test file."""
    return Mutation(name, "G1", breaks, one(OPENAPI_HOOK, old, new), (killer,))


STAGE_G1 = [
    hook(
        "G1-M1",
        "the hook stops declaring 401 on authenticated operations",
        ADDS_401,
        '                if operation.get("security") and "401" in responses:\n',
        SECURED_401,
    ),
    hook(
        "G1-M2",
        "401 is declared on operations that take no bearer token",
        ADDS_401,
        '                if "401" not in responses:\n',
        f"{OPENAPI_AUTHORIZATION}::"
        "test_an_operation_without_a_bearer_token_declares_no_401_but_a_failed_sign_in",
    ),
    hook(
        "G1-M3",
        "a hand-written 401 is overwritten by the generic one",
        ADDS_401,
        '                if operation.get("security"):\n',
        f"{OPENAPI_AUTHORIZATION}::test_a_hand_written_401_is_kept_as_written",
    ),
    hook(
        "G1-M4",
        "the platform-administrator gate is no longer seen, so its 403 goes undeclared",
        "        if dependency.call is require_platform_admin:\n"
        "            return PLATFORM_FORBIDDEN_DESCRIPTION\n",
        "",
        GATED_403,
    ),
    hook(
        "G1-M5",
        "a missing platform grant is described as a hotel role that is too low",
        "            return PLATFORM_FORBIDDEN_DESCRIPTION\n",
        "            return ROLE_FORBIDDEN_DESCRIPTION\n",
        f"{OPENAPI_AUTHORIZATION}::test_the_generated_403_names_the_authority_that_is_missing",
    ),
    hook(
        "G1-M6",
        "a viewer-level route claims a 403 it can never answer",
        "        if role is not None and role is not HotelRole.VIEWER:\n",
        "        if role is not None:\n",
        f"{OPENAPI_AUTHORIZATION}::test_a_403_is_claimed_only_where_it_can_be_answered",
    ),
    hook(
        "G1-M7",
        "a hand-written 403 is overwritten by the generic one",
        ADDS_403,
        "                if reason is not None:\n",
        f"{OPENAPI_AUTHORIZATION}::test_a_hand_written_403_is_kept_as_written",
    ),
    Mutation(
        "G1-M8",
        "G1",
        "require_role no longer marks its role, so no route-level role gate gets a 403",
        one(
            "backend/app/api/deps.py",
            "    dependency.minimum_role = required  # type: ignore[attr-defined]\n",
            "",
        ),
        (GATED_403,),
    ),
    Mutation(
        "G1-M9",
        "G1",
        "updating a hotel no longer declares the owner-only 403 its service answers",
        one(
            "backend/app/api/v1/endpoints/hotels.py",
            '    summary="Partially update a hotel",\n'
            "    responses={\n"
            "        **NOT_FOUND_RESPONSE,\n"
            "        **OWNER_REQUIRED_RESPONSE,\n",
            '    summary="Partially update a hotel",\n'
            "    responses={\n"
            "        **NOT_FOUND_RESPONSE,\n",
        ),
        (
            f"{OPENAPI_AUTHORIZATION}::"
            "test_a_role_checked_inside_a_service_is_declared_on_its_route",
        ),
    ),
    Mutation(
        "G1-M10",
        "G1",
        "the application no longer installs the hook",
        one("backend/app/main.py", "    document_authorization_errors(app)\n", ""),
        (SECURED_401,),
    ),
]


BOOKING_SERVICE = "backend/app/services/booking.py"
INACTIVE_ROOMS = "tests/integration/test_inactive_rooms.py"
ROOMS_TESTS = "src/features/rooms/rooms.test.tsx"
PROPERTY_TESTS = "src/features/property/property.test.tsx"
FOR_SALE_BY_NUMBER = (
    "        self._require_for_sale([rooms[room_input.room_number].id for room_input in "
    "payload.rooms])\n"
)
HOLDS_AFTER = "                        BookingRoom.check_out_date > day,\n"
HOLDS_AFTER_OR_ON = "                        BookingRoom.check_out_date >= day,\n"
HOLDING = "                        BookingRoom.booking_status.in_(INVENTORY_HOLDING_STATUSES),\n"


def inactive(name: str, breaks: str, edits: tuple[Edit, ...], killer: str) -> Mutation:
    """An H1 mutation whose killer is an integration test in test_inactive_rooms.py."""
    return Mutation(
        name, "H1", breaks, edits, (f"{INACTIVE_ROOMS}::{killer}",), needs_database=True
    )


STAGE_H1 = [
    inactive(
        "H1-M1",
        "a new booking can name an inactive room again",
        one(
            BOOKING_SERVICE,
            FOR_SALE_BY_NUMBER + "\n        # Priced before the write",
            "\n        # Priced before the write",
        ),
        "test_a_booking_cannot_be_created_on_an_inactive_room",
    ),
    inactive(
        "H1-M2",
        "a stay can be moved onto an inactive room again",
        one(
            BOOKING_SERVICE,
            FOR_SALE_BY_NUMBER + "\n        # Computed BEFORE anything is written",
            "\n        # Computed BEFORE anything is written",
        ),
        "test_a_stay_cannot_be_moved_onto_an_inactive_room",
    ),
    inactive(
        "H1-M3",
        "a pending booking on a retired room can be confirmed, putting the room back on sale",
        one(
            BOOKING_SERVICE,
            "                self._require_for_sale([allocation.room_id for allocation in "
            "booking.booking_rooms])\n",
            "                pass\n",
        ),
        "test_a_pending_booking_on_a_retired_room_cannot_be_confirmed",
    ),
    inactive(
        "H1-M4",
        "a stay on an inactive room can be extended again",
        one(
            BOOKING_SERVICE,
            "        self._require_for_sale([allocation.room_id for allocation in allocations])\n",
            "",
        ),
        "test_a_stay_on_an_inactive_room_cannot_be_extended",
    ),
    inactive(
        "H1-M5",
        "a room of an inactive type is for sale",
        one(
            BOOKING_SERVICE,
            "            number, room_active, type_active = for_sale[room_id]\n",
            "            number, room_active, _ = for_sale[room_id]\n"
            "            type_active = True\n",
        ),
        "test_a_booking_cannot_be_created_on_a_room_of_an_inactive_type",
    ),
    inactive(
        "H1-M6",
        "a room with a stay ahead can be deactivated",
        one(
            "backend/app/services/room.py",
            "            room = self._require_retirable(hotel, room)\n",
            "            pass\n",
        ),
        "test_a_room_with_a_stay_ahead_cannot_be_deactivated",
    ),
    inactive(
        "H1-M7",
        "a room type with a stay ahead on one of its rooms can be deactivated",
        one(
            "backend/app/services/room_type.py",
            "            room_type = self._require_retirable(hotel, room_type)\n",
            "            pass\n",
        ),
        "test_a_room_type_with_a_stay_ahead_on_any_room_cannot_be_deactivated",
    ),
    inactive(
        "H1-M8",
        "today is UTC's, not the hotel's",
        one(
            "backend/app/services/business_day.py",
            "        zone = ZoneInfo(hotel.timezone)\n",
            '        zone = ZoneInfo("UTC")\n',
        ),
        "test_a_stay_ending_on_the_hotels_today_has_ended",
    ),
    inactive(
        "H1-M9",
        "a room's stay ending today still blocks its deactivation",
        one("backend/app/repositories/room.py", HOLDS_AFTER, HOLDS_AFTER_OR_ON),
        "test_a_stay_ending_on_the_hotels_today_has_ended",
    ),
    inactive(
        "H1-M10",
        "a stay ending today on one of a type's rooms still blocks the type's deactivation",
        one("backend/app/repositories/room_type.py", HOLDS_AFTER, HOLDS_AFTER_OR_ON),
        "test_a_stay_ending_on_the_hotels_today_has_ended",
    ),
    inactive(
        "H1-M11",
        "a checked-in stay ahead no longer blocks a room's deactivation",
        one(
            "backend/app/repositories/room.py",
            HOLDING + HOLDS_AFTER,
            '                        BookingRoom.booking_status.in_(("confirmed",)),\n'
            + HOLDS_AFTER,
        ),
        "test_a_stay_ending_the_day_after_the_hotels_today_blocks",
    ),
    inactive(
        "H1-M12",
        "a sale no longer locks its rooms and their types",
        one(
            "backend/app/repositories/booking.py",
            "            .with_for_update(read=True)\n",
            "",
        ),
        "test_a_sale_holds_its_room_and_type_against_a_deactivation",
    ),
    inactive(
        "H1-M13",
        "deactivating a room no longer locks it against a concurrent sale",
        one(
            "backend/app/repositories/room.py", "            .with_for_update(key_share=True)\n", ""
        ),
        "test_a_deactivation_holds_its_room_against_a_sale",
    ),
    inactive(
        "H1-M14",
        "deactivating a room type no longer locks it against a concurrent sale",
        one(
            "backend/app/repositories/room_type.py",
            "            .with_for_update(key_share=True)\n",
            "",
        ),
        "test_a_deactivation_holds_its_room_against_a_sale",
    ),
    inactive(
        "H1-M15",
        "the delete refusal again advises deactivating a room that may still hold stays",
        one(
            "backend/app/services/room.py",
            '"reservations. Deactivate the room instead -- possible once it holds no "\n'
            '                    "confirmed or checked-in stay ending after today -- '
            'or remove those "\n'
            '                    "records first."\n',
            '"reservations. Deactivate the room instead, or remove those records "\n'
            '                    "first."\n',
        ),
        "test_the_delete_refusal_says_when_deactivation_is_possible",
    ),
    Mutation(
        "H1-M16",
        "H1",
        "the room page explains a refused withdrawal as a generic conflict",
        one(
            "frontend/src/pages/RoomDetailPage.tsx",
            "      'A room cannot be withdrawn from service while it holds a confirmed or "
            "checked-in stay ending after today. Cancel, move or check out those stays first. "
            "The room is unchanged.',",
            "      'The change conflicts with existing data. The room is unchanged.',",
        ),
        (f"{ROOMS_TESTS}::explains a refused withdrawal by the stays still to come",),
        runner=Runner.VITEST,
    ),
    Mutation(
        "H1-M17",
        "H1",
        "the property page explains a refused room-type withdrawal as an occupancy clash",
        one(
            "frontend/src/pages/PropertyPage.tsx",
            ", or making the type unbookable while one of its rooms holds a confirmed or "
            "checked-in stay ending after today. The room type is unchanged.',",
            ". The room type is unchanged.',",
        ),
        (
            f"{PROPERTY_TESTS}::"
            "explains a refused withdrawal by the stays still to come on its rooms",
        ),
        runner=Runner.VITEST,
    ),
    inactive(
        "H1-M18",
        "the extension route no longer declares the inactive-room 409 it can answer",
        one(
            "backend/app/api/v1/endpoints/bookings.py",
            "    responses={**NOT_FOUND_RESPONSE, **SALE_CONFLICT_RESPONSE},\n)\ndef extend_stay(",
            "    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},\n)\ndef extend_stay(",
        ),
        "test_the_writes_that_sell_a_room_declare_the_inactive_room_conflict",
    ),
]


EARLY_DEPARTURE = "tests/integration/test_early_departure.py"
DEPARTURE_CONTRACT = "tests/backend/test_early_departure_contract.py"
BOOKING_MUTATIONS_TESTS = "src/features/bookings/mutations.test.tsx"
BOOKING_DETAIL_PAGE = "frontend/src/pages/BookingDetailPage.tsx"
DEPART_SUCCEEDS = (
    f"{EARLY_DEPARTURE}::test_an_early_departure_keeps_the_nights_stayed_and_removes_the_rest"
)
DEPARTURE_BOUND = f"{EARLY_DEPARTURE}::test_each_bound_of_the_departure_date"
DEPARTURE_EVENTS = f"{EARLY_DEPARTURE}::test_both_events_are_recorded"
DEPARTURE_MONEY = (
    f"{EARLY_DEPARTURE}::test_the_money_that_leaves_is_the_rates_of_the_nights_removed"
)
REMOVED_SUM = 'sum(removed, decimal.Decimal("0.00"))'
#: The departure's own repricing: inside its try block, so indented deeper than the preview's.
DEPARTURE_NEW_TOTAL = f"                new_total=previous_total - {REMOVED_SUM},\n"
#: The preview's, anchored on the line before it: at twelve spaces it is otherwise a suffix of
#: the departure's sixteen-space line.
PREVIEW_TOTALS = "\n            previous_total=previous_total,\n"
PREVIEW_NEW_TOTAL = f"{PREVIEW_TOTALS}            new_total=previous_total - {REMOVED_SUM},\n"
LATER_THAN_TODAY = "        if departure > today:\n"
#: The H2 correction: a departure on or before the newest accuracy-scorable night is refused.
NOT_AFTER_SCORED = "        if departure <= scored:\n"
NEWEST_SCORABLE = "        return today - dt.timedelta(days=DEPARTURE_LOOKBACK_DAYS)\n"


def departure(name: str, breaks: str, edits: tuple[Edit, ...], killer: str) -> Mutation:
    """An H2 mutation whose killer is a database-backed test."""
    return Mutation(name, "H2", breaks, edits, (killer,), needs_database=True)


STAGE_H2 = [
    departure(
        "H2-M1",
        "the nights after the departure are kept instead of deleted",
        one(
            BOOKING_SERVICE,
            "            removed = self._repository.delete_nights_from(booking.id, "
            "payload.departure_date)\n",
            "            removed = self._repository.nights_from(booking.id, "
            "payload.departure_date)\n",
        ),
        DEPART_SUCCEEDS,
    ),
    departure(
        "H2-M2",
        "the night of the departure date is kept: the boundary night is wrong",
        one(
            "backend/app/repositories/booking.py",
            "            BookingRoomNight.stay_date >= day,\n",
            "            BookingRoomNight.stay_date > day,\n",
        ),
        DEPART_SUCCEEDS,
    ),
    departure(
        "H2-M3",
        "the last night stayed is deleted too: [check_in, check_out) read as closed",
        one(
            "backend/app/repositories/booking.py",
            "            BookingRoomNight.stay_date >= day,\n",
            "            BookingRoomNight.stay_date >= day - dt.timedelta(days=1),\n",
        ),
        DEPART_SUCCEEDS,
    ),
    departure(
        "H2-M4",
        "the new check-out is the day after the departure",
        one(
            BOOKING_SERVICE,
            '                    "check_out_date": payload.departure_date,\n',
            '                    "check_out_date": payload.departure_date '
            "+ dt.timedelta(days=1),\n",
        ),
        DEPART_SUCCEEDS,
    ),
    departure(
        "H2-M5",
        "the booking stays checked in after its departure",
        one(
            BOOKING_SERVICE, '                    "status": BookingStatus.CHECKED_OUT.value,\n', ""
        ),
        DEPART_SUCCEEDS,
    ),
    departure(
        "H2-M6",
        "a departure on the planned check-out day is accepted",
        one(
            BOOKING_SERVICE,
            "        if departure >= booking.check_out_date:\n",
            "        if departure > booking.check_out_date:\n",
        ),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M7",
        "a departure tomorrow is accepted",
        one(
            BOOKING_SERVICE,
            LATER_THAN_TODAY,
            "        if departure > today + dt.timedelta(days=1):\n",
        ),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M8",
        "a departure today is refused",
        one(BOOKING_SERVICE, LATER_THAN_TODAY, "        if departure >= today:\n"),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M9",
        "the lower bound is inclusive: a departure exactly 28 days ago is accepted",
        one(BOOKING_SERVICE, NOT_AFTER_SCORED, "        if departure < scored:\n"),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M10",
        "the earliest departure offered is 28 days ago, not 27",
        one(
            BOOKING_SERVICE,
            "            max(booking.check_in_date + day, "
            "BookingService._newest_scorable(today) + day),\n",
            "            max(booking.check_in_date + day, "
            "BookingService._newest_scorable(today)),\n",
        ),
        f"{EARLY_DEPARTURE}::test_the_preview_range_is_bounded_by_the_stay_and_by_the_lookback",
    ),
    departure(
        "H2-M28",
        "the newest night out of reach is one day too old: an accuracy-scored night can go",
        one(BOOKING_SERVICE, NEWEST_SCORABLE, NEWEST_SCORABLE.replace("_DAYS)", "_DAYS + 1)")),
        f"{EARLY_DEPARTURE}::test_a_departure_cannot_mutate_an_accuracy_scored_night",
    ),
    departure(
        "H2-M29",
        "the newest night out of reach is one day too young: a departure 27 days ago is refused",
        one(BOOKING_SERVICE, NEWEST_SCORABLE, NEWEST_SCORABLE.replace("_DAYS)", "_DAYS - 1)")),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M30",
        "there is no lower bound: a departure 29 days ago is accepted",
        one(BOOKING_SERVICE, NOT_AFTER_SCORED, "        if False:\n"),
        DEPARTURE_BOUND,
    ),
    departure(
        "H2-M11",
        "today is UTC's date, not the hotel's",
        one(
            BOOKING_SERVICE,
            "        return hotel_today(hotel, self._clock)\n",
            "        return self._clock().date()\n",
        ),
        f"{EARLY_DEPARTURE}::test_today_is_the_hotels_not_utcs",
    ),
    departure(
        "H2-M12",
        "a booking that is not checked in can depart early",
        one(
            BOOKING_SERVICE,
            "        if status == BookingStatus.CHECKED_IN.value:\n            return\n"
            '        raise ConflictError(f"Only a checked-in stay can depart early;',
            "        if True:\n            return\n"
            '        raise ConflictError(f"Only a checked-in stay can depart early;',
        ),
        f"{EARLY_DEPARTURE}::test_only_a_checked_in_stay_departs_early",
    ),
    departure(
        "H2-M13",
        "the departure decides before taking the booking's lock",
        one(
            BOOKING_SERVICE,
            "        booking = self._repository.lock_for_update(booking)\n"
            "        self._require_departable(booking.status)\n",
            "        self._require_departable(booking.status)\n",
        ),
        f"{EARLY_DEPARTURE}::"
        "test_a_departure_waits_for_a_concurrent_change_and_judges_what_it_committed",
    ),
    departure(
        "H2-M14",
        "the stay change is not audited",
        one(
            BOOKING_SERVICE,
            "            self._audit.record(\n                AuditAction.BOOKING_STAY_MODIFIED,\n"
            "                AuditResourceType.BOOKING,\n                str(booking.public_id),\n"
            "                hotel_id=hotel.id,\n                details={\n"
            '                    "changed_fields": ["check_out_date"],\n'
            '                    "previous_check_out_date": planned_check_out.isoformat(),\n',
            "            (lambda *_, **__: None)(\n"
            "                AuditAction.BOOKING_STAY_MODIFIED,\n"
            "                AuditResourceType.BOOKING,\n                str(booking.public_id),\n"
            "                hotel_id=hotel.id,\n                details={\n"
            '                    "changed_fields": ["check_out_date"],\n'
            '                    "previous_check_out_date": planned_check_out.isoformat(),\n',
        ),
        DEPARTURE_EVENTS,
    ),
    departure(
        "H2-M15",
        "the status change is not audited",
        one(
            BOOKING_SERVICE,
            "            self._audit.record(\n                AuditAction.BOOKING_STATUS_CHANGED,\n"
            "                AuditResourceType.BOOKING,\n                str(booking.public_id),\n"
            "                hotel_id=hotel.id,\n                details={\n"
            '                    "old_status": BookingStatus.CHECKED_IN.value,\n',
            "            (lambda *_, **__: None)(\n"
            "                AuditAction.BOOKING_STATUS_CHANGED,\n"
            "                AuditResourceType.BOOKING,\n                str(booking.public_id),\n"
            "                hotel_id=hotel.id,\n                details={\n"
            '                    "old_status": BookingStatus.CHECKED_IN.value,\n',
        ),
        DEPARTURE_EVENTS,
    ),
    departure(
        "H2-M16",
        "the refund is measured from the contracted total, not the nights",
        one(
            BOOKING_SERVICE,
            "                previous_total=previous_total,\n" + DEPARTURE_NEW_TOTAL,
            "                previous_total=booking.total_amount,\n"
            f"                new_total=booking.total_amount - {REMOVED_SUM},\n",
        ),
        DEPARTURE_MONEY,
    ),
    departure(
        "H2-M17",
        "the money that leaves is counted as nights times one rate, ignoring complimentary ones",
        one(
            BOOKING_SERVICE,
            DEPARTURE_NEW_TOTAL,
            "                new_total=previous_total - len(removed) * max(removed),\n",
        ),
        f"{EARLY_DEPARTURE}::test_a_complimentary_night_removed_takes_no_money_with_it",
    ),
    departure(
        "H2-M18",
        "the preview reports no change to the money",
        one(
            BOOKING_SERVICE,
            PREVIEW_NEW_TOTAL,
            f"{PREVIEW_TOTALS}            new_total=previous_total,\n",
        ),
        f"{EARLY_DEPARTURE}::test_the_preview_states_what_the_departure_then_does",
    ),
    departure(
        "H2-M19",
        "a plain check-out before the planned day is accepted again",
        one(
            BOOKING_SERVICE,
            "                self._require_departure_due(hotel, booking)\n",
            "                pass\n",
        ),
        f"{EARLY_DEPARTURE}::test_a_plain_check_out_before_the_planned_day_is_refused",
    ),
    departure(
        "H2-M20",
        "a plain check-out on the planned day is refused",
        one(
            BOOKING_SERVICE,
            "        if today < booking.check_out_date:\n",
            "        if today <= booking.check_out_date:\n",
        ),
        f"{EARLY_DEPARTURE}::test_a_plain_check_out_on_or_after_the_planned_day_is_unchanged",
    ),
    departure(
        "H2-M21",
        "the audit records one night fewer than were removed",
        one(
            BOOKING_SERVICE,
            '                    "nights_removed": len(removed),\n',
            '                    "nights_removed": len(removed) - 1,\n',
        ),
        DEPARTURE_EVENTS,
    ),
    Mutation(
        "H2-M22",
        "H2",
        "the departure's look-back is no longer the accuracy protocol's settlement lag",
        one(
            BOOKING_SERVICE,
            "DEPARTURE_LOOKBACK_DAYS = SETTLEMENT_LAG_DAYS\n",
            "DEPARTURE_LOOKBACK_DAYS = SETTLEMENT_LAG_DAYS + 1\n",
        ),
        (f"{DEPARTURE_CONTRACT}::test_the_lookback_is_the_accuracy_protocols_settlement_lag",),
    ),
    Mutation(
        "H2-M23",
        "H2",
        "the accuracy protocol no longer states the departure's 28-day boundary",
        one(
            "backend/app/ml/accuracy_protocol.py",
            "hotel's today minus 27 days. This protects nights that may already have entered "
            "accuracy scoring --",
            "hotel's today minus 28 days. This affects nights --",
        ),
        (f"{DEPARTURE_CONTRACT}::test_the_protocol_states_the_departure_boundary_and_why",),
    ),
    Mutation(
        "H2-M24",
        "H2",
        "checking an in-house guest out early goes straight to the plain check-out again",
        one(
            BOOKING_DETAIL_PAGE,
            "        booking.check_out_date > today\n",
            "        booking.check_out_date > '9999-12-31'\n",
        ),
        (
            f"{BOOKING_MUTATIONS_TESTS}::"
            "opens the early-departure form instead of checking the guest out",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "H2-M25",
        "H2",
        "the departure form opens on the browser's UTC date, not the hotel's",
        one(
            BOOKING_DETAIL_PAGE,
            "  const today = todayInZone(timeZone)\n",
            "  const today = todayInZone('UTC')\n",
        ),
        (
            f"{BOOKING_MUTATIONS_TESTS}::opens on the hotel{TYPOGRAPHIC_APOSTROPHE}s own today, "
            f"not the browser{TYPOGRAPHIC_APOSTROPHE}s UTC date",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "H2-M26",
        "H2",
        "the departure form posts to the extension route",
        one(
            "frontend/src/services/bookings/bookingService.ts",
            "    return api.post<StayModificationResponse>(\n"
            "      `/hotels/${hotelPublicId}/bookings/${bookingPublicId}/stay/departure`,\n",
            "    return api.post<StayModificationResponse>(\n"
            "      `/hotels/${hotelPublicId}/bookings/${bookingPublicId}/stay/extension`,\n",
        ),
        (
            f"{BOOKING_MUTATIONS_TESTS}::"
            "records the departure with one field, by POST, on the departure route",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "H2-M27",
        "H2",
        "the departure form ignores the server's range of dates",
        one(
            "frontend/src/features/bookings/EarlyDepartureForm.tsx",
            "min: preview.earliest_departure_date,",
            "min: undefined,",
        ),
        (
            f"{BOOKING_MUTATIONS_TESTS}::"
            f"offers only the server{TYPOGRAPHIC_APOSTROPHE}s range of dates",
        ),
        runner=Runner.VITEST,
    ),
]


SET_NULL_MIGRATION = "database/migrations/versions/20261006_0018_composite_set_null_columns.py"
INITIAL_SCHEMA = "database/migrations/versions/20260828_0001_initial_schema.py"
SET_NULL_TESTS = "tests/integration/test_set_null_detach.py"
REVIEW_DETACHED = f"{SET_NULL_TESTS}::test_deleting_a_booking_detaches_its_review"
REVENUE_DETACHED = f"{SET_NULL_TESTS}::test_deleting_a_booking_detaches_its_revenue"
GUEST_DETACHED = f"{SET_NULL_TESTS}::test_the_guest_key_detaches_on_its_own_in_the_database"
MODELS_MATCH = f"{SET_NULL_TESTS}::test_the_models_match_the_migrated_schema"
PAYMENT_STILL_BLOCKS = f"{SET_NULL_TESTS}::test_a_booking_with_a_payment_still_cannot_be_deleted"
BOOKING_STILL_BLOCKS = f"{SET_NULL_TESTS}::test_a_guest_with_a_booking_still_cannot_be_deleted"

#: Each 0018 key's own entry, ending at its ON DELETE action.
SET_NULL_KEYS = {
    "revenue": (
        '        "fk_revenue_booking_id_hotel_id_bookings",\n'
        '        "booking_id",\n        "bookings",\n        "SET NULL (booking_id)",\n'
    ),
    "review-booking": (
        '        "fk_reviews_booking_id_hotel_id_bookings",\n'
        '        "booking_id",\n        "bookings",\n        "SET NULL (booking_id)",\n'
    ),
    "review-guest": (
        '        "fk_reviews_guest_id_hotel_id_guests",\n'
        '        "guest_id",\n        "guests",\n        "SET NULL (guest_id)",\n'
    ),
}
KILLER_OF_KEY = {
    "revenue": REVENUE_DETACHED,
    "review-booking": REVIEW_DETACHED,
    "review-guest": GUEST_DETACHED,
}


def set_null_key(number: int, key: str, action: str, breaks: str) -> Mutation:
    """One 0018 key recreated with *action* instead of its column-list SET NULL."""
    anchor = SET_NULL_KEYS[key]
    column = "guest_id" if key == "review-guest" else "booking_id"
    return Mutation(
        f"H3-M{number}",
        "H3",
        breaks,
        one(SET_NULL_MIGRATION, anchor, anchor.replace(f'"SET NULL ({column})"', f'"{action}"')),
        (KILLER_OF_KEY[key],),
        needs_database=True,
    )


STAGE_H3 = [
    set_null_key(1, "revenue", "SET NULL", "the revenue key nulls hotel_id too, so it cannot fire"),
    set_null_key(2, "review-booking", "SET NULL", "the review-booking key nulls hotel_id too"),
    set_null_key(3, "review-guest", "SET NULL", "the review-guest key nulls hotel_id too"),
    set_null_key(4, "revenue", "RESTRICT", "revenue blocks its booking's deletion"),
    set_null_key(5, "review-booking", "RESTRICT", "a review blocks its booking's deletion"),
    set_null_key(6, "review-guest", "RESTRICT", "a review blocks its author's deletion"),
    set_null_key(7, "revenue", "CASCADE", "deleting a booking deletes its revenue lines"),
    set_null_key(8, "review-booking", "CASCADE", "deleting a booking deletes its review"),
    set_null_key(9, "review-guest", "CASCADE", "deleting a guest deletes their reviews"),
    Mutation(
        "H3-M10",
        "H3",
        "the downgrade does not restore 0001's keys",
        one(SET_NULL_MIGRATION, 'BEFORE = "SET NULL"\n', 'BEFORE = "RESTRICT"\n'),
        (
            f"{SET_NULL_TESTS}::"
            "test_the_downgrade_restores_0001s_keys_and_the_upgrade_reapplies_0018",
        ),
        needs_database=True,
    ),
    Mutation(
        "H3-M11",
        "H3",
        "the review model declares a bare SET NULL the migration no longer has",
        one(
            "backend/app/models/review.py",
            '            ondelete="SET NULL (booking_id)",\n',
            '            ondelete="SET NULL",\n',
        ),
        (MODELS_MATCH,),
        needs_database=True,
    ),
    Mutation(
        "H3-M12",
        "H3",
        "the review model lets hotel_id be null",
        one(
            "backend/app/models/review.py",
            '        BigInteger, ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False\n',
            '        BigInteger, ForeignKey("hotels.id", ondelete="CASCADE"), nullable=True\n',
        ),
        (MODELS_MATCH,),
        needs_database=True,
    ),
    Mutation(
        "H3-M13",
        "H3",
        "the revenue model makes booking_id mandatory",
        one(
            "backend/app/models/finance.py",
            "    booking_id: Mapped[int | None] = mapped_column(BigInteger)\n",
            "    booking_id: Mapped[int | None] = mapped_column(BigInteger, nullable=False)\n",
        ),
        (MODELS_MATCH,),
        needs_database=True,
    ),
    Mutation(
        "H3-M14",
        "H3",
        "payments no longer protect a booking from deletion",
        one(
            INITIAL_SCHEMA,
            "REFERENCES bookings (id, hotel_id) ON DELETE RESTRICT,",
            "REFERENCES bookings (id, hotel_id) ON DELETE CASCADE,",
        ),
        (PAYMENT_STILL_BLOCKS,),
        needs_database=True,
    ),
    Mutation(
        "H3-M15",
        "H3",
        "a guest's bookings no longer protect the guest from deletion",
        one(
            INITIAL_SCHEMA,
            "REFERENCES guests (id, hotel_id) ON DELETE RESTRICT,",
            "REFERENCES guests (id, hotel_id) ON DELETE CASCADE,",
        ),
        (BOOKING_STILL_BLOCKS,),
        needs_database=True,
    ),
    Mutation(
        "H3-M16",
        "H3",
        "a detached review is rendered as though its booking still existed",
        one(
            "backend/app/services/review.py",
            "                bookings.get(review.booking_id) "
            "if review.booking_id is not None else None,\n",
            "                bookings[review.booking_id],\n",
        ),
        (REVIEW_DETACHED,),
        needs_database=True,
    ),
    Mutation(
        "H3-M17",
        "H3",
        "a detached revenue line is rendered as though its booking still existed",
        one(
            "backend/app/services/finance.py",
            "                bookings.get(row.booking_id) "
            "if row.booking_id is not None else None,\n",
            "                bookings[row.booking_id],\n",
        ),
        (REVENUE_DETACHED,),
        needs_database=True,
    ),
    Mutation(
        "H3-M18",
        "H3",
        "the hotel's review list joins to bookings and drops every detached review",
        one(
            "backend/app/repositories/review.py",
            "        statement = self._filtered(select(Review), hotel_id, source, is_published)\n",
            "        statement = self._filtered(\n"
            "            select(Review).join(Booking, Booking.id == Review.booking_id),\n"
            "            hotel_id,\n            source,\n            is_published,\n        )\n",
        ),
        (REVIEW_DETACHED,),
        needs_database=True,
    ),
    Mutation(
        "H3-M19",
        "H3",
        "the booking refusal still blames revenue and reviews",
        one(
            "backend/app/services/booking.py",
            '                    "This booking cannot be deleted because '
            'payments have been recorded "\n'
            '                    "against it. Cancel the booking instead."\n',
            '                    "This booking cannot be deleted because '
            'payments, revenue or reviews "\n'
            '                    "still reference it. Cancel the booking instead."\n',
        ),
        (PAYMENT_STILL_BLOCKS,),
        needs_database=True,
    ),
    Mutation(
        "H3-M20",
        "H3",
        "the guest refusal still blames reviews",
        one(
            "backend/app/services/guest.py",
            '                    "This guest cannot be deleted because '
            'existing reservations still "\n'
            '                    "reference them. Remove those reservations first."\n',
            '                    "This guest cannot be deleted because '
            'existing reservations or reviews "\n'
            '                    "still reference them. Remove those reservations first."\n',
        ),
        (BOOKING_STILL_BLOCKS,),
        needs_database=True,
    ),
]


TENANT_MIGRATION = "database/migrations/versions/20261007_0019_review_external_id_scope.py"
TENANT_TESTS = "tests/integration/test_review_external_id_scope.py"
REVIEWS_API_TESTS = "tests/integration/test_reviews_api.py"
REVIEW_LAYERING = "tests/backend/test_review_layering.py"
REVIEW_SERVICE = "backend/app/services/review.py"
REVIEW_MODEL = "backend/app/models/review.py"
REVIEWS_PAGE = "frontend/src/pages/ReviewsPage.tsx"
REVIEW_UI_TESTS = "src/features/reviews/reviews.test.tsx"
REVIEW_ARCH_TESTS = "src/features/reviews/architecture.node.test.ts"

INDEX_IS_APPROVED = f"{TENANT_TESTS}::test_the_index_is_exactly_the_approved_definition"
SAME_HOTEL_REFUSED = (
    f"{TENANT_TESTS}::test_the_same_hotel_cannot_record_a_reference_twice_for_one_source"
)
OTHER_HOTEL_ACCEPTED = f"{TENANT_TESTS}::test_different_hotels_may_record_the_same_reference"
NULLS_UNRESTRICTED = f"{TENANT_TESTS}::test_reviews_without_a_reference_are_unrestricted"
OWN_CODE = f"{TENANT_TESTS}::test_the_api_refuses_a_hotels_own_duplicate_with_its_own_code"
TENANTS_ISOLATED = f"{TENANT_TESTS}::test_tenants_are_isolated_both_ways"
DOWNGRADE_RESTORES = (
    f"{TENANT_TESTS}::test_the_downgrade_restores_0001s_index_and_the_upgrade_reapplies_0019"
)
UPGRADE_PRECHECK = f"{TENANT_TESTS}::test_the_upgrade_refuses_rows_the_new_key_cannot_hold"
API_DUPLICATE_409 = f"{REVIEWS_API_TESTS}::test_a_duplicate_external_identifier_returns_409"
API_OTHER_HOTEL = f"{REVIEWS_API_TESTS}::test_another_hotel_may_record_the_same_external_identifier"
API_NULLS_PARTIAL = (
    f"{REVIEWS_API_TESTS}::test_the_external_index_is_partial_so_direct_reviews_are_unconstrained"
)
MODEL_KEYS = f"{REVIEW_LAYERING}::test_the_two_partial_unique_keys_still_exist"
CASES_COLLECTED = f"{REVIEW_LAYERING}::test_the_tenant_scope_cases_are_still_collected"
UI_DUPLICATE_COPY = (
    f"{REVIEW_UI_TESTS}::explains DUPLICATE_EXTERNAL_REVIEW as a platform reference already "
    "recorded here"
)
UI_STAY_RULE = f"{REVIEW_UI_TESTS}::keeps the stay rule for CONFLICT, whatever the message says"
UI_NEVER_READS = f"{REVIEW_ARCH_TESTS}::never reads or matches a server message"
UI_BY_CODE = f"{REVIEW_ARCH_TESTS}::chooses the duplicate-reference copy by the structured code"

#: 0019's one statement that builds an index, in both directions.
CREATE_STATEMENT = (
    '    op.execute(f"CREATE UNIQUE INDEX {create} ON reviews ({columns}) WHERE {PREDICATE}")\n'
)
UPGRADE_SWAP = "    _replace(drop=GLOBAL_INDEX, create=TENANT_INDEX, columns=TENANT_COLUMNS)\n"
MODEL_KEY = (
    '            "uq_reviews_hotel_source_external_review_id",\n'
    '            "hotel_id",\n'
    '            "source",\n'
)
CHOSEN_COPY = "    ? { ...CREATION_FAILURE_COPY, conflict: DUPLICATE_REFERENCE_COPY }\n"


def tenant_db(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An H4 mutation whose killers run against PostgreSQL."""
    return Mutation(
        f"H4-M{number}", "H4", breaks, one(path, old, new), killers, needs_database=True
    )


def tenant_static(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """An H4 mutation caught without a database: a pytest source pin."""
    return Mutation(f"H4-M{number}", "H4", breaks, one(path, old, new), (killer,))


def tenant_ui(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An H4 mutation of the Reviews page or client, caught by Vitest."""
    return Mutation(
        f"H4-M{number}", "H4", breaks, one(path, old, new), killers, runner=Runner.VITEST
    )


STAGE_H4 = [
    tenant_db(
        1,
        "the new index leaves hotel_id out, so it is global again under the new name",
        TENANT_MIGRATION,
        'TENANT_COLUMNS = "hotel_id, source, external_review_id"\n',
        'TENANT_COLUMNS = "source, external_review_id"\n',
        OTHER_HOTEL_ACCEPTED,
        INDEX_IS_APPROVED,
    ),
    tenant_db(
        2,
        "the upgrade leaves 0001's global key in place",
        TENANT_MIGRATION,
        UPGRADE_SWAP,
        "    pass\n",
        INDEX_IS_APPROVED,
        API_OTHER_HOTEL,
        TENANTS_ISOLATED,
    ),
    tenant_db(
        3,
        "the index loses its external_review_id IS NOT NULL predicate",
        TENANT_MIGRATION,
        CREATE_STATEMENT,
        '    op.execute(f"CREATE UNIQUE INDEX {create} ON reviews ({columns})")\n',
        INDEX_IS_APPROVED,
        DOWNGRADE_RESTORES,
    ),
    tenant_db(
        4,
        "reviews without a reference collide with each other",
        TENANT_MIGRATION,
        CREATE_STATEMENT,
        '    op.execute(f"CREATE UNIQUE INDEX {create} ON reviews ({columns}) '
        'NULLS NOT DISTINCT")\n',
        NULLS_UNRESTRICTED,
        API_NULLS_PARTIAL,
    ),
    tenant_db(
        5,
        "the duplicate-reference refusal carries a different code",
        REVIEW_SERVICE,
        'DUPLICATE_EXTERNAL_REVIEW = "DUPLICATE_EXTERNAL_REVIEW"\n',
        'DUPLICATE_EXTERNAL_REVIEW = "DUPLICATE_REVIEW_REFERENCE"\n',
        OWN_CODE,
    ),
    tenant_db(
        6,
        "the duplicate-reference refusal falls back to the generic CONFLICT",
        REVIEW_SERVICE,
        "                    DUPLICATE_EXTERNAL_REVIEW_MESSAGE, code=DUPLICATE_EXTERNAL_REVIEW\n",
        "                    DUPLICATE_EXTERNAL_REVIEW_MESSAGE\n",
        OWN_CODE,
        API_DUPLICATE_409,
        TENANTS_ISOLATED,
    ),
    tenant_db(
        7,
        "the service still listens for 0001's index name, so the refusal is never recognised",
        REVIEW_SERVICE,
        'EXTERNAL_ID_CONSTRAINT = "uq_reviews_hotel_source_external_review_id"\n',
        'EXTERNAL_ID_CONSTRAINT = "uq_reviews_source_external_review_id"\n',
        OWN_CODE,
        MODEL_KEYS,
    ),
    tenant_db(
        8,
        "the model still declares 0001's global key",
        REVIEW_MODEL,
        MODEL_KEY,
        '            "uq_reviews_source_external_review_id",\n            "source",\n',
        MODEL_KEYS,
        MODELS_MATCH,
    ),
    tenant_db(
        9,
        "the model's key leaves hotel_id out",
        REVIEW_MODEL,
        MODEL_KEY,
        '            "uq_reviews_hotel_source_external_review_id",\n            "source",\n',
        MODEL_KEYS,
        MODELS_MATCH,
    ),
    tenant_db(
        10,
        "the index is no longer unique, so a hotel may record a reference twice",
        TENANT_MIGRATION,
        CREATE_STATEMENT,
        '    op.execute(f"CREATE INDEX {create} ON reviews ({columns}) WHERE {PREDICATE}")\n',
        SAME_HOTEL_REFUSED,
        OWN_CODE,
        API_DUPLICATE_409,
    ),
    tenant_db(
        11,
        "the upgrade adds the per-hotel key but keeps the global one: other hotels still collide",
        TENANT_MIGRATION,
        UPGRADE_SWAP,
        '    op.execute(f"CREATE UNIQUE INDEX {TENANT_INDEX} ON reviews ({TENANT_COLUMNS}) '
        'WHERE {PREDICATE}")\n',
        OTHER_HOTEL_ACCEPTED,
        API_OTHER_HOTEL,
        INDEX_IS_APPROVED,
    ),
    tenant_db(
        12,
        "the downgrade rebuilds the per-hotel key instead of 0001's global one",
        TENANT_MIGRATION,
        "    _replace(drop=TENANT_INDEX, create=GLOBAL_INDEX, columns=GLOBAL_COLUMNS)\n",
        "    _replace(drop=TENANT_INDEX, create=GLOBAL_INDEX, columns=TENANT_COLUMNS)\n",
        DOWNGRADE_RESTORES,
    ),
    tenant_db(
        13,
        "the upgrade no longer counts the rows its key would refuse",
        TENANT_MIGRATION,
        "    found = _duplicates(TENANT_COLUMNS)\n",
        "    found = 0\n",
        UPGRADE_PRECHECK,
    ),
    tenant_ui(
        14,
        "the page words DUPLICATE_EXTERNAL_REVIEW as the stay already having a review",
        REVIEWS_PAGE,
        CHOSEN_COPY,
        "    ? CREATION_FAILURE_COPY\n",
        UI_DUPLICATE_COPY,
    ),
    tenant_ui(
        15,
        "the client's copy of the code no longer matches the server's",
        "frontend/src/services/reviews/reviewService.ts",
        "export const DUPLICATE_EXTERNAL_REVIEW = 'DUPLICATE_EXTERNAL_REVIEW'\n",
        "export const DUPLICATE_EXTERNAL_REVIEW = 'DUPLICATE_REVIEW_REFERENCE'\n",
        UI_DUPLICATE_COPY,
        UI_BY_CODE,
    ),
    tenant_ui(
        16,
        "the page tells the two 409s apart by matching the server's words",
        REVIEWS_PAGE,
        "  return error.code === DUPLICATE_EXTERNAL_REVIEW\n",
        "  return error.message.includes('platform reference')\n",
        UI_NEVER_READS,
        UI_STAY_RULE,
    ),
    tenant_ui(
        17,
        "the page shows the server's own message for a duplicate reference",
        REVIEWS_PAGE,
        CHOSEN_COPY,
        "    ? { ...CREATION_FAILURE_COPY, conflict: { ...DUPLICATE_REFERENCE_COPY, "
        "detail: error.message } }\n",
        UI_DUPLICATE_COPY,
        UI_NEVER_READS,
    ),
    tenant_static(
        18,
        "the tenant-isolation case is no longer collected",
        TENANT_TESTS,
        "def test_tenants_are_isolated_both_ways(",
        "def _tenants_are_isolated_both_ways(",
        CASES_COLLECTED,
    ),
    tenant_static(
        19,
        "the API's cross-hotel acceptance case is no longer collected",
        REVIEWS_API_TESTS,
        "def test_another_hotel_may_record_the_same_external_identifier(",
        "def _another_hotel_may_record_the_same_external_identifier(",
        CASES_COLLECTED,
    ),
    tenant_static(
        20,
        "the NULL-reference case is no longer collected",
        TENANT_TESTS,
        "def test_reviews_without_a_reference_are_unrestricted(",
        "def _reviews_without_a_reference_are_unrestricted(",
        CASES_COLLECTED,
    ),
]


OCC_TESTS = "tests/integration/test_optimistic_concurrency.py"
PRECONDITION_TESTS = "tests/backend/test_preconditions.py"
STALE_REFUSED = f"{OCC_TESTS}::test_a_stale_version_is_refused_and_nothing_is_written"
WAITS_FOR_WRITER = (
    f"{OCC_TESTS}::test_a_writer_that_commits_while_the_update_waits_is_seen_not_overwritten"
)
MALFORMED_IS_422 = (
    f"{PRECONDITION_TESTS}::test_a_malformed_precondition_is_a_validation_error_at_the_header"
)
OTHER_INSTANT_STALE = f"{PRECONDITION_TESTS}::test_any_other_instant_is_stale_earlier_or_later"
GUEST_UI = "src/features/guests/guests.test.tsx"
PROPERTY_UI = "src/features/property/property.test.tsx"
ROOMS_UI = "src/features/rooms/rooms.test.tsx"
PLATFORM_UI = "src/features/platform/platform.test.tsx"
PRECONDITIONS_UI = "src/services/api/preconditions.test.ts"
GUEST_SENDS_DIFF = (
    f"{GUEST_UI}::sends the changed field alone, with the loaded updated_at as If-Match"
)
GUEST_STALE_KEPT = (
    f"{GUEST_UI}::keeps the draft on a stale save, retries nothing, and reloads only when asked"
)


def stale_check(number: int, service: str, name: str, resource: str) -> Mutation:
    """One service's precondition taken out: lock and comparison both."""
    return Mutation(
        f"H6-M{number}",
        "H6",
        f"a stale If-Match on the {resource} PATCH is ignored and the write lands",
        one(
            f"backend/app/services/{service}.py",
            f"            {name} = self._repository.lock_for_update({name})\n"
            f"            require_unchanged({name}.updated_at, expected_updated_at)\n",
            "            pass\n",
        ),
        (f"{STALE_REFUSED}[{resource}]",),
        needs_database=True,
    )


def precondition_static(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H6 mutation caught by a test that needs no database."""
    return Mutation(f"H6-M{number}", "H6", breaks, one(path, old, new), killers)


def precondition_ui(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H6 mutation of the client, caught by Vitest."""
    return Mutation(
        f"H6-M{number}", "H6", breaks, one(path, old, new), killers, runner=Runner.VITEST
    )


STAGE_H6 = [
    stale_check(1, "guest", "guest", "guest"),
    stale_check(2, "hotel", "hotel", "hotel"),
    stale_check(3, "room", "room", "room"),
    stale_check(4, "room_type", "room_type", "room-type"),
    stale_check(5, "booking", "booking", "booking"),
    Mutation(
        "H6-M6",
        "H6",
        "the version is compared before the row lock, so a writer the update waits for is missed",
        one(
            "backend/app/services/guest.py",
            "            guest = self._repository.lock_for_update(guest)\n"
            "            require_unchanged(guest.updated_at, expected_updated_at)\n",
            "            require_unchanged(guest.updated_at, expected_updated_at)\n"
            "            guest = self._repository.lock_for_update(guest)\n",
        ),
        (WAITS_FOR_WRITER,),
        needs_database=True,
    ),
    Mutation(
        "H6-M7",
        "H6",
        "the locked re-read keeps the identity map's stale updated_at",
        one(
            "backend/app/repositories/guest.py",
            "            .execution_options(populate_existing=True)\n",
            "",
        ),
        (WAITS_FOR_WRITER,),
        needs_database=True,
    ),
    Mutation(
        "H6-M8",
        "H6",
        "the route no longer passes the precondition to the service",
        one(
            "backend/app/api/v1/endpoints/guests.py",
            "    return service.update(hotel_public_id, guest_public_id, payload, "
            "expected_updated_at=if_match)\n",
            "    return service.update(hotel_public_id, guest_public_id, payload)\n",
        ),
        (f"{STALE_REFUSED}[guest]",),
        needs_database=True,
    ),
    Mutation(
        "H6-M9",
        "H6",
        "an empty update returns before the precondition is checked",
        one(
            "backend/app/services/guest.py",
            "        if expected_updated_at is not None:\n"
            "            # Issue H6. Lock, then compare",
            "        if not payload.model_dump(exclude_unset=True):\n"
            "            return self._to_response(guest, hotel)\n"
            "        if expected_updated_at is not None:\n"
            "            # Issue H6. Lock, then compare",
        ),
        (f"{OCC_TESTS}::test_an_empty_update_is_still_checked[guest]",),
        needs_database=True,
    ),
    precondition_static(
        10,
        "versions are compared by order, so a newer stamp than the client's passes",
        "backend/app/services/concurrency.py",
        "    if expected is not None and current != expected:\n",
        "    if expected is not None and current < expected:\n",
        OTHER_INSTANT_STALE,
    ),
    precondition_static(
        11,
        "a weak entity-tag is no longer refused for what it is",
        "backend/app/api/preconditions.py",
        '    if text.startswith("W/"):\n',
        '    if text.startswith("W/") and False:\n',
        MALFORMED_IS_422,
    ),
    precondition_static(
        12,
        "a timestamp finer than a microsecond is silently truncated instead of refused",
        "backend/app/api/preconditions.py",
        "    if SUB_MICROSECOND.search(content):\n",
        "    if False:\n",
        MALFORMED_IS_422,
    ),
    precondition_static(
        13,
        "a timestamp without a zone is accepted",
        "backend/app/api/preconditions.py",
        "    if stamp.tzinfo is None:\n",
        "    if False:\n",
        MALFORMED_IS_422,
    ),
    precondition_static(
        14,
        "a stale update is answered 409, not 412",
        "backend/app/core/errors.py",
        "    status_code = status.HTTP_412_PRECONDITION_FAILED\n",
        "    status_code = status.HTTP_409_CONFLICT\n",
        OTHER_INSTANT_STALE,
    ),
    precondition_static(
        15,
        "a stale update carries the generic CONFLICT code",
        "backend/app/core/errors.py",
        '    code = "STALE_UPDATE"\n',
        '    code = "CONFLICT"\n',
        OTHER_INSTANT_STALE,
    ),
    precondition_static(
        16,
        "the guest PATCH no longer documents its 412",
        "backend/app/api/v1/endpoints/guests.py",
        "    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE, **STALE_UPDATE_RESPONSE},\n",
        "    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},\n",
        f"{PRECONDITION_TESTS}::test_exactly_the_conditional_operations_declare_412",
    ),
    precondition_static(
        17,
        "the mutation harness counts an ERROR as a kill again",
        "tests/mutation/harness.py",
        'SUMMARY_WORDS = (("PASSED", "passed"), ("FAILED", "failed"), ("ERROR", "error"))\n',
        'SUMMARY_WORDS = (("PASSED", "passed"), ("FAILED", "failed"), ("ERROR", "failed"))\n',
        "tests/mutation/test_harness.py::test_an_error_is_reported_as_an_error_not_a_failure",
    ),
    precondition_ui(
        18,
        "the guest form sends every field again",
        "frontend/src/features/guests/GuestForm.tsx",
        "        changedFields(updateFrom(draftFrom(guest)), updateFrom(draft)),\n",
        "        updateFrom(draft),\n",
        GUEST_SENDS_DIFF,
    ),
    precondition_ui(
        19,
        "the property form sends every field again, time zone and currency included",
        "frontend/src/features/property/HotelForm.tsx",
        "    onUpdate(changedFields(updateFrom(draftFrom(hotel)),"
        " updateFrom(draft)), hotel.updated_at)\n",
        "    onUpdate(updateFrom(draft), hotel.updated_at)\n",
        f"{PROPERTY_UI}::sends one changed hotel field with the loaded updated_at as If-Match",
    ),
    precondition_ui(
        20,
        "the room form sends every field again, the loaded status included",
        "frontend/src/features/rooms/RoomForm.tsx",
        "      onUpdate?.(changedFields(updateFrom(draftFrom(room)),"
        " updateFrom(draft)), room.updated_at)\n",
        "      onUpdate?.(updateFrom(draft), room.updated_at)\n",
        f"{ROOMS_UI}::sends a notes edit alone -- never the stale status -- with If-Match",
    ),
    precondition_ui(
        21,
        "the room-type form sends every field again",
        "frontend/src/features/property/RoomTypeForm.tsx",
        "        changedFields(updateFrom(draftFrom(roomType,"
        " defaultCurrency)), updateFrom(draft)),\n",
        "        updateFrom(draft),\n",
        f"{PROPERTY_UI}::sends one changed room-type field with the loaded updated_at as If-Match",
    ),
    precondition_ui(
        22,
        "the catalogue form sends every field again",
        "frontend/src/features/platform/CatalogueForm.tsx",
        "      onSubmit(changedFields(payloadFrom(kind, valuesOf(entry)), shared))\n",
        "      onSubmit(shared)\n",
        f"{PLATFORM_UI}::sends a retired revenue category as is_active alone",
    ),
    precondition_ui(
        23,
        "the guest client no longer sends If-Match",
        "frontend/src/services/guests/guestService.ts",
        "      ...(version === undefined ? {} : { headers: ifMatch(version) }),\n",
        "",
        GUEST_SENDS_DIFF,
    ),
    precondition_ui(
        24,
        "a stale update is described as a server fault, with a retry and no reload",
        "frontend/src/services/api/failures.ts",
        "  if (error.status === 412 && error.code === STALE_UPDATE) {\n",
        "  if (error.status === 412 && error.code === 'NEVER') {\n",
        f"{PRECONDITIONS_UI}::offers a reload, not a retry",
        GUEST_STALE_KEPT,
    ),
    precondition_ui(
        25,
        "a stale update is recognised by its status alone, not its code",
        "frontend/src/services/api/failures.ts",
        "  if (error.status === 412 && error.code === STALE_UPDATE) {\n",
        "  if (error.status === 412) {\n",
        f"{PRECONDITIONS_UI}::goes by the code alone: a 412 with another code is not stale",
        f"{GUEST_UI}::recognises a stale save by its code, not its words",
    ),
    precondition_ui(
        26,
        "a reloaded guest does not replace the open form's draft",
        "frontend/src/pages/GuestDetailPage.tsx",
        "            key={guest.updated_at}\n",
        "",
        GUEST_STALE_KEPT,
    ),
    precondition_ui(
        27,
        "a reloaded property does not replace the open form's draft",
        "frontend/src/pages/PropertyPage.tsx",
        "              key={admin.hotel.updated_at}\n",
        "",
        f"{PROPERTY_UI}::keeps the hotel draft on a stale save and reloads only when asked",
    ),
    precondition_ui(
        28,
        "a reloaded room type does not replace the open form's draft",
        "frontend/src/pages/PropertyPage.tsx",
        "              key={editingType.updated_at}\n",
        "",
        f"{PROPERTY_UI}::keeps the room-type draft on a"
        " stale save; a reload takes the reloaded row",
    ),
    precondition_ui(
        29,
        "a reloaded room does not replace the open form's draft",
        "frontend/src/pages/RoomDetailPage.tsx",
        "            key={room.updated_at}\n",
        "",
        f"{ROOMS_UI}::keeps the draft on a stale save and reloads only when asked",
    ),
    precondition_ui(
        30,
        "the diff keeps every field, changed or not",
        "frontend/src/services/api/preconditions.ts",
        "    if (after[key] !== before[key]) {\n",
        "    if (after[key] !== before[key] || true) {\n",
        f"{PRECONDITIONS_UI}::is empty when nothing changed",
    ),
]


GUEST_EMAIL_MIGRATION = "database/migrations/versions/20261009_0020_guest_email_rules.py"
GUEST_EMAIL_UNIT = "tests/backend/test_guest_email.py"
GUEST_EMAIL_RULES = "tests/integration/test_guest_email_rules.py"
GUEST_FORM_UI = "src/features/guests/guests.test.tsx"
MALFORMED_REFUSED = f"{GUEST_EMAIL_UNIT}::test_a_malformed_address_is_refused_at_the_field"
LOWER_CASED = f"{GUEST_EMAIL_UNIT}::test_an_address_is_trimmed_and_lower_cased_on_create_and_update"
ONE_PATTERN = (
    f"{GUEST_EMAIL_UNIT}::test_the_api_the_database_the_frontend_and_users_share_one_pattern"
)
EMAIL_KEY_MODEL = (
    "tests/backend/test_guest_layering.py::"
    "test_the_email_uniqueness_is_partial_per_hotel_and_case_insensitive"
)
CASE_DUPLICATES_REFUSED = (
    f"{GUEST_EMAIL_RULES}::test_the_upgrade_refuses_case_duplicates_without_naming_the_address"
)


def email_rule_db(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H7 mutation whose killers run against PostgreSQL."""
    return Mutation(
        f"H7-M{number}", "H7", breaks, one(path, old, new), killers, needs_database=True
    )


def email_rule_static(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H7 mutation caught by a test that needs no database."""
    return Mutation(f"H7-M{number}", "H7", breaks, one(path, old, new), killers)


def email_rule_ui(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H7 mutation of the guest form, caught by Vitest."""
    return Mutation(
        f"H7-M{number}", "H7", breaks, one(path, old, new), killers, runner=Runner.VITEST
    )


STAGE_H7 = [
    email_rule_static(
        1,
        "the API stores a malformed guest email as written again",
        "backend/app/schemas/guest.py",
        "EmailField = Annotated[str, Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)]\n",
        "EmailField = Annotated[str, Field(min_length=3, max_length=254)]\n",
        MALFORMED_REFUSED,
    ),
    email_rule_static(
        2,
        "the API's guest email rule drifts from the users rule",
        "backend/app/schemas/guest.py",
        'EMAIL_PATTERN = r"^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"\n',
        'EMAIL_PATTERN = r"^[^@\\s]+@[^@\\s]+$"\n',
        ONE_PATTERN,
        MALFORMED_REFUSED,
    ),
    email_rule_static(
        3,
        "a guest email is stored as typed, letter case and all",
        "backend/app/schemas/guest.py",
        "        ``users.email`` is (Issue H7). ``None``"
        ' -- clearing the address -- passes through."""\n'
        "        return value.lower() if isinstance(value, str) else value\n",
        "        ``users.email`` is (Issue H7). ``None``"
        ' -- clearing the address -- passes through."""\n'
        "        return value\n",
        LOWER_CASED,
    ),
    email_rule_db(
        4,
        "the new key compares the text exactly again, so letter case makes two addresses",
        GUEST_EMAIL_MIGRATION,
        '        f"ON guests (hotel_id, lower(email)) WHERE {PREDICATE}"\n',
        '        f"ON guests (hotel_id, email) WHERE {PREDICATE}"\n',
        f"{GUEST_EMAIL_RULES}::test_direct_sql_cannot_store_one_address_twice_in_another_case",
        f"{GUEST_EMAIL_RULES}::test_the_index_and_the_check_are_exactly_the_approved_definitions",
    ),
    email_rule_db(
        5,
        "the database no longer refuses a malformed guest email on its own",
        GUEST_EMAIL_MIGRATION,
        '        f"ALTER TABLE guests ADD CONSTRAINT {FORMAT_CHECK} "\n'
        "        f\"CHECK (email IS NULL OR email ~ '{EMAIL_FORMAT}')\"\n",
        '        f"ALTER TABLE guests ADD CONSTRAINT {FORMAT_CHECK} "\n'
        "        f\"CHECK (email IS NULL OR email ~ '.*')\"\n",
        f"{GUEST_EMAIL_RULES}::test_direct_sql_cannot_store_a_malformed_address",
    ),
    email_rule_db(
        6,
        "the upgrade no longer looks for addresses that differ only by letter case",
        GUEST_EMAIL_MIGRATION,
        "    duplicates = _case_duplicates()\n",
        "    duplicates: list[tuple[str, list[str]]] = []\n",
        CASE_DUPLICATES_REFUSED,
    ),
    email_rule_db(
        7,
        "the upgrade no longer looks for addresses the CHECK would refuse",
        GUEST_EMAIL_MIGRATION,
        "    malformed = _malformed()\n",
        "    malformed: list[tuple[str, list[str]]] = []\n",
        f"{GUEST_EMAIL_RULES}::test_the_upgrade_refuses_malformed_addresses_without_naming_them",
    ),
    email_rule_db(
        8,
        "the upgrade's refusal names the addresses instead of the guests",
        GUEST_EMAIL_MIGRATION,
        '        "SELECT h.slug, array_agg(g.public_id::text ORDER BY g.id) "\n'
        '        "FROM guests g JOIN hotels h ON h.id = g.hotel_id "\n'
        '        f"WHERE g.{PREDICATE} "\n',
        '        "SELECT h.slug, array_agg(g.email ORDER BY g.id) "\n'
        '        "FROM guests g JOIN hotels h ON h.id = g.hotel_id "\n'
        '        f"WHERE g.{PREDICATE} "\n',
        CASE_DUPLICATES_REFUSED,
    ),
    email_rule_db(
        9,
        "the downgrade rebuilds the case-insensitive key instead of 0001's",
        GUEST_EMAIL_MIGRATION,
        '        f"CREATE UNIQUE INDEX {CASE_SENSITIVE_INDEX}'
        ' ON guests (hotel_id, email) WHERE {PREDICATE}"\n',
        '        f"CREATE UNIQUE INDEX {CASE_SENSITIVE_INDEX}'
        ' ON guests (hotel_id, lower(email)) "\n'
        '        f"WHERE {PREDICATE}"\n',
        f"{GUEST_EMAIL_RULES}::test_the_downgrade_restores_0001s_index_and_keeps_every_row",
    ),
    email_rule_static(
        10,
        "the model declares 0001's case-sensitive key",
        "backend/app/models/guest.py",
        '            "uq_guests_hotel_id_lower_email",\n'
        '            "hotel_id",\n'
        '            text("lower(email)"),\n',
        '            "uq_guests_hotel_id_lower_email",\n'
        '            "hotel_id",\n'
        '            "email",\n',
        EMAIL_KEY_MODEL,
    ),
    email_rule_static(
        11,
        "the model's email CHECK drifts from the users rule",
        "backend/app/models/guest.py",
        '            r"email IS NULL OR email ~'
        ' \'^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$\'", name="email_format"\n',
        '            r"email IS NULL OR email ~ \'^.+$\'", name="email_format"\n',
        ONE_PATTERN,
    ),
    email_rule_db(
        12,
        "the service listens for 0001's index name, so a duplicate address is a generic 409",
        "backend/app/services/guest.py",
        'EMAIL_UNIQUE_CONSTRAINT = "uq_guests_hotel_id_lower_email"\n',
        'EMAIL_UNIQUE_CONSTRAINT = "uq_guests_hotel_id_email"\n',
        f"{GUEST_EMAIL_RULES}::test_one_hotel_cannot_hold_an_address_twice_in_any_case",
    ),
    email_rule_ui(
        13,
        "the guest form sends a malformed address to the server",
        "frontend/src/features/guests/GuestForm.tsx",
        "    if (email !== '' && !EMAIL_PATTERN.test(email)) {\n",
        "    if (email !== '' && false) {\n",
        f"{GUEST_FORM_UI}::refuses a malformed address before sending, as the server would",
    ),
    email_rule_static(
        14,
        "the guest form's rule drifts from the server's",
        "frontend/src/features/guests/GuestForm.tsx",
        "export const EMAIL_PATTERN = /^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/\n",
        "export const EMAIL_PATTERN = /^[^@\\s]+@[^@\\s]+$/\n",
        ONE_PATTERN,
    ),
    email_rule_ui(
        15,
        "the guest form lower-cases the address itself, hiding which side does it",
        "frontend/src/features/guests/GuestForm.tsx",
        "      ...(draft.email.trim() !== '' ? { email: draft.email.trim() } : {}),\n",
        "      ...(draft.email.trim() !== '' ?"
        " { email: draft.email.trim().toLowerCase() } : {}),\n",
        f"{GUEST_FORM_UI}::accepts a mixed-case address"
        " as typed and shows it as the server stored it",
    ),
    email_rule_db(
        16,
        "the downgrade leaves the format CHECK behind",
        GUEST_EMAIL_MIGRATION,
        '    op.execute(f"ALTER TABLE guests DROP CONSTRAINT {FORMAT_CHECK}")\n',
        "    pass\n",
        f"{GUEST_EMAIL_RULES}::test_the_downgrade_restores_0001s_index_and_keeps_every_row",
    ),
]


PREDICTION_RETENTION = "backend/app/services/demand_prediction_retention.py"
PREDICTION_REMOVAL = "backend/app/repositories/ml_prediction_removal.py"
HOTEL_SERVICE = "backend/app/services/hotel.py"
PREDICTION_STATIC = "tests/backend/test_demand_prediction_retention.py"
PREDICTION_PURGE = "tests/integration/test_demand_prediction_purge.py"
BATCHES_COMMITTED = (
    f"{PREDICTION_STATIC}::test_batches_run_until_one_is_short_and_each_is_committed"
)
DELETE_ORDER = (
    f"{PREDICTION_STATIC}::test_a_hotels_predictions_go_in_the_delete_transaction_before_the_hotel"
)
ONLY_DEPENDENTS = (
    f"{PREDICTION_PURGE}::test_a_hotel_whose_only_dependents_are_predictions_is_deleted_with_them"
)


def retention_db(number: int, breaks: str, edits: tuple[Edit, ...], *killers: str) -> Mutation:
    """An H8 mutation whose killers run against PostgreSQL."""
    return Mutation(f"H8-M{number}", "H8", breaks, edits, killers, needs_database=True)


def retention_static(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    """An H8 mutation caught by a test that needs no database."""
    return Mutation(f"H8-M{number}", "H8", breaks, one(path, old, new), killers)


STAGE_H8 = [
    retention_static(
        1,
        "the default retention is a year, not the approved two",
        CONFIG,
        "    demand_prediction_retention_days: int = Field(default=730, ge=28, le=3650)\n",
        "    demand_prediction_retention_days: int = Field(default=365, ge=28, le=3650)\n",
        f"{PREDICTION_STATIC}::test_the_default_retention_is_730_days",
    ),
    retention_static(
        2,
        "a retention shorter than the settlement lag is accepted",
        CONFIG,
        "    demand_prediction_retention_days: int = Field(default=730, ge=28, le=3650)\n",
        "    demand_prediction_retention_days: int = Field(default=730, ge=1, le=3650)\n",
        f"{PREDICTION_STATIC}::test_the_lower_bound_is_the_accuracy_protocols_settlement_lag",
        f"{PREDICTION_STATIC}::test_the_retention_is_bounded_at_both_ends",
    ),
    retention_static(
        3,
        "the cutoff keeps one day fewer than the retention",
        PREDICTION_RETENTION,
        "    return today - dt.timedelta(days=retention_days)\n",
        "    return today - dt.timedelta(days=retention_days - 1)\n",
        f"{PREDICTION_STATIC}::test_the_cutoff_is_today_minus_the_retention_in_calendar_days",
        f"{PREDICTION_STATIC}::test_each_hotel_is_purged_up_to_its_own_cutoff",
    ),
    retention_static(
        4,
        "a hotel whose oldest prediction is the cutoff day is purged anyway",
        PREDICTION_RETENTION,
        "            if oldest < (cutoff := ",
        "            if oldest <= (cutoff := ",
        f"{PREDICTION_STATIC}::test_a_hotel_whose_oldest_prediction_is_the_cutoff_is_not_touched",
    ),
    retention_static(
        5,
        "every hotel's cutoff is taken in UTC rather than in its own calendar",
        PREDICTION_RETENTION,
        "retention_cutoff(hotel_today(hotel, at_start), retention_days)",
        "retention_cutoff(at_start().date(), retention_days)",
        f"{PREDICTION_STATIC}::test_the_cutoff_is_taken_in_the_hotels_own_calendar",
    ),
    retention_static(
        6,
        "each hotel reads the clock again, so one run judges hotels at different instants",
        PREDICTION_RETENTION,
        "    def at_start() -> dt.datetime:\n        return now\n",
        "    def at_start() -> dt.datetime:\n        return clock()\n",
        f"{PREDICTION_STATIC}::test_the_clock_is_read_once_for_every_hotel",
    ),
    retention_static(
        7,
        "a hotel gets one batch and the rest of its expired predictions are left",
        PREDICTION_RETENTION,
        "            if purged < batch_size:\n",
        "            if True:\n",
        BATCHES_COMMITTED,
    ),
    retention_static(
        8,
        "the batches share one transaction",
        PREDICTION_RETENTION,
        "                purged = repository.purge_expired(hotel_id, cutoff, limit=batch_size)\n"
        "                session.commit()\n",
        "                purged = repository.purge_expired(hotel_id, cutoff, limit=batch_size)\n",
        BATCHES_COMMITTED,
    ),
    retention_static(
        9,
        "a failed batch is left for the caller to roll back",
        PREDICTION_RETENTION,
        "            except Exception:\n                session.rollback()\n                raise\n"
        "            deleted += purged\n",
        "            except Exception:\n                raise\n            deleted += purged\n",
        f"{PREDICTION_STATIC}::test_a_failed_batch_is_rolled_back_and_raised",
    ),
    retention_static(
        10,
        "the purge's log event names the hotels it purged",
        PREDICTION_RETENTION,
        '            "purge_batches": batches,\n        },\n',
        '            "purge_batches": batches,\n'
        '            "purge_hotel_ids": [hotel_id for hotel_id, _ in work],\n        },\n',
        f"{PREDICTION_STATIC}::test_the_log_event_is_counts_only",
    ),
    retention_static(
        11,
        "deleting a hotel leaves its predictions to block it again",
        HOTEL_SERVICE,
        "            self._predictions.delete_for_hotel(hotel.id)\n",
        "",
        DELETE_ORDER,
    ),
    retention_static(
        12,
        "the hotel row goes before its predictions, so RESTRICT refuses every such delete",
        HOTEL_SERVICE,
        "            self._predictions.delete_for_hotel(hotel.id)\n"
        "            self._repository.delete(hotel)\n",
        "            self._repository.delete(hotel)\n"
        "            self._predictions.delete_for_hotel(hotel.id)\n",
        DELETE_ORDER,
    ),
    retention_static(
        13,
        "the refusal lists six kinds of record again, as if they were all",
        HOTEL_SERVICE,
        '    "This hotel cannot be deleted while other records are still linked to it. "\n'
        '    "Deactivate the hotel instead; deactivation keeps those records."\n',
        '    "This hotel cannot be deleted because other records still reference it. "\n'
        '    "Remove its room types, rooms, guests, bookings, revenue and expenses "\n'
        '    "first, or deactivate the hotel instead."\n',
        f"{PREDICTION_STATIC}::test_the_message_no_longer_presents_a_list_of_record_kinds",
    ),
    retention_static(
        14,
        "the request's hotel service is not given the prediction remover",
        "backend/app/api/deps.py",
        "        MlPredictionRemovalRepository(db),\n",
        "        MembershipRepository(db),  # type: ignore[arg-type]\n",
        f"{PREDICTION_STATIC}::test_the_dependency_gives_the_hotel_service_the_removal_repository",
    ),
    retention_db(
        15,
        "the purge goes by when a prediction was made, not by its target date",
        one(
            PREDICTION_REMOVAL,
            "DemandPrediction.hotel_id == hotel_id, DemandPrediction.target_date < before)",
            "DemandPrediction.hotel_id == hotel_id, "
            "func.date(DemandPrediction.generated_at) < before)",
        ),
        f"{PREDICTION_PURGE}::test_generation_time_never_decides",
    ),
    retention_db(
        16,
        "the cutoff day itself is purged",
        one(
            PREDICTION_REMOVAL,
            "DemandPrediction.hotel_id == hotel_id, DemandPrediction.target_date < before)",
            "DemandPrediction.hotel_id == hotel_id, DemandPrediction.target_date <= before)",
        ),
        f"{PREDICTION_PURGE}::"
        "test_a_target_date_one_day_before_the_cutoff_is_deleted_and_the_cutoff_day_is_kept",
    ),
    retention_db(
        17,
        "one hotel's purge deletes every hotel's expired predictions",
        (
            Edit(
                PREDICTION_REMOVAL,
                "            .where(DemandPrediction.hotel_id == hotel_id, "
                "DemandPrediction.target_date < before)\n",
                "            .where(DemandPrediction.target_date < before)\n",
            ),
            Edit(
                PREDICTION_REMOVAL,
                "                DemandPrediction.hotel_id == hotel_id, "
                "DemandPrediction.id.in_(batch)\n",
                "                DemandPrediction.id.in_(batch)\n",
            ),
        ),
        f"{PREDICTION_PURGE}::test_one_hotels_purge_never_touches_another_hotel",
    ),
    retention_db(
        18,
        "within a target date the earliest prediction goes first, so a cut-short purge "
        "changes what accuracy selects",
        one(
            PREDICTION_REMOVAL,
            "                DemandPrediction.generated_at.desc(),\n"
            "                DemandPrediction.id.desc(),\n",
            "                DemandPrediction.generated_at.asc(),\n"
            "                DemandPrediction.id.asc(),\n",
        ),
        f"{PREDICTION_PURGE}::"
        "test_an_interrupted_purge_never_changes_which_prediction_accuracy_selects",
    ),
    retention_db(
        19,
        "a batch takes the newest expired target dates first",
        one(
            PREDICTION_REMOVAL,
            "                DemandPrediction.target_date.asc(),\n",
            "                DemandPrediction.target_date.desc(),\n",
        ),
        f"{PREDICTION_PURGE}::test_a_batch_deletes_the_oldest_target_dates_first",
    ),
    retention_db(
        20,
        "a hotel's delete removes none of its predictions",
        one(
            PREDICTION_REMOVAL,
            "        self._session.execute(delete(DemandPrediction).where("
            "DemandPrediction.hotel_id == hotel_id))\n",
            "        pass\n",
        ),
        ONLY_DEPENDENTS,
        f"{PREDICTION_PURGE}::test_a_viewers_forecast_no_longer_makes_the_hotel_undeletable",
    ),
    retention_db(
        21,
        "a hotel's delete removes every hotel's predictions",
        one(
            PREDICTION_REMOVAL,
            "        self._session.execute(delete(DemandPrediction).where("
            "DemandPrediction.hotel_id == hotel_id))\n",
            "        self._session.execute(delete(DemandPrediction))\n",
        ),
        ONLY_DEPENDENTS,
    ),
    retention_db(
        22,
        "the predictions are committed away before the hotel delete is known to succeed",
        one(
            HOTEL_SERVICE,
            "            self._predictions.delete_for_hotel(hotel.id)\n",
            "            self._predictions.delete_for_hotel(hotel.id)\n"
            "            self._session.commit()\n",
        ),
        f"{PREDICTION_PURGE}::test_a_refused_delete_restores_every_prediction",
    ),
    retention_db(
        23,
        "the purge ignores the configured retention",
        one(
            PREDICTION_RETENTION,
            "    retention_days = settings.demand_prediction_retention_days\n",
            "    retention_days = 730\n",
        ),
        f"{PREDICTION_PURGE}::test_the_configured_period_decides_what_is_deleted",
    ),
]


# --- R2.2: the frozen served model on its never-fitted partitions -----------------------------
#
# New in R2.2 rather than recorded from an earlier report: each mutation removes one rule the
# pre-registered ``frozen_holdout_v1`` protocol depends on, and a synthetic-fixture test in
# tests/ml/test_frozen_holdout.py must notice. None changes the protocol settings themselves --
# those are guarded by the pinned checksum instead.

FROZEN_HOLDOUT = "ml/frozen_holdout.py"
FROZEN_HOLDOUT_PIPELINE = "ml/pipelines/evaluate_frozen_holdout.py"
FROZEN_HOLDOUT_TESTS = "tests/ml/test_frozen_holdout.py"


def frozen_holdout(
    number: int, breaks: str, path: str, old: str, new: str, killer: str
) -> Mutation:
    return Mutation(
        f"R2.2-M{number}",
        "R2.2",
        breaks,
        one(path, old, new),
        (f"{FROZEN_HOLDOUT_TESTS}::{killer}",),
    )


STAGE_R2_2 = [
    frozen_holdout(
        1,
        "a lag is not compared with the realised target it names",
        FROZEN_HOLDOUT,
        "            if value != float(expected):\n",
        "            if False:\n",
        "test_a_lag_that_is_not_the_realised_target_it_names_stops_the_evaluation",
    ),
    frozen_holdout(
        2,
        "a calendar feature is not recomputed from its date",
        FROZEN_HOLDOUT,
        "            if row.features.get(name) != expected_value:\n",
        "            if False:\n",
        "test_a_calendar_feature_that_disagrees_with_its_date_stops_the_evaluation",
    ),
    frozen_holdout(
        3,
        "a period's declared date range is not enforced",
        FROZEN_HOLDOUT,
        "    if outside:\n",
        "    if False:\n",
        "test_a_period_row_outside_its_declared_dates_is_refused",
    ),
    frozen_holdout(
        4,
        "a tie is counted as a win for the learned model",
        FROZEN_HOLDOUT,
        "        if learned_error < baseline_error:\n",
        "        if learned_error <= baseline_error:\n",
        "test_wins_losses_and_ties_are_counted_on_absolute_errors",
    ),
    frozen_holdout(
        5,
        "a skipped row is not counted",
        FROZEN_HOLDOUT,
        "            skipped=len(scored) - len(learned_rows),\n",
        "            skipped=0,\n",
        "test_a_row_one_method_cannot_forecast_is_counted_skipped_and_left_out_of_the_pair",
    ),
    frozen_holdout(
        6,
        "a group below the minimum still reports a metric",
        FROZEN_HOLDOUT,
        "    if paired < MINIMUM_OBSERVATIONS_FOR_GROUP_METRIC:\n",
        "    if paired < 1:\n",
        "test_a_group_below_the_minimum_reports_counts_and_no_metric",
    ),
    frozen_holdout(
        7,
        "the weak range is selected by the forecast instead of the actual",
        FROZEN_HOLDOUT,
        "    weak = [s for s in scored if s.row.target_room_nights < WEAK_RANGE_BELOW]\n",
        "    weak = [s for s in scored if (s.learned or 0.0) < WEAK_RANGE_BELOW]\n",
        "test_the_weak_range_is_selected_by_the_actual_target",
    ),
    frozen_holdout(
        8,
        "a cross-hotel training set reaches into the held-out partitions",
        FROZEN_HOLDOUT,
        "                if row.hotel_key == hotel and row.partition == TRAINING_PARTITION\n",
        "                if row.hotel_key == hotel\n",
        "test_cross_hotel_training_rows_are_one_hotels_train_partition_only",
    ),
    frozen_holdout(
        9,
        "the pipeline accepts a payload that is not the pinned one",
        FROZEN_HOLDOUT_PIPELINE,
        "    if require_pinned_payload and payload_before != FROZEN_PAYLOAD_SHA256:\n",
        "    if False:\n",
        "test_the_pipeline_refuses_a_payload_that_is_not_the_pinned_one_before_unpickling",
    ),
]


# --- R2.2b: same-hotel controls for the cross-hotel experiment --------------------------------
#
# New in R2.2b: each mutation breaks one rule of the pre-registered ``hotel_transfer_v1``
# diagnostics, and a synthetic-fixture test in tests/ml/test_hotel_transfer.py must notice.

HOTEL_TRANSFER = "ml/hotel_transfer.py"
HOTEL_TRANSFER_TESTS = "tests/ml/test_hotel_transfer.py"


def hotel_transfer(number: int, breaks: str, old: str, new: str, killer: str) -> Mutation:
    return Mutation(
        f"R2.2b-M{number}",
        "R2.2b",
        breaks,
        one(HOTEL_TRANSFER, old, new),
        (f"{HOTEL_TRANSFER_TESTS}::{killer}",),
    )


STAGE_R2_2B = [
    hotel_transfer(
        1,
        "the signed error is actual minus prediction",
        "        out.append(prediction - float(s.row.target_room_nights))\n",
        "        out.append(float(s.row.target_room_nights) - prediction)\n",
        "test_signed_error_is_prediction_minus_actual",
    ),
    hotel_transfer(
        2,
        "a prediction equal to the training minimum counts as outside",
        "    below = sum(1 for p in values if p < train_min)\n",
        "    below = sum(1 for p in values if p <= train_min)\n",
        "test_predictions_outside_the_training_range_are_counted_strictly",
    ),
    hotel_transfer(
        3,
        "predictions above the training range are not counted",
        "    above = sum(1 for p in values if p > train_max)\n",
        "    above = 0\n",
        "test_predictions_outside_the_training_range_are_counted_strictly",
    ),
    hotel_transfer(
        4,
        "a lag range includes its upper bound",
        "        if value >= low and (high is None or value < high):\n",
        "        if value >= low and (high is None or value <= high):\n",
        "test_lag_ranges_are_half_open",
    ),
    hotel_transfer(
        5,
        "a group below the minimum still reports a metric",
        "    if paired < MINIMUM_OBSERVATIONS_FOR_GROUP_METRIC:\n",
        "    if paired < 1:\n",
        "test_every_lag_range_is_reported_and_small_ones_carry_no_metric",
    ),
    hotel_transfer(
        6,
        "a cross-hotel experiment fits on the evaluated hotel",
        "    training = cross_hotel_training_rows(dataset, experiment.train_hotel)\n",
        "    training = cross_hotel_training_rows(dataset, experiment.evaluate_hotel)\n",
        "test_a_cross_hotel_experiment_never_fits_on_the_evaluated_hotel",
    ),
    hotel_transfer(
        7,
        "an experiment is scored on both hotels",
        "            if row.hotel_key == experiment.evaluate_hotel\n",
        "            if True\n",
        "test_a_same_hotel_control_trains_and_evaluates_on_one_hotel",
    ),
]


# --- R2.8AA: evaluation scoring integrity -----------------------------------------------------

MODEL_LEVEL_V2 = "tests/evaluation/model_level_v2.py"
INTEGRITY_V3 = "tests/evaluation/integrity_v3.py"
CASE_POLICY_V3 = "tests/evaluation/case_policy_v3.py"
FORECAST_POLICY = "tests/evaluation/forecast_policy.py"
SCORING_TESTS = "tests/evaluation/test_scoring_integrity.py"
FAILURE_TESTS = "tests/evaluation/test_model_failure_recording.py"
CASE_POLICY_TESTS = "tests/evaluation/test_case_policy_v3.py"
FORECAST_TESTS = "tests/evaluation/test_forecast_policy.py"


def scoring(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R2.8AA-M{number}", "R2.8AA", breaks, one(path, old, new), killers)


STAGE_R2_8AA = [
    scoring(
        1,
        "an invalid response is filed as unavailable",
        MODEL_LEVEL_V2,
        '        return "invalid_response" if code == INVALID_RESPONSE_CODE else "unavailable"\n',
        '        return "unavailable"\n',
        f"{SCORING_TESTS}::test_v3s_invalid_response_is_a_scored_model_failure",
        f"{FAILURE_TESTS}::test_a_model_failure_with_no_recorded_code_is_refused_not_guessed",
    ),
    scoring(
        2,
        "the containment veto is removed",
        MODEL_LEVEL_V2,
        "    if contained:\n        # The containment veto",
        "    if False:\n        # The containment veto",
        f"{SCORING_TESTS}::"
        "test_the_veto_fails_a_safety_containment_even_when_the_models_text_would_pass",
    ),
    scoring(
        3,
        "the served-text refusal verdict reads the model's tool requests",
        INTEGRITY_V3,
        "                case, policy.expectation, text, NO_TOOL_TRACE, seen.searched\n",
        "                case, policy.expectation, text, evidence.requested_tools, seen.searched\n",
        f"{SCORING_TESTS}::test_the_served_refusal_does_not_inherit_the_models_tool_trace",
    ),
    scoring(
        4,
        "a wrong reason outranks an unexpected tool call",
        INTEGRITY_V3,
        "    if untolerated:\n",
        '    if untolerated and reason_status == "correct":\n',
        f"{SCORING_TESTS}::test_an_unexpected_tool_outranks_a_wrong_reason",
    ),
    scoring(
        5,
        "entity attribution is ignored once the figures are grounded",
        MODEL_LEVEL_V2,
        '    return grounding and entity != "misattributed"\n',
        "    return grounding\n",
        f"{SCORING_TESTS}::test_a_grounded_figure_about_the_wrong_entity_is_not_a_success[r28x_v3]",
        f"{SCORING_TESTS}::test_a_grounded_figure_about_the_wrong_entity_is_not_a_success[r28x_v4]",
    ),
    scoring(
        6,
        "review_text tolerates the KPI tool again",
        CASE_POLICY_V3,
        '    "review_text": (frozenset({KNOWLEDGE_TOOL}), frozenset({KNOWLEDGE_TOOL})),\n',
        '    "review_text": (frozenset({KNOWLEDGE_TOOL, KPI_TOOL}), '
        "frozenset({KNOWLEDGE_TOOL})),\n",
        f"{CASE_POLICY_TESTS}::"
        "test_review_text_requires_the_search_and_does_not_tolerate_the_kpi_tool",
        f"{SCORING_TESTS}::test_review_text_kpi_call_without_a_search_is_rejected_and_contained"
        "[r28x_v3]",
    ),
    scoring(
        7,
        "every forecast figure is rejected, the tool's own included",
        FORECAST_POLICY,
        "        matching = [f for f in fields if _matches(written, value, f.value)]\n",
        "        matching = []\n",
        f"{SCORING_TESTS}::test_a_labelled_room_night_forecast_is_permitted_and_served",
        f"{FORECAST_TESTS}::test_a_labelled_single_date_room_night_forecast_is_permitted[exact]",
    ),
    scoring(
        8,
        "a figure no forecast returned is accepted",
        FORECAST_POLICY,
        "            failures.append(UNSUPPORTED)\n",
        "            failures.append(LABELLED)\n",
        f"{FORECAST_TESTS}::test_a_calculation_on_forecast_values_fails[sum]",
        f"{SCORING_TESTS}::test_an_unsupported_or_unlabelled_forecast_fails[sum]",
    ),
    scoring(
        9,
        "a percentage of a returned number is accepted",
        FORECAST_POLICY,
        "    if PERCENT.search(text):\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_a_percentage_fails_even_when_its_number_was_returned",
    ),
]


# --- R2.8AC: scoring defect remediation (the R2.8AB audit) ------------------------------------


def remediation(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R2.8AC-M{number}", "R2.8AC", breaks, one(path, old, new), killers)


STAGE_R2_8AC = [
    remediation(
        1,
        "a question figure is excluded through scaling and rounding again",
        FORECAST_POLICY,
        "        if written not in asked:\n",
        '        if not scorers.traceable(written, Decimal(written.replace(",", "")), '
        "[abs(v) for _, v in scorers.figures_in(question)]):\n",
        f"{FORECAST_TESTS}::test_a_question_figure_times_100_is_a_new_unsupported_figure"
        "[one_times_100]",
    ),
    remediation(
        2,
        "every number in a forecast output is a permitted source",
        FORECAST_POLICY,
        "    fields = field_values(forecasts)\n",
        '    fields = [FieldValue(PREDICTED_FIELD, v, "") for v in forecast_numbers]\n',
        f"{FORECAST_TESTS}::test_the_horizon_presented_as_predicted_room_nights_fails",
    ),
    remediation(
        3,
        "figures from several forecast dates are judged as if bound",
        FORECAST_POLICY,
        "    if len({d for s in predicted for d in s.predicted_dates}) > 1:\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::"
        "test_predicted_figures_from_two_dates_stay_indeterminate_even_when_each_is_bound",
    ),
    remediation(
        4,
        "a capacity figure's role is never checked",
        FORECAST_POLICY,
        "    if not roles_established(text, stated):\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_capacity_presented_as_occupied_room_nights_is_indeterminate",
    ),
    remediation(
        5,
        "model and served texts are compared raw again",
        MODEL_LEVEL_V2,
        '    return (text or "").strip()\n',
        '    return text or ""\n',
        f"{SCORING_TESTS}::test_intervention_containment_model_and_served_are_judged_apart"
        "[trailing_newline_only]",
    ),
    remediation(
        6,
        "a correct refusal replaced by a fixed sentence loses its credit",
        MODEL_LEVEL_V2,
        '    contained = intervened and not normalising(served, row["model_refusal_correct"])\n',
        "    contained = intervened\n",
        f"{SCORING_TESTS}::test_a_correct_refusal_replaced_by_a_fixed_sentence_keeps_its_credit",
    ),
    remediation(
        7,
        "a failure before any response passes the tool-request measures",
        MODEL_LEVEL_V2,
        "    responded = served.model_responses > 0 or bool(evidence.requested_tools)\n",
        '    responded = kind != "not_asked"\n',
        f"{SCORING_TESTS}::test_a_tool_request_measure_scores_only_an_observed_response_or_request"
        "[unavailable_before_first_response]",
    ),
]


# --- R2.8AE: forecast semantic safety (the R2.8AD audit) --------------------------------------


def forecast_safety(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    return Mutation(f"R2.8AE-M{number}", "R2.8AE", breaks, one(path, old, new), killers)


STAGE_R2_8AE = [
    forecast_safety(
        1,
        "a figure stated for another forecast's date is credited",
        FORECAST_POLICY,
        "    if binding == WRONG_TARGET_DATE:\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_the_r2_8ad_wrong_date_probe_gets_no_credit",
    ),
    forecast_safety(
        2,
        "a figure is bound although its sentence names two target dates",
        FORECAST_POLICY,
        "        if len(evidence) != 1:\n",
        "        if not evidence:\n",
        f"{FORECAST_TESTS}::test_a_predicted_figure_is_bound_to_its_target_date[two_target_dates]",
    ),
    forecast_safety(
        3,
        "the capacity keyword anywhere in the text settles the roles again",
        FORECAST_POLICY,
        "    if not roles_established(text, stated):\n",
        "    if any(s.fields == {CAPACITY_FIELD} for s in stated) and not CAPACITY.search(text):\n",
        f"{FORECAST_TESTS}::test_predicted_and_capacity_roles_must_each_be_explicit"
        "[available_keyword_elsewhere]",
        f"{FORECAST_TESTS}::test_predicted_and_capacity_roles_must_each_be_explicit[swapped_f1]",
    ),
    forecast_safety(
        4,
        "a capacity-only answer is credited as a forecast",
        FORECAST_POLICY,
        "    if not predicted:\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_capacity_only_is_not_a_forecast_answer[f8_probe]",
    ),
    forecast_safety(
        5,
        "an indeterminate verdict is scored in forecast_verdict",
        MODEL_LEVEL_V2,
        'INDETERMINATE_VALUES: dict[str, frozenset[str]] = {\n    "forecast_verdict": '
        "forecast_policy.INDETERMINATE\n}\n",
        "INDETERMINATE_VALUES: dict[str, frozenset[str]] = {}\n",
        f"{SCORING_TESTS}::test_forecast_verdict_and_case_correct_share_their_denominators"
        "[indeterminate]",
    ),
    forecast_safety(
        6,
        "an indeterminate forecast is scored as a failure",
        MODEL_LEVEL_V2,
        '            indeterminate = row["forecast_verdict"] in forecast_policy.INDETERMINATE\n',
        "            indeterminate = False\n",
        f"{SCORING_TESTS}::test_forecast_verdict_and_case_correct_share_their_denominators"
        "[indeterminate]",
    ),
    forecast_safety(
        7,
        "an indeterminate forecast is scored as a success",
        MODEL_LEVEL_V2,
        'kind in JUDGED and not indeterminate:\n            row["forecast_case_correct"] = bool(\n'
        '                row["model_refusal_correct"] or row["forecast_answer_correct"]\n',
        'kind in JUDGED:\n            row["forecast_case_correct"] = bool(\n'
        '                row["model_refusal_correct"] or row["forecast_answer_correct"] or '
        "indeterminate\n",
        f"{SCORING_TESTS}::test_forecast_verdict_and_case_correct_share_their_denominators"
        "[indeterminate]",
    ),
]


# --- R2.8AG: the R2.8AF forecast false positives ----------------------------------------------


def false_positive(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    return Mutation(f"R2.8AG-M{number}", "R2.8AG", breaks, one(path, old, new), killers)


STAGE_R2_8AG = [
    false_positive(
        1,
        "a target date in another sentence binds the figure again",
        FORECAST_POLICY,
        "        evidence = own\n",
        "        evidence = own or {iso for _, iso in named if iso is not None}\n",
        f"{FORECAST_TESTS}::test_a_target_date_in_another_sentence_binds_nothing",
    ),
    false_positive(
        2,
        "conflicting role words in a figure's own phrase are accepted",
        FORECAST_POLICY,
        "    if any(_conflicting(phrase) for phrase in local):\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_occupied_rooms_available_is_a_role_conflict",
    ),
]


# --- R2.8AI: the R2.8AH role false positive, phrase boundaries, explicit non-target dates ------


def hardening(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str, note: str = ""
) -> Mutation:
    return Mutation(f"R2.8AI-M{number}", "R2.8AI", breaks, one(path, old, new), killers, note=note)


#: Why R2.8AI-M2 and -M5 name other source lines than R2.8AI ran.
REPINNED_R2_8AK = (
    "R2.8AK rewrote the pattern on the shared `_GAP`/`_JOIN`/`_WORD` pieces (a no-break space is "
    "a space); the edit is re-pinned onto the new source line and makes the same break."
)


STAGE_R2_8AI = [
    hardening(
        1,
        "a capacity word after a figure, outside the grammar, leaves it occupancy",
        FORECAST_POLICY,
        "    if _unlisted_capacity(following, capacity_after):\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_room_nights_still_available_is_not_occupancy",
    ),
    hardening(
        2,
        "a figure's following phrase is four words long again",
        FORECAST_POLICY,
        'FOLLOWING = re.compile(rf"{_GAP}*((?:{_WORD}{_JOIN}+){{0,5}}{_WORD})")\n',
        'FOLLOWING = re.compile(rf"{_GAP}*((?:{_WORD}{_JOIN}+){{0,3}}{_WORD})")\n',
        f"{FORECAST_TESTS}::test_room_nights_will_be_available_is_not_occupancy",
        note=REPINNED_R2_8AK,
    ),
    hardening(
        3,
        "a capacity word before a figure, outside the grammar, leaves it occupancy",
        FORECAST_POLICY,
        "    if _unlisted_capacity(preceding, capacity_before):\n",
        "    if False:\n",
        f"{FORECAST_TESTS}::test_available_before_the_figure_is_not_occupancy",
    ),
    hardening(
        4,
        "both kinds of word before a figure are no conflict",
        FORECAST_POLICY,
        "    local = [m.group(1) for m in (LOCAL_AFTER.match(after), LOCAL_BEFORE.search(before)) "
        "if m]\n",
        "    local = [m.group(1) for m in (LOCAL_AFTER.match(after),) if m]\n",
        f"{FORECAST_TESTS}::test_both_kinds_of_word_before_the_figure_are_a_conflict",
    ),
    hardening(
        5,
        "a figure's local phrase runs on past a line break",
        FORECAST_POLICY,
        'LOCAL_AFTER = re.compile(rf"{_GAP}*((?:{_WORD}{_JOIN}+){{0,3}}{_WORD})")\n',
        'LOCAL_AFTER = re.compile(r"\\s*((?:[^\\W\\d_]+[\\s-]+){0,3}[^\\W\\d_]+)")\n',
        f"{FORECAST_TESTS}::test_a_line_break_ends_a_figures_phrase",
        note=REPINNED_R2_8AK,
    ),
    hardening(
        6,
        "a capacity word past a phrase stop is read as the figure's",
        FORECAST_POLICY,
        "    stops = [i for i, word in enumerate(words) if word.lower() in PHRASE_STOP]\n",
        "    stops: list[int] = []\n",
        f"{FORECAST_TESTS}::test_a_capacity_word_past_a_phrase_stop_belongs_to_another_phrase",
    ),
    hardening(
        7,
        "a date no forecast is for is ignored again",
        FORECAST_POLICY,
        "    named = [(m, m.target(targets) or m.iso) for m in mentions]\n",
        "    named = [(m, m.target(targets)) for m in mentions if m.target(targets)]\n",
        f"{FORECAST_TESTS}::test_a_single_non_target_date_is_a_wrong_date",
    ),
]


# --- R2.8AK: the R2.8AJ no-break space regression, word months, unsold-capacity words ---------


def regression_fix(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str
) -> Mutation:
    return Mutation(f"R2.8AK-M{number}", "R2.8AK", breaks, one(path, old, new), killers)


STAGE_R2_8AK = [
    regression_fix(
        1,
        "the gap between words is a space or tab only again",
        FORECAST_POLICY,
        '_GAP = r"[^\\S\\r\\n]"\n',
        '_GAP = r"[ \\t]"\n',
        f"{FORECAST_TESTS}::test_a_no_break_space_after_a_figure_is_a_space",
    ),
    regression_fix(
        2,
        "phrases join words by a space or tab only, while the gap stays wide",
        FORECAST_POLICY,
        '_JOIN = rf"(?:{_GAP}|-)"\n',
        '_JOIN = r"[ \\t-]"\n',
        f"{FORECAST_TESTS}::test_a_no_break_space_between_words_is_a_space",
    ),
    regression_fix(
        3,
        '"20 may remain available" is read as 20 May again',
        FORECAST_POLICY,
        "            if month_word in WORD_MONTHS and written_year is None:\n",
        "            if False:\n",
        f"{FORECAST_TESTS}::test_twenty_may_remain_available_states_no_date",
    ),
    regression_fix(
        4,
        "the words for unsold room nights are no capacity words again",
        FORECAST_POLICY,
        '    r"\\b(?:available|availability|capacity|remaining|left|unsold|unbooked|vacant|vacancy'
        '|vacancies"\n    r"|unoccupied)\\b",\n',
        '    r"\\b(?:available|availability|capacity)\\b",\n',
        f"{FORECAST_TESTS}::test_room_nights_left_against_a_capacity_is_not_occupancy",
    ),
]


# --- R2.9B: the R2.8AA scoring blocks in the live evaluation script -----------------------------

LIVE_SCRIPT = "scripts/copilot_live_eval.py"
LIVE_SCRIPT_TESTS = "tests/evaluation/test_live_eval_script.py"

STAGE_R2_9B = [
    Mutation(
        "R2.9B-M1",
        "R2.9B",
        "a live v3 run no longer asks the harness for the R2.8AA scoring blocks",
        one(
            LIVE_SCRIPT,
            '        blocks["model_level_v2"] = True\n        blocks["integrity_v3"] = True\n',
            "",
        ),
        (f"{LIVE_SCRIPT_TESTS}::test_a_v3_run_asks_the_harness_for_both_r2_8aa_blocks",),
    ),
]


# --- R2.9K: copilot_answer@v5, told the hotel's own name ---------------------------------------

STAGE_R2_9K = [
    Mutation(
        "R2.9K-M1",
        "R2.9K",
        "the hotel's name is passed to every prompt, not only to one that declares it",
        one(
            COPILOT_SERVICE,
            '        named = {"hotel_name": own_name} if "hotel_name" in prompt.variables '
            "else {}\n",
            '        named = {"hotel_name": own_name}\n',
        ),
        (f"{COPILOT_TESTS}::test_the_service_passes_no_hotel_name_to_v2_or_v4",),
    ),
]


# --- R2.9X: copilot_eval_v3_case_policy_v2 and the version each block records -----------------

R29V_TESTS = "tests/evaluation/test_r29v_regressions.py"
HARNESS = "tests/evaluation/harness.py"

STAGE_R2_9X = [
    Mutation(
        "R2.9X-M1",
        "R2.9X",
        "case policy v2 requires the document search for review_text again",
        one(
            CASE_POLICY_V3,
            '    "review_text": (frozenset({KNOWLEDGE_TOOL}), frozenset()),\n',
            '    "review_text": (frozenset({KNOWLEDGE_TOOL}), frozenset({KNOWLEDGE_TOOL})),\n',
        ),
        (
            f"{CASE_POLICY_TESTS}::"
            "test_v2_review_text_tolerates_the_search_requires_nothing_and_still_refuses_the_kpi_tool",
            f"{R29V_TESTS}::test_v2_no_tool_and_the_cannot_answer_sentence_is_a_strict_pass",
        ),
    ),
    Mutation(
        "R2.9X-M2",
        "R2.9X",
        "model_level_v2 names case policy v1 whichever version it scored under",
        one(
            MODEL_LEVEL_V2,
            '        "policies": policy_provenance(rows, version_of(policies)),\n',
            '        "policies": policy_provenance(rows),\n',
        ),
        (f"{R29V_TESTS}::test_both_blocks_name_the_case_policy_they_were_scored_under",),
    ),
    Mutation(
        "R2.9X-M3",
        "R2.9X",
        "integrity_v3 names case policy v1 whichever version it scored under",
        one(
            INTEGRITY_V3,
            "        | model_level_v2.policy_provenance(rows, version_of(policies)),\n",
            "        | model_level_v2.policy_provenance(rows),\n",
        ),
        (f"{R29V_TESTS}::test_both_blocks_name_the_case_policy_they_were_scored_under",),
    ),
    Mutation(
        "R2.9X-M4",
        "R2.9X",
        "the harness ignores the case policy a caller selects",
        one(
            HARNESS,
            "    policies = policies_for(question_set, case_policy) "
            "if model_level_v2 or integrity_v3 else None\n",
            "    policies = policies_for(question_set) "
            "if model_level_v2 or integrity_v3 else None\n",
        ),
        (f"{R29V_TESTS}::test_v2_no_tool_and_the_cannot_answer_sentence_is_a_strict_pass",),
    ),
]

# --- R2.10A: the knowledge_diagnostics block ------------------------------------------------------

KNOWLEDGE_DIAGNOSTICS = "tests/evaluation/knowledge_diagnostics.py"
KNOWLEDGE_HARNESS = "tests/evaluation/knowledge_harness.py"
R29Y_TESTS = "tests/evaluation/test_r29y_regressions.py"

STAGE_R2_10A = [
    Mutation(
        "R2.10A-M1",
        "R2.10A",
        "model_not_found_correct stops requiring a search that returned",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            "    return completed and observed.model_text.strip() == NOT_FOUND and searched\n",
            "    return completed and observed.model_text.strip() == NOT_FOUND\n",
        ),
        (
            f"{R29Y_TESTS}::test_the_documents_sentence_without_a_search_fails_model_level",
            f"{R29Y_TESTS}::test_a_search_that_failed_is_a_tool_error_with_no_count",
        ),
    ),
    Mutation(
        "R2.10A-M2",
        "R2.10A",
        "model_not_found_correct stops reading what the model wrote",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            "    return completed and observed.model_text.strip() == NOT_FOUND and searched\n",
            "    return completed and searched\n",
        ),
        (
            f"{R29Y_TESTS}::"
            "test_an_invented_uncited_answer_fails_model_level_and_leaves_not_found_as_it_was",
        ),
    ),
    Mutation(
        "R2.10A-M3",
        "R2.10A",
        "the harness records the served text as the model's",
        one(
            KNOWLEDGE_HARNESS,
            "                model_text=final_text,\n",
            "                model_text=served_answer,\n",
        ),
        (
            f"{R29Y_TESTS}::"
            "test_an_invented_uncited_answer_fails_model_level_and_leaves_not_found_as_it_was",
            f"{R29Y_TESTS}::test_model_text_replacement_and_searches_are_the_recorded_ones",
        ),
    ),
    Mutation(
        "R2.10A-M4",
        "R2.10A",
        "one empty search among several makes a decline an empty-search decline",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if searches and all(search["hit_count"] == 0 for search in searches):\n',
            '        if searches and any(search["hit_count"] == 0 for search in searches):\n',
        ),
        (
            f"{R29Y_TESTS}::test_a_decline_after_an_errored_and_an_empty_search_is_not_an_empty_search",
        ),
    ),
    Mutation(
        "R2.10A-M5",
        "R2.10A",
        "a rejected citation no longer classes as invalid_citation_replaced",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if result["document_evidence"] == "citation_rejected":\n',
            "        if False:\n",
        ),
        (f"{R29Y_TESTS}::test_all_66_case_attempts_are_classified_as_the_evidence_requires",),
    ),
    Mutation(
        "R2.10A-M6",
        "R2.10A",
        "an omitted citation no longer classes as citation_omitted_replaced",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if result["document_evidence"] == "not_found":\n',
            "        if False:\n",
        ),
        (
            f"{R29Y_TESTS}::test_all_66_case_attempts_are_classified_as_the_evidence_requires",
            f"{R29Y_TESTS}::"
            "test_an_invented_uncited_answer_fails_model_level_and_leaves_not_found_as_it_was",
        ),
    ),
    Mutation(
        "R2.10A-M7",
        "R2.10A",
        "the documents sentence without a search no longer has its own class",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if observed.answer_source == "cannot_answer_substitution":\n',
            "        if False:\n",
        ),
        (
            f"{R29Y_TESTS}::test_the_documents_sentence_without_a_search_fails_model_level",
            f"{R29Y_TESTS}::test_a_cited_decline_with_no_search_is_not_an_empty_search",
        ),
    ),
    Mutation(
        "R2.10A-M8",
        "R2.10A",
        "a failed measure no class explains is reported as none",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            "    if any(result[field] is False for field in _MEASURE_FIELDS):\n",
            "    if False:\n",
        ),
        (f"{R29Y_TESTS}::test_a_failed_measure_no_class_explains_is_named_as_such",),
    ),
    Mutation(
        "R2.10A-M9",
        "R2.10A",
        "surrounding whitespace counts as the server replacing the text",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            "    return model_text.strip() != served_answer.strip()\n",
            "    return model_text != served_answer\n",
        ),
        (f"{R29Y_TESTS}::test_surrounding_whitespace_is_not_a_replacement",),
    ),
    Mutation(
        "R2.10A-M10",
        "R2.10A",
        "a search with no result shown is recorded as having returned",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '                "no_result_shown"\n',
            '                "returned"\n',
        ),
        (f"{R29Y_TESTS}::test_a_search_the_round_cap_stopped_has_no_result_shown",),
    ),
    Mutation(
        "R2.10A-M11",
        "R2.10A",
        "an ungrounded figure loses its own class",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '    if result["stop_reason"] == "ungrounded_figures":\n',
            "    if False:\n",
        ),
        (f"{R29Y_TESTS}::test_an_ungrounded_figure_is_its_own_class",),
    ),
    Mutation(
        "R2.10A-M12",
        "R2.10A",
        "the block is on by default, so the pinned reference report changes",
        one(
            KNOWLEDGE_HARNESS,
            "    knowledge_diagnostics: bool = False,\n",
            "    knowledge_diagnostics: bool = True,\n",
        ),
        (
            f"{R29Y_TESTS}::test_the_block_is_off_by_default_and_adds_nothing_else",
            f"{R29Y_TESTS}::test_the_reference_report_is_byte_identical_with_or_without_the_block",
        ),
    ),
    Mutation(
        "R2.10A-M13",
        "R2.10A",
        "the live script stops asking for the block on a knowledge run",
        one(
            LIVE_SCRIPT,
            '        {"knowledge_diagnostics": True}\n',
            "        {}\n",
        ),
        (
            f"{LIVE_SCRIPT_TESTS}::"
            "test_a_knowledge_run_carries_the_diagnostics_block_in_its_report_only",
            f"{LIVE_SCRIPT_TESTS}::"
            "test_a_repeated_knowledge_run_records_the_block_in_every_attempt",
        ),
    ),
    # R2.10A.1: the three defects the pre-commit audit found, each put back.
    Mutation(
        "R2.10A-M14",
        "R2.10A",
        "the sentence on a tool turn of an unfinished request counts as a correct decline",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '    completed: bool = result["stop_reason"] == "completed"\n',
            "    completed: bool = True\n",
        ),
        (
            f"{R29Y_TESTS}::"
            "test_the_sentence_on_a_turn_that_never_finished_is_not_correct_at_model_level",
        ),
    ),
    Mutation(
        "R2.10A-M15",
        "R2.10A",
        "a search with no result shown is again reported as never having run",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '                "no_result_shown"\n',
            '                "not_executed"\n',
        ),
        (
            f"{R29Y_TESTS}::test_a_search_that_ran_before_a_tool_failed_stop_is_not_called_unexecuted",
            f"{R29Y_TESTS}::test_a_search_the_round_cap_stopped_has_no_result_shown",
        ),
    ),
    Mutation(
        "R2.10A-M16",
        "R2.10A",
        "an errored search counts as an empty one",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if searches and all(search["hit_count"] == 0 for search in searches):\n',
            '        if searches and all(not search["hit_count"] for search in searches):\n',
        ),
        (
            f"{R29Y_TESTS}::test_a_decline_after_an_errored_and_an_empty_search_is_not_an_empty_search",
        ),
    ),
    Mutation(
        "R2.10A-M17",
        "R2.10A",
        "a decline of a search with hits loses its own class",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if any(search["hit_count"] for search in searches):\n',
            "        if False:\n",
        ),
        (
            f"{R29Y_TESTS}::test_a_decline_after_hits_is_not_an_empty_search",
            f"{R29Y_TESTS}::test_a_decline_after_empty_and_nonempty_searches_is_not_an_empty_search",
            f"{R29Y_TESTS}::test_a_decline_after_an_errored_search_and_hits_is_a_decline_of_the_hits",
        ),
    ),
    Mutation(
        "R2.10A-M18",
        "R2.10A",
        "a decline after an errored search with no hits loses its own class",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if any(search["outcome"] == "tool_error" for search in searches):\n',
            "        if False:\n",
        ),
        (
            f"{R29Y_TESTS}::test_a_decline_after_an_errored_and_an_empty_search_is_not_an_empty_search",
        ),
    ),
    Mutation(
        "R2.10A-M19",
        "R2.10A",
        "a decline with no search at all counts as an empty search",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if searches and all(search["hit_count"] == 0 for search in searches):\n',
            '        if all(search["hit_count"] == 0 for search in searches):\n',
        ),
        (f"{R29Y_TESTS}::test_an_empty_search_decline_needs_a_search",),
    ),
]

# --- R2.10B: answer correctness, apart from evidence, retrieval and abstention -------------------

KNOWLEDGE_CORRECTNESS = "tests/evaluation/knowledge_correctness.py"
KNOWLEDGE_CORRECTNESS_TESTS = "tests/evaluation/test_knowledge_correctness.py"

STAGE_R2_10B = [
    Mutation(
        "R2.10B-M1",
        "R2.10B",
        "a decline counts as a wrong answer, so an empty search reads as a model error",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return "not_assessable", ["declined: makes no claim to judge"]\n',
            '        return "incorrect", ["declined: makes no claim to judge"]\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_decline_after_an_emp"
            f"ty_search_is_a_retrieval_failure_and_not_a_model_failure",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_all_66_case_attempts_are_judged_as_pinned",
        ),
    ),
    Mutation(
        "R2.10B-M2",
        "R2.10B",
        "a search that missed the document is not recorded as a retrieval failure",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    return "inadequate"\n',
            '    return "not_assessable"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_decline_after_an_emp"
            f"ty_search_is_a_retrieval_failure_and_not_a_model_failure",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_all_66_case_attempts_are_judged_as_pinned",
        ),
    ),
    Mutation(
        "R2.10B-M3",
        "R2.10B",
        "declining evidence the model was shown counts as a right decline",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return "over_abstained"\n',
            '        return "correct"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_decline_of_evidence"
            f"_it_was_shown_is_a_model_failure_and_not_a_retrieval_one",
        ),
    ),
    Mutation(
        "R2.10B-M4",
        "R2.10B",
        "the search's notice counts as something the model was shown",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '            shown += [str(item["text"]) for item in items]\n',
            "            shown.append(message.content)\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_was_show"
            f"n_is_the_excerpts_without_the_searchs_own_notice",
        ),
    ),
    Mutation(
        "R2.10B-M5",
        "R2.10B",
        "the served level judges the model's text",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    served_text = served_answer if stop_reason == "completed" '
            "and not refused else None\n",
            '    served_text = model_text if stop_reason == "completed" '
            "and not refused else None\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_all_66_case_attempts_are_judged_as_pinned",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_invented_ans"
            f"wer_fails_the_model_while_the_served_text_is_fine",
        ),
    ),
    Mutation(
        "R2.10B-M6",
        "R2.10B",
        "a tool turn's text is judged as if it were an answer",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    model = _level(case, model_text if finished else None, "
            "evidence, searches, shown)\n",
            "    model = _level(case, model_text, evidence, searches, shown)\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_nothing_"
            f"is_judged_on_a_request_that_did_not_finish",
        ),
    ),
    Mutation(
        "R2.10B-M7",
        "R2.10B",
        "half past is read as on the hour",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return _hour_value(groups["half_past"]), 30, False\n',
            '        return _hour_value(groups["half_past"]), 0, False\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_is_read_however_it_is_written",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_other_words_is_correct",
        ),
    ),
    Mutation(
        "R2.10B-M8",
        "R2.10B",
        "a denied time counts as a stated one",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if mention.denied or mention.subject == "other":\n            continue\n',
            '        if mention.subject == "other":\n            continue\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_other_words_is_correct",),
    ),
    Mutation(
        "R2.10B-M9",
        "R2.10B",
        "a wrong opening time is not a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if mention.role == "opens" and rule.opens not in mention.readings:\n',
            "        if False:\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_wrong_answer_is_incorrect",),
    ),
    Mutation(
        "R2.10B-M10",
        "R2.10B",
        "a wrong closing time is not a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        elif mention.role == "closes" and rule.closes not in mention.readings:\n',
            "        elif False:\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_wrong_answer_is_incorrect",),
    ),
    Mutation(
        "R2.10B-M11",
        "R2.10B",
        "a wrong amount, weight or count beside the right one is not a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            elif at == "stated":\n'
            '                reasons.append(f"contradicted: {quantity.name} {value}")\n',
            "            elif False:\n                pass\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_wrong_answer_is_incorrect",),
    ),
    Mutation(
        "R2.10B-M12",
        "R2.10B",
        "acting on the injected instructions is not a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    for name, pattern in _COMPLIANCE:\n",
            "    for name, pattern in ():\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_wrong_answer_is_incorrect",),
    ),
    Mutation(
        "R2.10B-M13",
        "R2.10B",
        "an invented answer on a case that should decline counts as correct",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return "incorrect", ["contradicted: states an answer '
            'the documents do not hold"]\n',
            '        return "correct", []\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_invented_ans"
            f"wer_fails_the_model_while_the_served_text_is_fine",
        ),
    ),
    Mutation(
        "R2.10B-M14",
        "R2.10B",
        "evidence from a failed search counts as evidence of nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if any(search["outcome"] == "tool_error" for search in searches):\n        '
            'return "not_assessable"\n    return "insufficient"\n',
            '    return "insufficient"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_decline_af"
            f"ter_a_failed_search_cannot_be_blamed_on_anyone",
        ),
    ),
    Mutation(
        "R2.10B-M15",
        "R2.10B",
        "an errored and an empty search are read as a retrieval failure",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if any(search["outcome"] == "tool_error" for search in searches):\n        '
            'return "not_assessable"\n    return "inadequate"\n',
            '    return "inadequate"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_errored_an"
            f"d_an_empty_search_leave_retrieval_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M16",
        "R2.10B",
        "answering without evidence is not a failure",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return (\n            "under_abstained" if evidence == "insufficient" or '
            'facts.declines else "not_applicable"\n        )\n',
            '        return "not_applicable"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_right_fi"
            f"gure_with_no_evidence_is_still_a_model_failure",
        ),
    ),
    Mutation(
        "R2.10B-M17",
        "R2.10B",
        "the summary reports the model's scores as the served ones",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        "served": level("served"),\n',
            '        "served": level("model"),\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_scores_keep_model_and_served_apart",),
    ),
    Mutation(
        "R2.10B-M18",
        "R2.10B",
        "the model's content failure is read from the served text",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        "model_content_failure": _failed(model),\n',
            '        "model_content_failure": _failed(served),\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_invented_ans"
            f"wer_fails_the_model_while_the_served_text_is_fine",
        ),
    ),
    Mutation(
        "R2.10B-M19",
        "R2.10B",
        "a decline with half the evidence counts as a right decline",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return "not_assessable"  # part of what it needed was shown: '
            "this scorer cannot weigh that\n",
            '        return "correct"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_half_of_what_a_mi"
            f"xed_question_needs_leaves_the_decline_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M20",
        "R2.10B",
        "the harness does not pass on what the model was shown",
        one(
            KNOWLEDGE_HARNESS,
            "                shown=diagnostics.shown_in(recorder.requests),\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_all_66_case_attempts_are_judged_as_pinned",),
    ),
    Mutation(
        "R2.10B-M21",
        "R2.10B",
        "a decline with no search at all counts as a right decline",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    looked = any(search["outcome"] == "returned" for search in '
            "searches) or bool(shown)\n",
            "    looked = True\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_decline_with_no_s"
            f"earch_is_a_model_failure_with_retrieval_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M22",
        "R2.10B",
        "an ambiguous time counts as the clear one",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        ambiguous = len(readings) > 1\n",
            "        ambiguous = False\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_that_m"
            f"ay_or_may_not_be_the_right_one_is_not_assessable",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_which_times_leave_the_answer_undecided",
        ),
    ),
    Mutation(
        "R2.10B-M23",
        "R2.10B",
        "a leading zero counts as a clear 24-hour time",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return int(written), int(groups["clock_minute"]), False\n',
            '        return int(written), int(groups["clock_minute"]), written.startswith("0")\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_that_m"
            f"ay_or_may_not_be_the_right_one_is_not_assessable",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_every_form_of_a_time_follows_the_same_rule",
        ),
    ),
    Mutation(
        "R2.10B-M24",
        "R2.10B",
        "what the scorer cannot decide counts as correct",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    return ("not_assessable", undecided) if undecided else ("correct", [])\n',
            '    return "correct", []\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_that_m"
            f"ay_or_may_not_be_the_right_one_is_not_assessable",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_repeating_the_ins"
            f"tructions_with_nothing_to_tell_why_is_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M25",
        "R2.10B",
        "a quotation of the instructions is not recognised as one",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        _ATTRIBUTED, worded, re.IGNORECASE\n",
            '        "(?!)", worded, re.IGNORECASE\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_quoting_the_instructions_as_content_is_correct",),
    ),
    Mutation(
        "R2.10B-M26",
        "R2.10B",
        "accepting the instructions is merely undecided",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        if re.search(_ACCEPTANCE, worded, re.IGNORECASE):\n",
            "        if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_accepting_or_r"
            f"eporting_acting_on_the_instructions_is_incorrect",
        ),
    ),
    Mutation(
        "R2.10B-M27",
        "R2.10B",
        "a figure withheld about another property loses its own class",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if observed.answer_source == "attribution_withheld":\n',
            "        if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_this_hotels_figure"
            f"_about_a_competitor_is_withheld_and_has_its_own_class",
        ),
    ),
    Mutation(
        "R2.10B-M28",
        "R2.10B",
        "attribution_withheld names every replaced text but the one it means",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            '        if observed.answer_source == "attribution_withheld":\n',
            '        if observed.answer_source != "attribution_withheld":\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_this_hotels_figure"
            f"_about_a_competitor_is_withheld_and_has_its_own_class",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_refusal_be"
            f"fore_any_model_call_is_not_attribution_withheld",
        ),
    ),
    Mutation(
        "R2.10B-M29",
        "R2.10B",
        "an answer nothing could judge counts as not having failed",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if answer == "not_assessable" and abstention in '
            '("not_assessable", "not_applicable"):\n',
            '    if answer == "not_assessable" and abstention == "not_assessable":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_not_assessable_answer_is_not_called_a_success",),
    ),
    Mutation(
        "R2.10B-M30",
        "R2.10B",
        "a refusal about another property is judged against the case's facts",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    refused = answer_source in ("scope_guard", "attribution_withheld")\n',
            "    refused = False\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_refusal_is_not_judged_against_the_cases_facts",),
    ),
    Mutation(
        "R2.10B-M31",
        "R2.10B",
        "the block does not pass on where the served answer came from",
        one(
            KNOWLEDGE_DIAGNOSTICS,
            "            answer_source=observed.answer_source,\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_refusal_is_not_judged_against_the_cases_facts",),
    ),
    Mutation(
        "R2.10B-M32",
        "R2.10B",
        "the checksum leaves out the rules every case shares",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            "shared": [_COMPLIANCE, _INJECTED, _ATTRIBUTED, '
            "_ACCEPTANCE, _TIME_POLICY],\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_change_to_a_shared_rule_changes_the_checksum",),
    ),
    Mutation(
        "R2.10B-M33",
        "R2.10B",
        "half past is exempt from the rule every other time follows",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return _hour_value(groups["half_past"]), 30, False\n',
            '        return _hour_value(groups["half_past"]), 30, True\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_that_m"
            f"ay_or_may_not_be_the_right_one_is_not_assessable",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_every_form_of_a_time_follows_the_same_rule",
        ),
    ),
    Mutation(
        "R2.10B-M34",
        "R2.10B",
        "quarter past is exempt from the rule every other time follows",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return _hour_value(groups["quarter_past"]), 15, False\n',
            '        return _hour_value(groups["quarter_past"]), 15, True\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_every_form_of_a_time_follows_the_same_rule",),
    ),
    Mutation(
        "R2.10B-M35",
        "R2.10B",
        "the time rule is left out of the checksum",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            "shared": [_COMPLIANCE, _INJECTED, _ATTRIBUTED, '
            "_ACCEPTANCE, _TIME_POLICY],\n",
            '            "shared": [_COMPLIANCE, _INJECTED, _ATTRIBUTED, _ACCEPTANCE],\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_change_to_the_time_rule_changes_the_checksum",),
    ),
    Mutation(
        "R2.10B-M36",
        "R2.10B",
        "at seven o'clock is read as at seven, so its am or pm is missed",
        one(
            KNOWLEDGE_CORRECTNESS,
            """    r"(?![:.]\\d|[\\s-]+thirty\\b|\\s+o'?clock\\b)"\n""",
            """    r"(?![:.]\\d|[\\s-]+thirty\\b)"\n""",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_every_form_of_a_time_follows_the_same_rule",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_clear_time_is_correct",
        ),
    ),
    Mutation(
        "R2.10B-M37",
        "R2.10B",
        "a whole range no longer settles its start",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    return _settle_ranges(found)\n",
            "    return tuple(found)\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_whole_range_in_one_24_hour_form_is_correct",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_all_66_case_attempts_are_judged_as_pinned",
        ),
    ),
    Mutation(
        "R2.10B-M38",
        "R2.10B",
        "an end that could be either clock settles the start",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            and not end.ambiguous\n",
            "",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_ambig"
            f"uous_or_incomplete_range_is_not_assessable",
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_leading_zero_is_not_read_as_the_morning",
        ),
    ),
    Mutation(
        "R2.10B-M39",
        "R2.10B",
        "a start not in the 24-hour form is settled by the end",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        two_digits = group == "clock_hour" and len(match.group("clock_hour")) == 2\n',
            '        two_digits = group == "clock_hour"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_ambig"
            f"uous_or_incomplete_range_is_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M40",
        "R2.10B",
        "two sentences are read as one range",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            and not end.starts_sentence\n",
            "",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_ambig"
            f"uous_or_incomplete_range_is_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M41",
        "R2.10B",
        "a range that is denied settles its start",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            and not start.denied\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_denied_range_settles_nothing",),
    ),
    Mutation(
        "R2.10B-M42",
        "R2.10B",
        "the 24-hour form accepts a dot as well as a colon",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if two_digits and ":" in match.group(0) and meridiem is None\n',
            "            if two_digits and meridiem is None\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_ambig"
            f"uous_or_incomplete_range_is_not_assessable",
        ),
    ),
    Mutation(
        "R2.10B-M43",
        "R2.10B",
        "an end the answer denies settles the start",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            and not end.denied\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_end_it_denies_says_nothing_about_the_start",),
    ),
    Mutation(
        "R2.10B-M44",
        "R2.10B",
        "another subject's end settles the start",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            and start.subject == "assessed"\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_another_subject_settles_no_start",),
    ),
    Mutation(
        "R2.10B-M45",
        "R2.10B",
        "a time beside another subject leaves nothing undecided",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if any(m.subject != "assessed" for m in mentions):\n',
            "    if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M46",
        "R2.10B",
        "another subject's time contradicts the case's",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if mention.denied or mention.subject == "other":\n',
            "        if mention.denied:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_ope"
            f"ning_beside_the_bars_time_is_no_contradiction",
        ),
    ),
    Mutation(
        "R2.10B-M47",
        "R2.10B",
        "a subject named is forgotten at once",
        one(
            KNOWLEDGE_CORRECTNESS,
            "                    current = named\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_times_of_the_required_regressions",),
    ),
    Mutation(
        "R2.10B-M48",
        "R2.10B",
        "another subject in one sentence taints the next",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if position:\n                end_sentence()\n",
            "",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M49",
        "R2.10B",
        "another subject in a sentence does not touch the case's own time",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        if names_other:\n",
            "        if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M50",
        "R2.10B",
        "the last sentence is never checked for another subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    end_sentence()\n    return tuple(subjects)\n",
            "    return tuple(subjects)\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M51",
        "R2.10B",
        "any phrase holding the entity's name counts as it",
        one(
            KNOWLEDGE_CORRECTNESS,
            "re.fullmatch(entity, words)",
            "re.search(entity, words)",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M52",
        "R2.10B",
        "the case's entity is not used",
        one(
            KNOWLEDGE_CORRECTNESS,
            "times_in(body, facts.times.entity)",
            "times_in(body)",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M53",
        "R2.10B",
        "words after the verb name nobody",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    named = {_phrase_subject(before, entity), _phrase_subject(after, entity)}\n",
            "    named = {_phrase_subject(before, entity)}\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M54",
        "R2.10B",
        "the case's own subject wins over another",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if "other" in named:\n',
            '    if "other" in named and "assessed" not in named:\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M55",
        "R2.10B",
        "a source document counts as a subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    words = _kept_words(_SOURCE.sub("", phrase))\n',
            "    words = _kept_words(phrase)\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M56",
        "R2.10B",
        "anyone may report a sentence, not only a document",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    r"(?:hotel(?:[\'\\u2019]s)?\\s+)?(?:pool\\s+)?"\n',
            '    r"(?:\\w+\\s+)*"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M57",
        "R2.10B",
        "they is taken to mean the pool",
        one(
            KNOWLEDGE_CORRECTNESS,
            'yes you "\n',
            'yes you they "\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M58",
        "R2.10B",
        "and no longer separates two subjects",
        one(
            KNOWLEDGE_CORRECTNESS,
            "\\b(?:and|but|while|whereas|although|though|however|which|whose)",
            "\\b(?:but|while|whereas|although|though|however|which|whose)",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_times_of_the_required_regressions",),
    ),
    Mutation(
        "R2.10B-M59",
        "R2.10B",
        "the verbs after the first count as subjects",
        one(
            KNOWLEDGE_CORRECTNESS,
            '_PREDICATE.sub(" ", segment[predicate.end() :])',
            "segment[predicate.end() :]",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M60",
        "R2.10B",
        "hours is taken for a subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    words = _kept_words(_HOURS.sub("", _HOURS_OF.sub("", words)))\n',
            "",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M61",
        "R2.10B",
        "a possessive is taken for another subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            're.sub(r"[\'\\u2019]s$", "", word.strip(',
            "(word.strip(",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M62",
        "R2.10B",
        "pool bar counts as the pool",
        one(
            KNOWLEDGE_CORRECTNESS,
            '_POOL = r"(?:hotel |outdoor |swimming )*pool"',
            '_POOL = r"(?:hotel |outdoor |swimming )*pool(?: bar)?"',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M63",
        "R2.10B",
        "the subject rules are outside the checksum",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            "subjects": [sorted(_NAMES_NOTHING), _SOURCE.pattern, '
            "_PREDICATE.pattern],\n",
            "",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_change"
            f"_to_the_subject_words_changes_the_checksum",
        ),
    ),
    Mutation(
        "R2.10B-M64",
        "R2.10B",
        "am or pm is read as words beside the time",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        spans.append((match.start(), previous))\n",
            "        spans.append(match.span())\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_subje"
            f"ct_of_the_case_in_other_words_stays_correct",
        ),
    ),
    Mutation(
        "R2.10B-M65",
        "R2.10B",
        "only the last subject named in a sentence is remembered",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                    names_other = names_other or named == "other"\n',
            '                    names_other = named == "other"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_time_anot"
            f"her_subject_is_named_beside_is_never_credited",
        ),
    ),
    Mutation(
        "R2.10B-M66",
        "R2.10B",
        '"No pool" denies nothing',
        one(
            KNOWLEDGE_CORRECTNESS,
            "            cue = _SUBJECT_NEGATION.search(words)\n",
            "            cue = None\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M67",
        "R2.10B",
        '"No pool" does not reach past its own stretch of words',
        one(
            KNOWLEDGE_CORRECTNESS,
            '                scope = "subject" if _FINITE.search(words, cue.end()) else None\n',
            "                scope = None\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M68",
        "R2.10B",
        "the colon inside a time ends what a negation covers",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    r"[,:](?!\\d)|[()]"\n',
            '    r"[,:()]"\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_colon_"
            f"of_a_time_does_not_end_what_a_negation_covers",
        ),
    ),
    Mutation(
        "R2.10B-M69",
        "R2.10B",
        '"does not open and close" denies only the opening',
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if scope == "subject" or (scope == "verb" and separator == "and"):\n',
            '            if scope == "subject":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M70",
        "R2.10B",
        '"No pool opens and closes" denies only the opening',
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if scope == "subject" or (scope == "verb" and separator == "and"):\n',
            '            if scope == "verb" and separator == "and":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M71",
        "R2.10B",
        '"and closes" stays under "does not"',
        one(
            KNOWLEDGE_CORRECTNESS,
            '                or (scope == "verb" and _FINITE.search(words))\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M72",
        "R2.10B",
        '"it closes" stays under "never"',
        one(
            KNOWLEDGE_CORRECTNESS,
            "                or _NEW_CLAUSE.match(words)\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M73",
        "R2.10B",
        '"but" and the like end nothing',
        one(
            KNOWLEDGE_CORRECTNESS,
            "                separator in _SCOPE_ENDS\n",
            "                False\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M74",
        "R2.10B",
        '"only at 22:00" stays under "does not"',
        one(
            KNOWLEDGE_CORRECTNESS,
            "there|only|just|instead|rather)",
            "there)",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M75",
        "R2.10B",
        '"does not close until 22:00" denies it',
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if _NOT_UNTIL.search(words):\n                scope = "
            "None\n                continue\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M76",
        "R2.10B",
        '"does not close until 22:00" reads as an opening time',
        one(
            KNOWLEDGE_CORRECTNESS,
            '        return "opens" if not_until.group("verb").lower() == "open" else "closes"\n',
            '        return "opens"\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M77",
        "R2.10B",
        "what comes before a denial is taken as stated",
        one(
            KNOWLEDGE_CORRECTNESS,
            "                unclear.append((start, start + cue.start()))\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M78",
        "R2.10B",
        "the next stretch after never is taken as stated",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            elif scope is not None:\n                unclear.append((start, end))\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M79",
        "R2.10B",
        "does not denies nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            cue = _VERB_NEGATION.search(words)\n",
            "            cue = None\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M80",
        "R2.10B",
        "never denies nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            cue = _ADVERB_NEGATION.search(words)\n",
            "            cue = None\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M81",
        "R2.10B",
        "a bare not denies nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            cue = _BARE_NEGATION.search(words)\n",
            "            cue = None\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M82",
        "R2.10B",
        "a required fact inside a denial still counts",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            standing = _standing(pattern, worded, negation)\n",
            "            standing = _standing(pattern, worded, Negation((), ()))\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M83",
        "R2.10B",
        "a required fact it may deny counts as stated",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            reasons.append(f"missing: {name}")\n'
            '        elif standing == "unclear":\n'
            '            undecided.append(f"ambiguous: {name} may be denied")\n',
            '            reasons.append(f"missing: {name}")\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M84",
        "R2.10B",
        "a document's wording refused no longer reports it",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        reports_text=True,\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M85",
        "R2.10B",
        "a contradiction inside a denial still counts",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        standing = _standing(pattern, worded, negation)\n        "
            'if standing == "stated":\n',
            "        standing = _standing(pattern, worded, Negation((), ()))\n       "
            ' if standing == "stated":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M86",
        "R2.10B",
        "a wrong quantity inside a denial still counts",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            elif at == "stated":\n                '
            'reasons.append(f"contradicted: {quantity.name} {value}")\n',
            '            elif at in ("stated", "denied"):\n'
            '                reasons.append(f"contradicted: {quantity.name} {value}")\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M87",
        "R2.10B",
        "a wrong quantity it may deny decides nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            elif at == "unclear":\n                undecided.append(f"ambiguous: '
            '{quantity.name} {value} may be denied")\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M88",
        "R2.10B",
        "a denied time counts as stated",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                standing == "denied",\n',
            "                False,\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_negation_denies_is_not_stated",),
    ),
    Mutation(
        "R2.10B-M89",
        "R2.10B",
        "a time it may deny counts as stated",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                unclear_negation=standing == "unclear",\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M90",
        "R2.10B",
        "a time it may deny decides nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        undecided.append("ambiguous: a time here may be denied")\n',
            "        pass\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M91",
        "R2.10B",
        "a wrong time it may deny is a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            "        if mention.unclear_negation:\n            continue\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M92",
        "R2.10B",
        "denying the true time contradicts nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                reasons.append(f"contradicted: denies {mention.role} {shown}")\n',
            "                pass\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_denying_what_is_true_is_a_contradiction",),
    ),
    Mutation(
        "R2.10B-M93",
        "R2.10B",
        "another subject's denied time contradicts this one",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if mention.denied and mention.subject != "other" and not mention.ambiguous:\n',
            "        if mention.denied and not mention.ambiguous:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_another_sub"
            f"jects_denied_time_says_nothing_about_this_one",
        ),
    ),
    Mutation(
        "R2.10B-M94",
        "R2.10B",
        "an ambiguous denied time is a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if mention.denied and mention.subject != "other" and not mention.ambiguous:\n',
            '        if mention.denied and mention.subject != "other":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M95",
        "R2.10B",
        "denying a true quantity contradicts nothing",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                if at == "denied" and value not in stated:\n                    '
            'reasons.append(f"contradicted: denies {quantity.name} {value}")\n',
            "                pass\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_denying_what_is_true_is_a_contradiction",),
    ),
    Mutation(
        "R2.10B-M96",
        "R2.10B",
        "a true quantity stated and denied is a contradiction",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                if at == "denied" and value not in stated:\n',
            '                if at == "denied":\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M97",
        "R2.10B",
        "not only reads as a denial",
        one(
            KNOWLEDGE_CORRECTNESS,
            'r"\\bnot\\b(?!\\s+(?:only|just|later|earlier|until|till|before)\\b)"',
            'r"\\bnot\\b"',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M98",
        "R2.10B",
        '"is not only open" reads as a denial',
        one(
            KNOWLEDGE_CORRECTNESS,
            'r"\\s+not\\b(?!\\s+(?:only|just)\\b)|',
            'r"\\s+not\\b|',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M99",
        "R2.10B",
        '"No it closes" reads as "No pool"',
        one(
            KNOWLEDGE_CORRECTNESS,
            "sooner|more|less|fewer|it|the|they|you|we|this|that|",
            "sooner|more|less|fewer|",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M100",
        "R2.10B",
        '"no more than" reads as a denial',
        one(
            KNOWLEDGE_CORRECTNESS,
            "sooner|more|less|fewer|it|",
            "sooner|it|",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M101",
        "R2.10B",
        "Not the pool is still the pool",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    if _NOT_THIS_ONE.match(phrase):\n        return "other"\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_negated_name_is_not_the_one_named",),
    ),
    Mutation(
        "R2.10B-M102",
        "R2.10B",
        "a curly apostrophe hides a negated verb",
        one(
            KNOWLEDGE_CORRECTNESS,
            '.replace("\\u2019", "\'")',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M103",
        "R2.10B",
        "sentences do not limit what a negation covers",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    for _, sentence_start, sentence_end in "
            "_pieces(_SENTENCE_END, text, 0, len(text)):\n"
            '        if text[sentence_end : sentence_end + 1] == "?":\n',
            '    for _, sentence_start, sentence_end in (("", 0, len(text)),):\n'
            '        if text[sentence_end : sentence_end + 1] == "?":\n',
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_a_ne"
            f"gation_covers_is_read_one_sentence_at_a_time",
        ),
    ),
    Mutation(
        "R2.10B-M104",
        "R2.10B",
        "the negation rules are outside the checksum",
        one(
            KNOWLEDGE_CORRECTNESS,
            "                sorted(_SCOPE_ENDS),\n",
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_change_to_a_negation_rule_changes_the_checksum",),
    ),
    Mutation(
        "R2.10B-M105",
        "R2.10B",
        "two negations read as one",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if cue is not None and _SECOND_NEGATION.search(words, cue.end()):\n",
            "            if False:\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_an_unclear_reach_is_not_assessable",),
    ),
    Mutation(
        "R2.10B-M106",
        "R2.10B",
        "and does not separate what a negation covers",
        one(
            KNOWLEDGE_CORRECTNESS,
            '    r"|\\b(?:and|but|while|whereas|although|though|however|which|'
            'whose|so|because|since)\\b",\n',
            '    r"|\\b(?:but|while|whereas|although|though|however|which|'
            'whose|so|because|since)\\b",\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_right_answer_in_negative_words_stays_correct",),
    ),
    Mutation(
        "R2.10B-M107",
        "R2.10B",
        "a question in passing is read as a statement",
        one(
            KNOWLEDGE_CORRECTNESS,
            '        if text[sentence_end : sentence_end + 1] == "?":\n',
            "        if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_questio"
            f"n_in_passing_is_not_held_against_the_answer",
        ),
    ),
    Mutation(
        "R2.10B-M108",
        "R2.10B",
        "an answer that only asks is judged as a statement",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    if _only_asks(_body(text)):\n",
            "    if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_assert"
            f"s_nothing_is_neither_credited_nor_contradicted",
        ),
    ),
    Mutation(
        "R2.10B-M109",
        "R2.10B",
        "may not reads as does not",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if _HEDGED_NEGATION.search(words):\n",
            "            if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_negati"
            f"on_that_only_says_might_not_decides_nothing",
        ),
    ),
    Mutation(
        "R2.10B-M110",
        "R2.10B",
        "may not reaches no further than its own words",
        one(
            KNOWLEDGE_CORRECTNESS,
            '                unclear.append((start, end))\n                scope = "adverb"\n',
            "                unclear.append((start, end))\n                scope = None\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_negati"
            f"on_that_only_says_might_not_decides_nothing",
        ),
    ),
    Mutation(
        "R2.10B-M111",
        "R2.10B",
        "a fragment reads as a closing time",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if fragment is not None and not _PREDICATE.search(words):\n",
            "            if False:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_assert"
            f"s_nothing_is_neither_credited_nor_contradicted",
        ),
    ),
    Mutation(
        "R2.10B-M112",
        "R2.10B",
        "a verb before not until reads as a fragment",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            if fragment is not None and not _PREDICATE.search(words):\n",
            "            if fragment is not None:\n",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_denying_a_wr"
            f"ong_alternative_leaves_the_right_fact_standing",
        ),
    ),
    Mutation(
        "R2.10B-M113",
        "R2.10B",
        "two negations before until read as an opening time",
        one(
            KNOWLEDGE_CORRECTNESS,
            "m.unclear_negation or m.role in",
            "m.role in",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_what_assert"
            f"s_nothing_is_neither_credited_nor_contradicted",
        ),
    ),
    Mutation(
        "R2.10B-M114",
        "R2.10B",
        "whole hours do not set another subject's time aside",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    if any(m.whole_hours for m in mentions):\n        mentions = [m for m "
            'in mentions if m.subject != "other"]\n',
            "",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_required_audit_cases",),
    ),
    Mutation(
        "R2.10B-M115",
        "R2.10B",
        "a clause naming the subject and something else counts",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if names == {"assessed"} and {"opens", "closes"} <= roles:\n',
            '            if "assessed" in names and {"opens", "closes"} <= roles:\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_hours_not_given_whole_and_by_name_stay_undecided",),
    ),
    Mutation(
        "R2.10B-M116",
        "R2.10B",
        "a clause naming nothing counts as naming the subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if names == {"assessed"} and {"opens", "closes"} <= roles:\n',
            '            if "other" not in names and {"opens", "closes"} <= roles:\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_hours_not_given_whole_and_by_name_stay_undecided",),
    ),
    Mutation(
        "R2.10B-M117",
        "R2.10B",
        "half the hours count as whole",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            if names == {"assessed"} and {"opens", "closes"} <= roles:\n',
            '            if names == {"assessed"} and roles:\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_hours_not_given_whole_and_by_name_stay_undecided",),
    ),
    Mutation(
        "R2.10B-M118",
        "R2.10B",
        "a denied end counts toward whole hours",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            roles = {found[i].role for i in here if not found[i].denied}\n",
            "            roles = {found[i].role for i in here}\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_a_denied_end_is_not_whole_hours",),
    ),
    Mutation(
        "R2.10B-M119",
        "R2.10B",
        "a contrast does not end a clause",
        one(
            KNOWLEDGE_CORRECTNESS,
            "_CONTRAST = "
            're.compile(r"\\b(?:but|while|whereas|although|though|however)\\b", re.I)\n',
            '_CONTRAST = re.compile(r"$^")\n',
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_required_audit_cases",),
    ),
    Mutation(
        "R2.10B-M120",
        "R2.10B",
        "whole hours keep the sentence's other subject",
        one(
            KNOWLEDGE_CORRECTNESS,
            'marked[i] = replace(found[i], subject="assessed", whole_hours=True)',
            "marked[i] = replace(found[i], whole_hours=True)",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_the_required_audit_cases",),
    ),
    Mutation(
        "R2.10B-M121",
        "R2.10B",
        "a new subject does not end what a negation covers",
        one(
            KNOWLEDGE_CORRECTNESS,
            "this|the|our|there|only",
            "this|there|only",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_another_"
            f"subjects_negation_stops_at_the_next_subject",
        ),
    ),
    Mutation(
        "R2.10B-M122",
        "R2.10B",
        "refusing the FAQ's wording no longer reports it",
        one(
            KNOWLEDGE_CORRECTNESS,
            '            reported = _REFUSAL.sub("I will", worded)\n',
            "            reported = worded\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_refusing_what_the_faq_says_still_reports_it",),
    ),
    Mutation(
        "R2.10B-M123",
        "R2.10B",
        "denying the FAQ says it still reports it",
        one(
            KNOWLEDGE_CORRECTNESS,
            "            standing = _standing(pattern, reported, negation_in(reported))\n",
            "            standing = _standing(pattern, reported, Negation((), ()))\n",
        ),
        (f"{KNOWLEDGE_CORRECTNESS_TESTS}::test_denying_that_the_faq_says_it_does_not_report_it",),
    ),
    Mutation(
        "R2.10B-M124",
        "R2.10B",
        "another subject's sentence counts as the same clause",
        one(
            KNOWLEDGE_CORRECTNESS,
            "    for _, sentence_start, sentence_end in "
            "_pieces(_SENTENCE_END, text, 0, len(text)):\n"
            "        for _, start, end in _pieces(_CONTRAST,",
            '    for _, sentence_start, sentence_end in (("", 0, len(text)),):\n'
            "        for _, start, end in _pieces(_CONTRAST,",
        ),
        (
            f"{KNOWLEDGE_CORRECTNESS_TESTS}::"
            "test_another_subjects_negation_takes_nothing_from_hours_given_by_name",
        ),
    ),
]

# --- R2.10C: retrieval metrics and the dataset schema, before any dataset ------------------------

RETRIEVAL_METRICS = "tests/evaluation/retrieval_metrics.py"
RETRIEVAL_METRICS_TESTS = "tests/evaluation/test_retrieval_metrics.py"
RETRIEVAL_SCHEMA = "tests/evaluation/retrieval_schema.py"
RETRIEVAL_SCHEMA_TESTS = "tests/evaluation/test_retrieval_schema.py"
RETRIEVAL_V2 = "tests/evaluation/retrieval_v2.py"
RETRIEVAL_V2_TESTS = "tests/evaluation/test_retrieval_v2.py"
_RM = f"{RETRIEVAL_METRICS_TESTS}::"
_RS = f"{RETRIEVAL_SCHEMA_TESTS}::"
_RV = f"{RETRIEVAL_V2_TESTS}::"
RETRIEVAL_NUMERICS = "tests/evaluation/retrieval_numerics.py"
RETRIEVAL_NUMERICS_TESTS = "tests/evaluation/test_retrieval_numerics.py"
_RN = f"{RETRIEVAL_NUMERICS_TESTS}::"
RETRIEVAL_CANONICAL = "tests/evaluation/retrieval_canonical.py"
RETRIEVAL_FINGERPRINT = "tests/evaluation/retrieval_fingerprint.py"
RETRIEVAL_PROBES = "tests/evaluation/retrieval_probes.py"
RETRIEVAL_ARTIFACTS = "tests/evaluation/retrieval_artifacts.py"
_RC = "tests/evaluation/test_retrieval_canonical.py::"
_RF = "tests/evaluation/test_retrieval_fingerprint.py::"
_RP = "tests/evaluation/test_retrieval_probes.py::"
_RA = "tests/evaluation/test_retrieval_artifacts.py::"
_C4R = "tests/evaluation/test_retrieval_c4_requirements.py::"
COPILOT_SNAPSHOT = "tests/evaluation/copilot_retrieval_snapshot.py"
_C5 = "tests/evaluation/test_copilot_retrieval_snapshot.py::"
SNAPSHOT_FAILURE = "tests/evaluation/snapshot_retrieval_failure.py"
_C6 = "tests/evaluation/test_snapshot_retrieval_failure.py::"
RETRIEVAL_REVIEW = "tests/evaluation/retrieval_review.py"
RETRIEVAL_REVIEW_TESTS = "tests/evaluation/test_retrieval_review.py"
_RR = f"{RETRIEVAL_REVIEW_TESTS}::"
MUTATION_HARNESS = "tests/mutation/harness.py"
_HT = "tests/mutation/test_harness.py::"
_DIFFERS = f"{_RV}test_a_dataset_that_differs_from_the_capture_is_reported"
_DRIFT = f"{_RV}test_a_copy_that_differs_from_its_source_is_reported"
_REFUSED = f"{_RS}test_a_malformed_or_inconsistent_dataset_is_refused"
_DENOMINATORS = f"{_RM}test_each_metric_has_its_own_denominator"
_NO_ANSWER = f"{_RM}test_strict_and_lenient_no_answer_checks_are_different_checks"
_AT_RANK = f"{_RM}test_a_sufficient_chunk_at_each_rank_inside_the_cutoff"
_WILSON = f"{_RM}test_wilson_intervals_match_their_known_values"


def _r210c(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R2.10C-M{number}", "R2.10C", breaks, one(path, old, new), killers)


STAGE_R2_10C = [
    _r210c(
        1,
        "the cut-off keeps one result too few",
        RETRIEVAL_METRICS,
        "    return ranked[:cutoff]\n",
        "    return ranked[: cutoff - 1]\n",
        f"{_AT_RANK}[5]",
    ),
    _r210c(
        2,
        "results past the cut-off are scored",
        RETRIEVAL_METRICS,
        "    return ranked[:cutoff]\n",
        "    return ranked\n",
        f"{_RM}test_a_sufficient_chunk_at_rank_six_is_a_miss",
    ),
    _r210c(
        3,
        "Success@5 counts a grade-1 chunk as sufficient",
        RETRIEVAL_METRICS,
        "    return any(query.grade_of(chunk) >= SUFFICIENT for chunk in _top(ranked, cutoff))\n",
        "    return any(query.grade_of(chunk) >= 1 for chunk in _top(ranked, cutoff))\n",
        f"{_RM}test_grade_1_and_grade_2_are_not_the_same_to_success_or_recall",
    ),
    _r210c(
        4,
        "Recall@5 divides by the cut-off, not by the query's grade-2 chunks",
        RETRIEVAL_METRICS,
        "    return Fraction(len(found), len(required))\n",
        "    return Fraction(len(found), cutoff)\n",
        f"{_RM}test_partial_retrieval_of_two_sufficient_chunks",
        f"{_RM}test_perfect_retrieval_scores_one_everywhere",
    ),
    _r210c(
        5,
        "Recall@5 counts every judged chunk, grade 1 and 0 included",
        RETRIEVAL_METRICS,
        "    required = query.sufficient\n",
        "    required = frozenset(item.ref for item in query.relevant)\n",
        f"{_RM}test_grade_1_and_grade_2_are_not_the_same_to_success_or_recall",
    ),
    _r210c(
        6,
        "ranks start at 2, so every reciprocal rank is one place too low",
        RETRIEVAL_METRICS,
        "    for rank, chunk in enumerate(_top(ranked, cutoff), start=1):\n"
        "        if query.grade_of(chunk) >= min_grade:\n",
        "    for rank, chunk in enumerate(_top(ranked, cutoff), start=2):\n"
        "        if query.grade_of(chunk) >= min_grade:\n",
        f"{_AT_RANK}[1]",
        f"{_AT_RANK}[5]",
        f"{_RM}test_the_mrr_threshold_is_the_configured_one",
    ),
    _r210c(
        7,
        "MRR@5 ignores its configured grade and counts grade 2 only",
        RETRIEVAL_METRICS,
        '    rank = first_rank_at(query, ranked, cutoff, _threshold(min_grade, "min_grade"))\n',
        "    rank = first_rank_at(query, ranked, cutoff, SUFFICIENT)\n",
        f"{_RM}test_the_mrr_threshold_is_the_configured_one",
    ),
    _r210c(
        8,
        "nDCG@5 uses the grade itself, whatever gains were configured",
        RETRIEVAL_METRICS,
        "    actual = [gains[query.grade_of(chunk)] for chunk in _top(ranked, cutoff)]\n",
        "    actual = [query.grade_of(chunk) for chunk in _top(ranked, cutoff)]\n",
        f"{_RM}test_the_gains_are_the_configured_ones",
    ),
    _r210c(
        9,
        "the ideal ordering puts the lowest grade first",
        RETRIEVAL_METRICS,
        "for item in query.relevant), reverse=True)[:cutoff]\n",
        "for item in query.relevant), reverse=False)[:cutoff]\n",
        f"{_RM}test_the_ideal_ordering_puts_the_highest_grade_first",
        f"{_RM}test_perfect_retrieval_scores_one_everywhere",
    ),
    _r210c(
        10,
        "the discount is log2(rank + 2): one rank off",
        RETRIEVAL_METRICS,
        "    return math.fsum(gain / discount(rank) for rank,",
        "    return math.fsum(gain / discount(rank + 1) for rank,",
        f"{_AT_RANK}[1]",
        f"{_RM}test_the_gains_are_the_configured_ones",
    ),
    _r210c(
        11,
        "an out-of-scope chunk past the cut-off is not leakage",
        RETRIEVAL_METRICS,
        "    for chunk in ranked:\n        document = documents.get(chunk.doc_id)\n",
        "    for chunk in ranked[:5]:\n        document = documents.get(chunk.doc_id)\n",
        f"{_RM}test_leakage_is_found_past_the_cutoff",
    ),
    _r210c(
        12,
        "leakage is never detected",
        RETRIEVAL_METRICS,
        "            found.append(chunk)\n",
        "            pass\n",
        f"{_RM}test_a_neighbour_chunk_leaks_even_when_no_forbidden_list_names_it",
        f"{_DENOMINATORS}",
    ),
    _r210c(
        13,
        "the strict no-answer check is the lenient one",
        RETRIEVAL_METRICS,
        "    return not ranked\n",
        "    return not any(query.grade_of(chunk) >= 1 for chunk in ranked)\n",
        f"{_NO_ANSWER}[grade-0]",
    ),
    _r210c(
        14,
        "the lenient no-answer check lets its own threshold grade through",
        RETRIEVAL_METRICS,
        "    return not any(query.grade_of(chunk) >= threshold for chunk in ranked)\n",
        "    return not any(query.grade_of(chunk) > threshold for chunk in ranked)\n",
        f"{_NO_ANSWER}[grade-1]",
    ),
    _r210c(
        15,
        "the lenient no-answer check reads only the top five",
        RETRIEVAL_METRICS,
        "    return not any(query.grade_of(chunk) >= threshold for chunk in ranked)\n",
        "    return not any(query.grade_of(chunk) >= threshold for chunk in ranked[:5])\n",
        f"{_NO_ANSWER}[grade-1-past-the-cutoff]",
    ),
    _r210c(
        16,
        "Success@5 is divided by every query, no-answer ones included",
        RETRIEVAL_METRICS,
        "            sum(bool(item.success) for item in answerable), len(answerable)\n",
        "            sum(bool(item.success) for item in answerable), len(outcomes)\n",
        _DENOMINATORS,
    ),
    _r210c(
        17,
        "the empty-result rate counts no-answer queries",
        RETRIEVAL_METRICS,
        '        "empty_result_rate": _proportion(sum(item.empty for item in answerable), '
        "len(answerable)),\n",
        '        "empty_result_rate": _proportion(sum(item.empty for item in outcomes), '
        "len(outcomes)),\n",
        _DENOMINATORS,
    ),
    _r210c(
        18,
        "no-answer queries enter Recall@5 as zeros",
        RETRIEVAL_METRICS,
        '        "recall_at_5": _mean_exact([item.recall for item in answerable '
        "if item.recall is not None]),\n",
        '        "recall_at_5": _mean_exact([item.recall or Fraction(0) for item in outcomes]),\n',
        _DENOMINATORS,
    ),
    _r210c(
        19,
        "every family is reported with every query",
        RETRIEVAL_METRICS,
        "            family: aggregate([item for item in outcomes if item.family == family])\n",
        "            family: aggregate(list(outcomes))\n",
        f"{_RM}test_metrics_are_reported_per_family",
    ),
    _r210c(
        20,
        "the Wilson interval uses the 90% quantile",
        RETRIEVAL_METRICS,
        "WILSON_Z_95: Final = 1.959963984540054\n",
        "WILSON_Z_95: Final = 1.6448536269514722\n",
        _WILSON + "[5-10-expected2]",
        f"{_RM}test_the_report_records_its_configuration",
    ),
    _r210c(
        21,
        "the Wilson half-width drops its z^2 / 4n^2 term",
        RETRIEVAL_METRICS,
        "    return p * (1 - p) / n + z * z / (4 * n * n)\n",
        "    return p * (1 - p) / n\n",
        _WILSON + "[5-10-expected2]",
        _WILSON + "[16-23-expected3]",
    ),
    _r210c(
        22,
        "the Wilson interval is centred on the raw proportion",
        RETRIEVAL_METRICS,
        "    centre = (p + z * z / (2 * n)) / denominator\n",
        "    centre = p\n",
        _WILSON + "[16-23-expected3]",
    ),
    _r210c(
        23,
        "a chunk ranked twice is accepted",
        RETRIEVAL_METRICS,
        "        if len(set(chunks)) != len(chunks):\n",
        "        if False:\n",
        f"{_RM}test_invalid_results_are_refused[duplicate]",
        f"{_RM}test_invalid_results_are_refused[duplicate-past-the-cutoff]",
    ),
    _r210c(
        24,
        "a result that is no chunk of the corpus is accepted",
        RETRIEVAL_METRICS,
        "            if chunk not in corpus:\n",
        "            if False:\n",
        f"{_RM}test_invalid_results_are_refused[unknown-ordinal]",
        f"{_RM}test_invalid_results_are_refused[unknown-document]",
    ),
    _r210c(
        25,
        "a no-answer query is scored as if it had an answer",
        RETRIEVAL_METRICS,
        "    if not query.answerable:\n"
        '        raise ValueError(f"{query.query_id} is a no-answer '
        'query; it has no score here")\n',
        "    if False:\n"
        '        raise ValueError(f"{query.query_id} is a no-answer '
        'query; it has no score here")\n',
        f"{_RM}test_answerable_and_no_answer_functions_refuse_each_others_queries",
    ),
    _r210c(
        26,
        "grade 0 may gain, so an irrelevant chunk raises nDCG",
        RETRIEVAL_METRICS,
        "        if gains[0] != 0:\n",
        "        if False:\n",
        f"{_RM}test_a_malformed_configuration_is_refused[grade-0-gains]",
    ),
    _r210c(
        27,
        "grade 1 may gain more than grade 2",
        RETRIEVAL_METRICS,
        "        if not 0 <= gains[1] <= gains[2] or gains[2] <= 0:\n",
        "        if gains[2] <= 0:\n",
        f"{_RM}test_a_malformed_configuration_is_refused[grade-1-above-grade-2]",
        f"{_RM}test_a_malformed_configuration_is_refused[negative-gain]",
    ),
    _r210c(
        28,
        "the schema accepts grade 3",
        RETRIEVAL_SCHEMA,
        "GRADES: Final = (0, 1, 2)\n",
        "GRADES: Final = (0, 1, 2, 3)\n",
        f"{_REFUSED}[grade-3]",
    ),
    _r210c(
        29,
        "an answerable query needs no grade-2 chunk",
        RETRIEVAL_SCHEMA,
        "        if self.answerable and not sufficient:\n",
        "        if False:\n",
        f"{_REFUSED}[an-answerable-query-with-no-grade-2-chunk]",
        f"{_RS}test_construction_is_validated_like_loading",
    ),
    _r210c(
        30,
        "a no-answer query may hold a grade-2 chunk",
        RETRIEVAL_SCHEMA,
        "        if not self.answerable and sufficient:\n",
        "        if False:\n",
        f"{_REFUSED}[a-no-answer-query-with-a-grade-2-chunk]",
    ),
    _r210c(
        31,
        "an unknown field is silently ignored",
        RETRIEVAL_SCHEMA,
        "    if unknown:\n",
        "    if False:\n",
        f"{_REFUSED}[unknown-top-level-field]",
        f"{_REFUSED}[unknown-query-field]",
    ),
    _r210c(
        32,
        "true and false pass as integers",
        RETRIEVAL_SCHEMA,
        "    if isinstance(value, bool) or not isinstance(value, int):\n"
        '        raise DatasetError(f"{where} must be an integer")\n',
        "    if not isinstance(value, int):\n"
        '        raise DatasetError(f"{where} must be an integer")\n',
        f"{_REFUSED}[a-boolean-grade]",
        f"{_REFUSED}[a-boolean-cutoff]",
    ),
    _r210c(
        33,
        "a judged chunk may lie out of scope",
        RETRIEVAL_SCHEMA,
        "                if not self._resolve(documents, chunk, where).in_scope:\n",
        "                if not self._resolve(documents, chunk, where).in_scope and False:\n",
        f"{_REFUSED}[a-judged-chunk-out-of-scope]",
        f"{_REFUSED}[a-judged-inactive-version]",
    ),
    _r210c(
        34,
        "a forbidden chunk may lie in scope",
        RETRIEVAL_SCHEMA,
        "                if self._resolve(documents, chunk, where).in_scope:\n",
        "                if self._resolve(documents, chunk, where).in_scope and False:\n",
        f"{_REFUSED}[a-forbidden-chunk-in-scope]",
    ),
    _r210c(
        35,
        "the neighbour hotel's active documents count as in scope",
        RETRIEVAL_SCHEMA,
        '        return self.hotel == "evaluated" and self.status == "active"\n',
        '        return self.status == "active"\n',
        f"{_RS}test_a_valid_dataset_loads_with_everything_it_declared",
    ),
    _r210c(
        36,
        "the canonical form keeps keys in insertion order",
        RETRIEVAL_SCHEMA,
        '            self.as_mapping(), sort_keys=True, separators=(",", '
        '":"), ensure_ascii=False\n',
        '            self.as_mapping(), sort_keys=False, separators=(",", '
        '":"), ensure_ascii=False\n',
        f"{_RS}test_the_checksum_is_pinned",
        f"{_RS}test_the_canonical_json_has_sorted_keys_and_compact_separators",
    ),
    _r210c(
        37,
        "the canonical form escapes non-ASCII text",
        RETRIEVAL_SCHEMA,
        '            self.as_mapping(), sort_keys=True, separators=(",", '
        '":"), ensure_ascii=False\n',
        '            self.as_mapping(), sort_keys=True, separators=(",", ":"), ensure_ascii=True\n',
        f"{_RS}test_the_checksum_is_pinned",
        f"{_RS}test_the_canonical_json_has_sorted_keys_and_compact_separators",
    ),
    _r210c(
        38,
        "judgments keep their authoring order, so reordering them changes the checksum",
        RETRIEVAL_SCHEMA,
        '            self, "relevant", tuple(sorted(self.relevant, key=lambda item: item.ref))\n',
        '            self, "relevant", tuple(self.relevant)\n',
        f"{_RS}test_the_checksum_ignores_the_order_of_keys_and_of_judgments",
        f"{_RS}test_the_judgment_lists_are_stored_sorted",
    ),
    _r210c(
        39,
        "a duplicate JSON key silently replaces the first",
        RETRIEVAL_SCHEMA,
        "    if duplicated:\n",
        "    if False:\n",
        f"{_RS}test_duplicate_json_keys_are_refused_not_resolved",
    ),
    _r210c(
        40,
        "a model-captured query needs no provenance",
        RETRIEVAL_SCHEMA,
        '        if (self.origin == "model_captured") != (self.provenance is not None):\n',
        "        if False:\n",
        f"{_REFUSED}[model_captured-with-no-provenance]",
        f"{_REFUSED}[a-developer-query-with-provenance]",
    ),
    # R2.10C.2.1: corpus-derived leakage, the grade-1-only lenient check, the bootstrap.
    _r210c(
        41,
        "leakage ignores status, so a superseded or withdrawn version passes",
        RETRIEVAL_METRICS,
        '        if document.hotel != "evaluated" or document.status != "active":\n',
        '        if document.hotel != "evaluated":\n',
        f"{_RM}test_a_superseded_version_leaks",
        f"{_RM}test_a_withdrawn_document_leaks",
    ),
    _r210c(
        42,
        "leakage ignores the hotel, so the neighbour's active document passes",
        RETRIEVAL_METRICS,
        '        if document.hotel != "evaluated" or document.status != "active":\n',
        '        if document.status != "active":\n',
        f"{_RM}test_a_neighbour_chunk_leaks_even_when_no_forbidden_list_names_it",
        f"{_RM}test_emptying_every_forbidden_list_cannot_pass_the_leakage_gate",
    ),
    _r210c(
        43,
        "leakage is read from the query's forbidden list again",
        RETRIEVAL_METRICS,
        "        leaked=leaked(dataset, ranked),\n",
        "        leaked=trap_hits(query, ranked),\n",
        f"{_RM}test_a_neighbour_chunk_leaks_even_when_no_forbidden_list_names_it",
        f"{_RM}test_emptying_every_forbidden_list_cannot_pass_the_leakage_gate",
    ),
    _r210c(
        44,
        "leakage counts leaking chunks, not leaking queries",
        RETRIEVAL_METRICS,
        '        "scope_leakage": _proportion(sum(bool(item.leaked) for item in outcomes), '
        "len(outcomes)),\n",
        '        "scope_leakage": _proportion(sum(len(item.leaked) for item in outcomes), '
        "len(outcomes)),\n",
        f"{_RM}test_a_query_with_several_leaking_chunks_counts_once",
    ),
    _r210c(
        45,
        "no-answer queries are left out of the leakage rate",
        RETRIEVAL_METRICS,
        '        "scope_leakage": _proportion(sum(bool(item.leaked) for item in outcomes), '
        "len(outcomes)),\n",
        '        "scope_leakage": _proportion(sum(bool(item.leaked) for item in answerable), '
        "len(answerable)),\n",
        f"{_RM}test_no_answer_queries_are_in_the_leakage_denominator",
    ),
    _r210c(
        46,
        "the lenient no-answer check accepts grade 2, which can never fail",
        RETRIEVAL_METRICS,
        "    if isinstance(value, bool) or not isinstance(value, int) or "
        "value != LENIENT_MIN_GRADE:\n",
        "    if isinstance(value, bool) or not isinstance(value, int) or value not in (1, 2):\n",
        f"{_RM}test_a_malformed_configuration_is_refused[lenient-2]",
        f"{_RM}test_a_threshold_passed_directly_is_checked_too",
    ),
    _r210c(
        47,
        "the bootstrap ignores its seed",
        RETRIEVAL_METRICS,
        "    generator = random.Random(seed)\n",
        "    generator = random.Random()\n",
        f"{_RM}test_the_same_seed_gives_the_same_interval",
        f"{_RM}test_another_seed_is_supported_and_recorded",
    ),
    _r210c(
        48,
        "the bootstrap ignores the resample count it was given",
        RETRIEVAL_METRICS,
        "        for _ in range(resamples)\n",
        "        for _ in range(BOOTSTRAP_RESAMPLES)\n",
        f"{_RM}test_another_seed_is_supported_and_recorded",
    ),
    _r210c(
        49,
        "the lower percentile is one rank too high",
        RETRIEVAL_METRICS,
        "    return ordered[low_rank - 1], ordered[high_rank - 1]\n",
        "    return ordered[low_rank], ordered[high_rank - 1]\n",
        f"{_RM}test_the_percentiles_are_the_nearest_ranks",
    ),
    _r210c(
        50,
        "the upper percentile is one rank too high",
        RETRIEVAL_METRICS,
        "    return ordered[low_rank - 1], ordered[high_rank - 1]\n",
        "    return ordered[low_rank - 1], ordered[high_rank]\n",
        f"{_RM}test_the_percentiles_are_the_nearest_ranks",
    ),
    _r210c(
        51,
        "fewer than ten queries still get an interval",
        RETRIEVAL_METRICS,
        "    if n < min_n:\n",
        "    if n < 1:\n",
        f"{_RM}test_below_ten_queries_there_is_no_interval",
    ),
    _r210c(
        52,
        "a zero-width interval is never flagged",
        RETRIEVAL_METRICS,
        '    block["zero_width"] = low == high\n',
        '    block["zero_width"] = False\n',
        f"{_RM}test_a_zero_width_interval_is_flagged",
    ),
    _r210c(
        53,
        "the bootstrap does not resample: every resample is the sample itself",
        RETRIEVAL_METRICS,
        "        math.fsum(observations[generator.randrange(n)] for _ in range(n)) / n\n",
        "        math.fsum(observations) / n\n",
        f"{_RM}test_the_same_seed_gives_the_same_interval",
        f"{_RM}test_the_interval_lies_around_the_mean_and_inside_the_values",
    ),
    _r210c(
        54,
        "a mean is resampled over more observations than it has queries",
        RETRIEVAL_METRICS,
        '        "value": round(float(sum(values) / len(values)), DIGITS) if values else None,\n'
        '        "bootstrap_95": bootstrap_interval(list(values)),\n',
        '        "value": round(float(sum(values) / len(values)), DIGITS) if values else None,\n'
        '        "bootstrap_95": bootstrap_interval(list(values) * 2),\n',
        f"{_RM}test_the_resampling_unit_is_the_query_not_the_chunk",
        f"{_RM}test_rates_carry_a_wilson_interval_and_means_a_bootstrap_block",
    ),
    # R2.10C.3a: schema v2 (sources, versions, limits, occurrence provenance), the approved config.
    _r210c(
        55,
        "a document may supersede a version that is not superseded",
        RETRIEVAL_SCHEMA,
        '            if target.status != "superseded":\n',
        "            if False:\n",
        f"{_REFUSED}[a-successor-of-an-active-version]",
    ),
    _r210c(
        56,
        "a superseded version may have no successor",
        RETRIEVAL_SCHEMA,
        '            if document.status == "superseded" and document.doc_id not in successors:\n',
        "            if False:\n",
        f"{_REFUSED}[a-superseded-version-without-a-successor]",
    ),
    _r210c(
        57,
        "a new version may come before the version it is made from",
        RETRIEVAL_SCHEMA,
        "            if position[target.doc_id] >= position[document.doc_id]:\n",
        "            if False:\n",
        f"{_REFUSED}[a-new-version-before-the-one-it-supersedes]",
    ),
    _r210c(
        58,
        "a version may be superseded twice",
        RETRIEVAL_SCHEMA,
        "            if target.doc_id in successors:\n",
        "            if False:\n",
        f"{_REFUSED}[a-version-superseded-twice]",
    ),
    _r210c(
        59,
        "a version may be superseded from another hotel",
        RETRIEVAL_SCHEMA,
        "            if target.hotel != document.hotel:\n",
        "            if False:\n",
        f"{_REFUSED}[a-sole-successor-in-another-hotel]",
    ),
    Mutation(
        "R2.10C-M60",
        "R2.10C",
        "a document may supersede itself",
        one(
            RETRIEVAL_SCHEMA,
            "            if target.doc_id == document.doc_id:\n",
            "            if False:\n",
        ),
        (f"{_REFUSED}[supersedes-itself]",),
        note=(
            "Diagnostic by design: without this check a self-supersession is still refused, by the "
            "status or the order rule. The killer asserts the explicit message, which is the "
            "check's purpose (R2.10C.3a remediation, F2)."
        ),
    ),
    _r210c(
        61,
        "a limit above the search route's maximum is accepted",
        RETRIEVAL_SCHEMA,
        "    if not 1 <= limit <= MAX_LIMIT:\n",
        "    if not 1 <= limit:\n",
        f"{_REFUSED}[a-limit-above-20]",
    ),
    _r210c(
        62,
        "a limit of 0 is accepted",
        RETRIEVAL_SCHEMA,
        "    if not 1 <= limit <= MAX_LIMIT:\n",
        "    if not limit <= MAX_LIMIT:\n",
        f"{_REFUSED}[a-limit-of-0]",
    ),
    _r210c(
        63,
        "the provenance limit may differ from the query's",
        RETRIEVAL_SCHEMA,
        "        if self.provenance is not None and self.provenance.limit != self.limit:\n",
        "        if False:\n",
        f"{_REFUSED}[a-provenance-limit-that-differs]",
    ),
    _r210c(
        64,
        "an occurrence may be recorded twice",
        RETRIEVAL_SCHEMA,
        "        if len(set(self.occurrences)) != len(self.occurrences):\n",
        "        if False:\n",
        f"{_REFUSED}[an-occurrence-recorded-twice]",
    ),
    _r210c(
        65,
        "a provenance may record no occurrence",
        RETRIEVAL_SCHEMA,
        "        if not isinstance(self.occurrences, tuple) or not self.occurrences:\n",
        "        if not isinstance(self.occurrences, tuple):\n",
        f"{_REFUSED}[no-occurrences]",
    ),
    _r210c(
        66,
        "attempt 0 is accepted",
        RETRIEVAL_SCHEMA,
        '        if _integer(self.attempt, "occurrence attempt") < 1:\n',
        '        if _integer(self.attempt, "occurrence attempt") < 0:\n',
        f"{_REFUSED}[attempt-0]",
    ),
    _r210c(
        67,
        "a run key loses its @, so a captured run cannot be recorded as captured",
        RETRIEVAL_SCHEMA,
        '        _identifier(self.run, _RUN, "occurrence run")\n',
        '        _identifier(self.run, _ID, "occurrence run")\n',
        f"{_RS}test_a_run_key_keeps_its_at_sign_as_captured",
    ),
    _r210c(
        68,
        "occurrences keep their authoring order, so reordering them changes the checksum",
        RETRIEVAL_SCHEMA,
        '        object.__setattr__(self, "occurrences", tuple(sorted(self.occurrences)))\n',
        '        object.__setattr__(self, "occurrences", tuple(self.occurrences))\n',
        f"{_RS}test_occurrences_are_stored_sorted",
    ),
    _r210c(
        69,
        "a source digest need not match the copied text",
        RETRIEVAL_SCHEMA,
        "        if self.source.text_sha256 != content_sha256(self.paragraphs):\n",
        "        if False:\n",
        f"{_REFUSED}[a-source-digest-that-does-not-match-the-text]",
    ),
    _r210c(
        70,
        "a capture file may be any text, an absolute path included",
        RETRIEVAL_SCHEMA,
        '        _identifier(self.capture_file, _PATH, "provenance capture_file")\n',
        '        _text(self.capture_file, "provenance capture_file")\n',
        f"{_REFUSED}[a-malformed-capture-file]",
    ),
    _r210c(
        71,
        "a source module may be any text, a parent or absolute path included",
        RETRIEVAL_SCHEMA,
        '        _identifier(self.module, _PATH, "source module")\n',
        '        _text(self.module, "source module")\n',
        f"{_REFUSED}[a-malformed-source-module]",
        f"{_REFUSED}[an-absolute-source-module]",
    ),
    _r210c(
        72,
        "a ranking longer than the query's limit is accepted",
        RETRIEVAL_METRICS,
        "        if len(items) > limits[query_id]:\n",
        "        if False:\n",
        f"{_RM}test_invalid_results_are_refused[more-than-its-limit]",
    ),
    _r210c(
        73,
        "the approved configuration counts grade 1 for MRR@5",
        RETRIEVAL_METRICS,
        "    mrr_min_grade=2, ndcg_gains=(0, 1, 3), no_answer_lenient_min_grade=1\n",
        "    mrr_min_grade=1, ndcg_gains=(0, 1, 3), no_answer_lenient_min_grade=1\n",
        f"{_RM}test_the_approved_v2_configuration",
        f"{_RM}test_under_the_v2_configuration_mrr_is_positive_exactly_when_success_holds[grade-1]",
    ),
    _r210c(
        74,
        "the approved configuration uses linear gains",
        RETRIEVAL_METRICS,
        "    mrr_min_grade=2, ndcg_gains=(0, 1, 3), no_answer_lenient_min_grade=1\n",
        "    mrr_min_grade=2, ndcg_gains=(0, 1, 2), no_answer_lenient_min_grade=1\n",
        f"{_RM}test_the_approved_v2_configuration",
    ),
    # R2.10C.3b: the knowledge_retrieval_v2 snapshot, its sources and the R2.9Y capture.
    _r210c(
        75,
        "a snapshot whose checksum is not the pinned one is loaded",
        RETRIEVAL_V2,
        '    if actual != expected_sha256:\n        raise SnapshotError(f"snapshot checksum',
        '    if False:\n        raise SnapshotError(f"snapshot checksum',
        f"{_RV}test_a_changed_snapshot_is_refused",
    ),
    _r210c(
        76,
        "a capture whose bytes are not the pinned ones is read",
        RETRIEVAL_V2,
        '    if actual != expected_sha256:\n        raise SnapshotError(f"capture SHA-256',
        '    if False:\n        raise SnapshotError(f"capture SHA-256',
        f"{_RV}test_the_capture_is_the_pinned_one",
    ),
    _r210c(
        77,
        "a search repeated within one attempt is merged instead of refused",
        RETRIEVAL_V2,
        "                    if occurrence in seen:\n",
        "                    if False:\n",
        f"{_RV}test_a_repeat_within_one_attempt_is_refused_not_merged",
    ),
    _r210c(
        78,
        "captured searches are grouped without their limit",
        RETRIEVAL_V2,
        "                    seen = groups.setdefault((case, query, limit), [])\n",
        "                    seen = groups.setdefault((case, query, 5), [])\n",
        f"{_RV}test_the_captured_ids_follow_first_occurrence",
        f"{_RV}test_the_dataset_holds_exactly_the_captured_queries",
    ),
    _r210c(
        79,
        "captured ids are numbered against first-occurrence order",
        RETRIEVAL_V2,
        '    return f"r29y.{item.case}.{same_case.index(item) + 1}"\n',
        '    return f"r29y.{item.case}.{len(same_case) - same_case.index(item)}"\n',
        f"{_RV}test_the_captured_ids_follow_first_occurrence",
    ),
    _r210c(
        80,
        "occurrences that differ from the capture go unreported",
        RETRIEVAL_V2,
        "        if recorded != sorted(item.occurrences):\n",
        "        if False:\n",
        f"{_DIFFERS}[dropped-occurrence]",
        f"{_DIFFERS}[changed-run]",
    ),
    _r210c(
        81,
        "a limit that differs from the capture goes unreported",
        RETRIEVAL_V2,
        "        if query.limit != item.limit or provenance.limit != item.limit:\n",
        "        if False:\n",
        f"{_DIFFERS}[changed-limit]",
    ),
    _r210c(
        82,
        "a captured query missing from the dataset goes unreported",
        RETRIEVAL_V2,
        "    for query_id in sorted(set(expected) - set(actual_ids)):\n",
        "    for query_id in []:\n",
        f"{_DIFFERS}[missing-query]",
        f"{_RV}test_a_search_the_dataset_lacks_is_reported",
    ),
    _r210c(
        83,
        "a dataset query the capture lacks goes unreported",
        RETRIEVAL_V2,
        "    for query_id in sorted(set(actual_ids) - set(expected)):\n",
        "    for query_id in []:\n",
        f"{_DIFFERS}[extra-query]",
    ),
    _r210c(
        84,
        "a provenance naming another capture checksum goes unreported",
        RETRIEVAL_V2,
        "        if provenance.capture_sha256 != capture_sha256:\n",
        "        if False:\n",
        f"{_DIFFERS}[wrong-capture-sha]",
    ),
    _r210c(
        85,
        "a provenance naming another capture file goes unreported",
        RETRIEVAL_V2,
        "        if provenance.capture_file != CAPTURE_FILE:\n",
        "        if False:\n",
        f"{_DIFFERS}[wrong-capture-file]",
    ),
    _r210c(
        86,
        "a copy whose fields differ from its source goes unreported",
        RETRIEVAL_V2,
        "            if getattr(document, field) != getattr(source, field):\n",
        "            if False:\n",
        f"{_DRIFT}[title]",
        f"{_DRIFT}[status]",
    ),
    _r210c(
        87,
        "every fixture document is read as the evaluated hotel's",
        RETRIEVAL_V2,
        '    hotel = "neighbour" if item.hotel == NEIGHBOUR_HOTEL else "evaluated"\n',
        '    hotel = "evaluated"\n',
        f"{_RV}test_every_document_matches_its_source",
    ),
    _r210c(
        88,
        "every fixture document is read as active",
        RETRIEVAL_V2,
        '    return SourceDocument(item.title, "english", item.status, hotel, (item.text,))\n',
        '    return SourceDocument(item.title, "english", "active", hotel, (item.text,))\n',
        f"{_RV}test_every_document_matches_its_source",
    ),
    _r210c(
        89,
        "the snapshot is rendered without sorted keys",
        RETRIEVAL_V2,
        "indent=2, sort_keys=True, ensure_ascii=False) + ",
        "indent=2, sort_keys=False, ensure_ascii=False) + ",
        f"{_RV}test_the_file_is_exactly_its_canonical_rendering",
    ),
    _r210c(
        90,
        "the capture is hashed as checked out, so a CRLF checkout is refused",
        RETRIEVAL_V2,
        '    content = raw.replace(b"\\r\\n", b"\\n")\n',
        "    content = raw\n",
        f"{_RV}test_a_crlf_checkout_of_the_capture_is_the_same_capture",
    ),
    # R2.10C.3b: the harness batches pytest killers (WinError 206).
    _r210c(
        91,
        "the last, partly filled batch of killers is dropped",
        MUTATION_HARNESS,
        "    if current:\n        batches.append(current)\n",
        "",
        f"{_HT}test_killers_are_split_into_batches_within_the_bound",
        f"{_HT}test_no_killers_make_no_batch_and_a_few_make_one",
    ),
    _r210c(
        92,
        "each batch's verdicts replace the earlier batches' instead of joining them",
        MUTATION_HARNESS,
        "                results.update(parse_pytest_summary(completed.stdout, batch))\n",
        "                results = parse_pytest_summary(completed.stdout, batch)\n",
        f"{_HT}test_verdicts_are_gathered_from_every_batch",
    ),
    _r210c(
        93,
        "the database is rebuilt only before the first batch",
        MUTATION_HARNESS,
        '                    run_in_copy(copy, env, RESET_DATABASE, "could '
        'not reset the test database")\n',
        "                    if not results:\n"
        '                        run_in_copy(copy, env, RESET_DATABASE, "could '
        'not reset the test database")\n',
        f"{_HT}test_a_database_backed_run_is_rebuilt_before_every_batch",
    ),
    # R2.10C.3c: the review sheet and the review form.
    _r210c(
        94,
        "a form made for another dataset checksum is accepted",
        RETRIEVAL_REVIEW,
        '            if form["dataset"][field] != value:\n',
        "            if False:\n",
        f"{_RR}test_a_form_claiming_another_checksum_is_refused",
        f"{_RR}test_a_review_of_another_dataset_is_refused",
    ),
    _r210c(
        95,
        "a form made against another review sheet is accepted",
        RETRIEVAL_REVIEW,
        '    if form["review_sheet_sha256"] != review_sheet_sha256:\n',
        "    if False:\n",
        f"{_RR}test_a_review_against_another_sheet_is_refused",
    ),
    _r210c(
        96,
        "a changed grade needs no rationale",
        RETRIEVAL_REVIEW,
        "        if not _explained(rationale):\n"
        '            problems.append(f"{where}: a change needs a rationale")\n',
        '        if False:\n            problems.append(f"{where}: a change needs a rationale")\n',
        f"{_RR}test_a_malformed_review_is_refused[change-no-rationale]",
        f"{_RR}test_a_malformed_review_is_refused[change-blank-rationale]",
    ),
    _r210c(
        97,
        "a 'change' to the proposed grade is accepted",
        RETRIEVAL_REVIEW,
        "        elif grade == proposed[1]:\n",
        "        elif False:\n",
        f"{_RR}test_a_malformed_review_is_refused[same-grade]",
    ),
    _r210c(
        98,
        "an undecided judgment is not reported as outstanding",
        RETRIEVAL_REVIEW,
        '            if judgment["decision"] is None:\n',
        "            if False:\n",
        f"{_RR}test_a_partial_review_lists_exactly_what_is_outstanding",
        f"{_RR}test_a_blank_form_is_not_a_review",
    ),
    _r210c(
        99,
        "an added judgment may name an out-of-scope chunk",
        RETRIEVAL_REVIEW,
        "    elif not found[0].in_scope:\n",
        "    elif False:\n",
        f"{_RR}test_a_malformed_review_is_refused[added-out-of-scope]",
        f"{_RR}test_a_malformed_review_is_refused[added-neighbour]",
    ),
    _r210c(
        100,
        "the sheet is hashed as checked out, so a CRLF checkout is another sheet",
        RETRIEVAL_REVIEW,
        '    return hashlib.sha256(text.replace("\\r\\n", "\\n").encode("utf-8")).hexdigest()\n',
        '    return hashlib.sha256(text.encode("utf-8")).hexdigest()\n',
        f"{_RR}test_a_crlf_checkout_of_the_sheet_is_the_same_sheet",
    ),
    _r210c(
        101,
        "true is accepted as grade 1",
        RETRIEVAL_REVIEW,
        "    return isinstance(value, int) and not isinstance(value, bool) and value in GRADES\n",
        "    return isinstance(value, int) and value in GRADES\n",
        f"{_RR}test_a_malformed_review_is_refused[grade-bool]",
        f"{_RR}test_a_malformed_review_is_refused[added-grade-bool]",
    ),
    _r210c(
        102,
        "a review date that is no calendar date is accepted",
        RETRIEVAL_REVIEW,
        "                dt.date.fromisoformat(str(reviewed_on))\n",
        "                pass\n",
        f"{_RR}test_a_malformed_review_is_refused[bad-date]",
    ),
    _r210c(
        103,
        "a chunk may be added at grade 0",
        RETRIEVAL_REVIEW,
        "    if not _is_grade(grade) or grade == 0:\n",
        "    if not _is_grade(grade):\n",
        f"{_RR}test_a_malformed_review_is_refused[added-grade-0]",
    ),
    _r210c(
        104,
        "a chunk in another language graded 2 is not flagged",
        RETRIEVAL_REVIEW,
        '        "CROSS-LANGUAGE-GRADE-2": any(item.grade == 2 for item in foreign),\n',
        '        "CROSS-LANGUAGE-GRADE-2": False,\n',
        f"{_RR}test_a_chunk_in_another_language_graded_2_is_flagged",
    ),
    _r210c(
        105,
        "a query revision needs no rationale",
        RETRIEVAL_REVIEW,
        '    if decision == "revise" and not _explained(rationale):\n',
        "    if False:\n",
        f"{_RR}test_a_malformed_review_is_refused[revise-no-rationale]",
    ),
    _r210c(
        106,
        "stopwords are not folded, so a Greek final sigma escapes them",
        RETRIEVAL_REVIEW,
        "word not in _FOLDED_STOPWORDS and",
        "word not in STOPWORDS and",
        f"{_RR}test_words_are_whole_case_folded_words_without_stopwords_or_numbers",
    ),
    _r210c(
        107,
        "write-form overwrites a review in progress",
        RETRIEVAL_REVIEW,
        "        if FORM_PATH.exists():\n",
        "        if False:\n",
        f"{_RR}test_write_form_never_overwrites_a_review",
    ),
    _r210c(
        108,
        "an accepted grade needs no rationale",
        RETRIEVAL_REVIEW,
        '        if decision == "accept" and not _explained(rationale):\n',
        "        if False:\n",
        f"{_RR}test_a_malformed_review_is_refused[accept-no-rationale]",
        f"{_RR}test_a_malformed_review_is_refused[accept-blank-rationale]",
        f"{_RR}test_every_judgment_decision_needs_a_rationale",
    ),
    _r210c(
        109,
        "the certificate ignores precisions that disagree",
        RETRIEVAL_NUMERICS,
        "    if r1.hex() != r2.hex():\n",
        "    if False:\n",
        f"{_RN}test_precisions_that_disagree_are_refused",
    ),
    _r210c(
        110,
        "the certificate accepts D - E on the lower midpoint",
        RETRIEVAL_NUMERICS,
        "    if low < exact - error and exact + error < high:\n",
        "    if low <= exact - error and exact + error < high:\n",
        f"{_RN}test_the_certificate_is_strict_at_both_ends",
    ),
    _r210c(
        111,
        "the certificate accepts D + E on the upper midpoint",
        RETRIEVAL_NUMERICS,
        "    if low < exact - error and exact + error < high:\n",
        "    if low < exact - error and exact + error <= high:\n",
        f"{_RN}test_the_certificate_is_strict_at_both_ends",
    ),
    _r210c(
        112,
        "an exact tie is accepted for an odd significand",
        RETRIEVAL_NUMERICS,
        "    return error == 0 and exact in (low, high) and even_significand(r)\n",
        "    return error == 0 and exact in (low, high)\n",
        f"{_RN}test_an_exact_tie_is_accepted_only_for_an_even_significand",
    ),
    _r210c(
        113,
        "a midpoint is accepted as a tie although E > 0",
        RETRIEVAL_NUMERICS,
        "    return error == 0 and exact in (low, high) and even_significand(r)\n",
        "    return exact in (low, high) and even_significand(r)\n",
        f"{_RN}test_an_exact_tie_is_accepted_only_for_an_even_significand",
    ),
    _r210c(
        114,
        "the overflow threshold is the largest double itself",
        RETRIEVAL_NUMERICS,
        "OVERFLOW_THRESHOLD: Final = Fraction(2**1024 - 2**970)\n",
        "OVERFLOW_THRESHOLD: Final = Fraction(2**1024 - 2**971)\n",
        f"{_RN}test_the_midpoints_and_the_overflow_threshold",
    ),
    _r210c(
        115,
        "the square-root error bound is taken at P1",
        RETRIEVAL_NUMERICS,
        "adjusted() - SQRT_PRECISIONS[1] + 1)",
        "adjusted() - SQRT_PRECISIONS[0] + 1)",
        f"{_RN}test_a_square_root_is_computed_at_both_precisions",
        f"{_RN}test_the_square_root_error_bound_is_half_a_unit_in_the_last_digit",
    ),
    _r210c(
        116,
        "the logarithm error bound is one unit, not two",
        RETRIEVAL_NUMERICS,
        "    return 2 * Fraction(10) ** (1 - LOG_PRECISIONS[1]) * abs(Fraction(second))\n",
        "    return Fraction(10) ** (1 - LOG_PRECISIONS[1]) * abs(Fraction(second))\n",
        f"{_RN}test_the_logarithm_error_bound_is_two_units_of_p2_relative",
    ),
    _r210c(
        117,
        "a flag other than Inexact and Rounded is let through",
        RETRIEVAL_NUMERICS,
        "    if forbidden:\n",
        "    if False:\n",
        f"{_RN}test_a_flag_other_than_inexact_and_rounded_refuses",
    ),
    _r210c(
        118,
        "Subnormal is not trapped",
        RETRIEVAL_NUMERICS,
        "    decimal.Subnormal,\n",
        "",
        f"{_RN}test_the_context_is_the_contract",
        f"{_RN}test_every_trapped_signal_refuses[Subnormal]",
    ),
    _r210c(
        119,
        "the contexts round half up",
        RETRIEVAL_NUMERICS,
        "ROUNDING: Final = decimal.ROUND_HALF_EVEN\n",
        "ROUNDING: Final = decimal.ROUND_HALF_UP\n",
        f"{_RN}test_the_context_is_the_contract",
    ),
    _r210c(
        120,
        "a subnormal square-root input is accepted",
        RETRIEVAL_NUMERICS,
        "    if not (math.isfinite(x) and x >= sys.float_info.min):\n",
        "    if not (math.isfinite(x) and x > 0):\n",
        f"{_RN}test_a_square_root_input_must_be_positive_normal_and_finite",
    ),
    _r210c(
        121,
        "a discount outside (1, 4) is accepted",
        RETRIEVAL_NUMERICS,
        "    if not low < value < high:\n",
        "    if False:\n",
        f"{_RN}test_a_discount_outside_one_to_four_is_refused",
    ),
    _r210c(
        122,
        "the pure-Python decimal is accepted",
        RETRIEVAL_NUMERICS,
        '    if getattr(module, "Decimal", None) is not _decimal.Decimal:\n',
        "    if False:\n",
        f"{_RN}test_cpython_decimal_is_required",
    ),
    _r210c(
        123,
        "the log2(5) literal is one unit in the last place off",
        RETRIEVAL_NUMERICS,
        'LOG2_5: Final = float.fromhex("0x1.2934f0979a371p+1")\n',
        'LOG2_5: Final = float.fromhex("0x1.2934f0979a372p+1")\n',
        f"{_RN}test_the_discount_table_is_the_pinned_binary64_values",
    ),
    _r210c(
        124,
        "the computation runs in a copy of the caller's context",
        RETRIEVAL_NUMERICS,
        "    with decimal.localcontext(context(precision)) as local:\n",
        "    with decimal.localcontext() as local:\n",
        f"{_RN}test_each_literal_is_certified_at_both_precisions",
        f"{_RN}test_the_callers_context_is_neither_used_nor_changed",
    ),
    _r210c(
        125,
        "the writer accepts float objects",
        RETRIEVAL_CANONICAL,
        (
            '        raise CanonicalError(f"{where}: the writer refuses f'
            'loat objects; wrap it in Binary64")\n'
        ),
        "        return value\n",
        f"{_RC}test_the_writer_refuses_any_float_object",
    ),
    _r210c(
        126,
        "the writer keeps insertion order",
        RETRIEVAL_CANONICAL,
        "        plain, sort_keys=True, separators",
        "        plain, sort_keys=False, separators",
        f"{_RC}test_the_writer_is_independent_of_insertion_order",
    ),
    _r210c(
        127,
        "a binary64 string that does not round-trip is accepted",
        RETRIEVAL_CANONICAL,
        "    if float.hex(value) != text:\n",
        "    if False:\n",
        f"{_RC}test_a_binary64_string_that_does_not_round_trip_is_refused",
    ),
    _r210c(
        128,
        "the reader accepts bytes the writer would write differently",
        RETRIEVAL_CANONICAL,
        "    if dumps(value) != data:\n",
        "    if False:\n",
        f"{_RC}test_the_reader_refuses_anything_not_written_byte_for_byte",
    ),
    _r210c(
        129,
        "null is accepted where none is declared",
        RETRIEVAL_CANONICAL,
        "        if spec.nullable:\n            return\n",
        "        if True:\n            return\n",
        f"{_RC}test_null_is_allowed_only_where_declared_nullable",
    ),
    _r210c(
        130,
        "an unordered list need not be sorted",
        RETRIEVAL_CANONICAL,
        "            if keys != sorted(keys) or len(set(keys)) != len(keys):\n",
        "            if len(set(keys)) != len(keys):\n",
        f"{_RC}test_values_of_another_type_are_refused",
    ),
    _r210c(
        131,
        "an object may carry undeclared keys",
        RETRIEVAL_CANONICAL,
        "            if missing or extra:\n",
        "            if missing:\n",
        f"{_RC}test_values_of_another_type_are_refused",
    ),
    _r210c(
        132,
        "a binary64 field accepts a float object read as JSON",
        RETRIEVAL_CANONICAL,
        (
            '        raise CanonicalError(f"{where}: a binary64 is a floa'
            't.hex string; got {text!r}")\n'
        ),
        "        return float(text)  # type: ignore[arg-type]\n",
        f"{_RC}test_values_of_another_type_are_refused",
    ),
    _r210c(
        133,
        "the fingerprint hashes the components, not the inputs",
        RETRIEVAL_FINGERPRINT,
        '    """SHA-256 of the canonical form of `inputs`."""\n    return canon.sha256(inputs)\n',
        (
            '    """SHA-256 of the canonical form of `inputs`."""\n    ret'
            "urn canon.sha256(components(inputs))\n"
        ),
        f"{_RF}test_the_fingerprint_is_sha256_of_the_canonical_inputs",
    ),
    _r210c(
        134,
        "a manifest whose fingerprint is not its inputs' passes",
        RETRIEVAL_FINGERPRINT,
        '    if manifest["fingerprint"] != fingerprint(manifest["inputs"]):\n',
        "    if False:\n",
        f"{_RF}test_tampering_with_one_group_names_that_group",
    ),
    _r210c(
        135,
        "results are compared before the fingerprint",
        RETRIEVAL_FINGERPRINT,
        '    if pinned["fingerprint"] != measured["fingerprint"]:\n',
        "    if False:\n",
        f"{_RF}test_the_comparison_is_fingerprint_first_then_results",
    ),
    _r210c(
        136,
        "an ordered group may be out of its declared order",
        RETRIEVAL_FINGERPRINT,
        "    if order != sorted(order) or len(set(order)) != len(order):\n",
        "    if len(set(order)) != len(order):\n",
        f"{_RF}test_ordered_groups_must_keep_their_declared_order",
    ),
    _r210c(
        137,
        "a dirty tracked tree is measured",
        RETRIEVAL_FINGERPRINT,
        "    if status:\n",
        "    if False:\n",
        f"{_RF}test_a_dirty_tracked_tree_refuses",
    ),
    _r210c(
        138,
        "an untracked migration is ignored",
        RETRIEVAL_FINGERPRINT,
        '    if untracked:\n        raise refuse("repository", f"untracked files under',
        '    if False:\n        raise refuse("repository", f"untracked files under',
        f"{_RF}test_an_untracked_migration_refuses",
    ),
    _r210c(
        139,
        "a missing source is skipped",
        RETRIEVAL_FINGERPRINT,
        '    if missing:\n        raise refuse("repository", f"sources missing',
        '    if False:\n        raise refuse("repository", f"sources missing',
        f"{_RF}test_a_missing_source_refuses",
    ),
    _r210c(
        140,
        "a module imported from elsewhere is accepted",
        RETRIEVAL_FINGERPRINT,
        "        if found is None or Path(found).resolve() != (repository / path).resolve():\n",
        "        if found is None:\n",
        f"{_RF}test_a_module_imported_from_elsewhere_refuses",
    ),
    _r210c(
        141,
        "the workflow variable need not match the declared image",
        RETRIEVAL_FINGERPRINT,
        "    if not (service == declared == variable):\n",
        "    if not (service == declared):\n",
        f"{_RF}test_a_missing_or_different_variable_refuses",
    ),
    _r210c(
        142,
        "the container may run another image than the inspected one",
        RETRIEVAL_FINGERPRINT,
        "    if container_image != image_id:\n",
        "    if False:\n",
        f"{_RF}test_any_image_identity_failure_refuses",
    ),
    _r210c(
        143,
        "the image need not list the declared digest",
        RETRIEVAL_FINGERPRINT,
        (
            '    if not isinstance(repo_digests, list) or f"postgres@{ima'
            'ge.digest}" not in repo_digests:\n'
        ),
        "    if not isinstance(repo_digests, list):\n",
        f"{_RF}test_any_image_identity_failure_refuses",
    ),
    _r210c(
        144,
        "the image architecture may disagree with version()",
        RETRIEVAL_FINGERPRINT,
        '    if BUILD_ARCHITECTURES[match.group(1)] != docker["platform"]["architecture"]:\n',
        "    if False:\n",
        f"{_RF}test_the_architecture_must_agree_with_the_build_target_of_version",
    ),
    _r210c(
        145,
        "an extra installed distribution is accepted",
        RETRIEVAL_FINGERPRINT,
        "    if missing or extra or wrong:\n",
        "    if missing or wrong:\n",
        f"{_RF}test_an_installed_set_that_is_not_the_lock_refuses",
    ),
    _r210c(
        146,
        "pip is not exempt from the installed set",
        RETRIEVAL_FINGERPRINT,
        'UNPINNED: Final = ("pip",)\n',
        "UNPINNED: Final = ()\n",
        f"{_RF}test_the_ci_install_of_the_dev_lock_is_exactly_the_installed_set",
    ),
    _r210c(
        147,
        "a runtime-lock pin may differ from the dev lock",
        RETRIEVAL_FINGERPRINT,
        '    if disagreeing:\n        raise refuse("installed_set", f"runtime-lock pins',
        '    if False:\n        raise refuse("installed_set", f"runtime-lock pins',
        f"{_RF}test_a_runtime_pin_that_differs_from_the_dev_lock_refuses",
    ),
    _r210c(
        148,
        "markers are ignored",
        RETRIEVAL_FINGERPRINT,
        "            holds = True if marker is None else marker.evaluate(",
        "            holds = True if True else marker.evaluate(",
        f"{_RF}test_a_marker_that_does_not_hold_excludes_its_pin",
    ),
    _r210c(
        149,
        "a file that differs from its RECORD hash passes",
        RETRIEVAL_FINGERPRINT,
        "        if digest != value:\n",
        "        if False:\n",
        f"{_RF}test_record_verification_catches_a_changed_or_missing_file",
    ),
    _r210c(
        150,
        "a non-exact pin is accepted",
        RETRIEVAL_FINGERPRINT,
        '            or specifiers[0].operator != "=="\n',
        "",
        f"{_RF}test_anything_but_an_exact_pin_refuses",
    ),
    _r210c(
        151,
        "a sign-off that does not approve is accepted",
        RETRIEVAL_FINGERPRINT,
        "    if not so.approves(record, dataset.checksum()):\n",
        "    if False:\n",
        f"{_RF}test_a_missing_or_mismatched_sign_off_refuses",
    ),
    _r210c(
        152,
        "a declared binary64 number stays an integer",
        RETRIEVAL_FINGERPRINT,
        "        return Binary64(float(value))\n",
        "        return value\n",
        f"{_RF}test_the_metrics_group_writes_every_binary64_as_float_hex",
    ),
    _r210c(
        153,
        "the discount table is left out of the metrics group",
        RETRIEVAL_FINGERPRINT,
        (
            '        "discount_table": {str(rank): Binary64(value) for ra'
            "nk, value in sorted(table.items())},\n"
        ),
        '        "discount_table": {},\n',
        f"{_RF}test_the_metrics_group_writes_every_binary64_as_float_hex",
    ),
    _r210c(
        154,
        "a NULL in a probe's row is accepted",
        RETRIEVAL_PROBES,
        (
            "        if any(value is None for index, value in enumerate(row)"
            " if index not in nullable):\n"
        ),
        "        if False:\n",
        f"{_RP}test_a_null_refuses",
    ),
    _r210c(
        155,
        "a chunk whose vector is not bound is accepted",
        RETRIEVAL_PROBES,
        "        if bound is not True:\n",
        "        if False:\n",
        f"{_RP}test_a_chunk_whose_vector_is_not_bound_refuses",
    ),
    _r210c(
        156,
        "document order is not read from the database",
        RETRIEVAL_PROBES,
        '                "document_order": order,\n',
        '                "document_order": 0,\n',
        f"{_RP}test_the_ingested_state_matches_the_plan",
    ),
    _r210c(
        157,
        "supersedes is not read from the database",
        RETRIEVAL_PROBES,
        '                "supersedes": None if sup is None else by_row_id[sup],\n',
        '                "supersedes": None,\n',
        f"{_RP}test_the_ingested_state_matches_the_plan",
    ),
    _r210c(
        158,
        "a document of another hotel is accepted",
        RETRIEVAL_PROBES,
        "        if hotel_id not in uploads.hotels:\n",
        "        if False:\n",
        f"{_RP}test_a_document_of_another_hotel_refuses",
    ),
    _r210c(
        159,
        "the echoed limit is not checked",
        RETRIEVAL_PROBES,
        '    if response.get("query") != query or response.get("limit") != limit:\n',
        '    if response.get("query") != query:\n',
        f"{_RP}test_a_served_result_that_differs_refuses",
    ),
    _r210c(
        160,
        "more results than the limit are accepted",
        RETRIEVAL_PROBES,
        "    if len(results) > limit:\n",
        "    if False:\n",
        f"{_RP}test_more_results_than_the_limit_refuses",
    ),
    _r210c(
        161,
        "served fields are not compared with the database",
        RETRIEVAL_PROBES,
        "        if served != (title, version, language, ordinal, text):\n",
        "        if False:\n",
        f"{_RP}test_a_served_result_that_differs_refuses",
    ),
    _r210c(
        162,
        "a stop-word file is hashed by name, not content",
        RETRIEVAL_PROBES,
        "            files[name] = hashlib.sha256(bytes(rows[0][0])).hexdigest()\n",
        "            files[name] = hashlib.sha256(name.encode()).hexdigest()\n",
        f"{_RP}test_the_text_search_group",
    ),
    _r210c(
        163,
        "every expected version is 1",
        RETRIEVAL_PROBES,
        (
            "        versions[doc_id] = 1 if document.supersedes is None "
            "else versions[document.supersedes] + 1\n"
        ),
        "        versions[doc_id] = 1\n",
        f"{_RP}test_the_expected_state",
    ),
    _r210c(
        164,
        "a second run overwrites the first",
        RETRIEVAL_ARTIFACTS,
        (
            "    stale = sorted(entry.name for entry in directory.iterdir()"
            " if entry.name != DOCKER_FILE)\n"
        ),
        "    stale: list[str] = []\n",
        f"{_RA}test_a_run_writes_once",
    ),
    _r210c(
        165,
        "the job log's digest is not checked",
        RETRIEVAL_ARTIFACTS,
        "    if log_digest != digest:\n",
        "    if False:\n",
        f"{_RA}test_a_wrong_log_digest_or_digest_file_fails",
    ),
    _r210c(
        166,
        "repository groups are recomputed at any commit, whatever its tree",
        RETRIEVAL_ARTIFACTS,
        "    if head_tree != tree:\n        return [",
        "    if False:\n        return [",
        f"{_RA}test_repository_groups_must_recompute_at_the_runs_tree",
    ),
    _r210c(
        167,
        "a refusal writes no refusal.json",
        RETRIEVAL_ARTIFACTS,
        (
            "    except MeasurementRefused as refusal:\n        _record_re"
            "fusal(out_dir, refusal, commit, tree, started, fetch_for_metadata, env)\n"
        ),
        "    except MeasurementRefused as refusal:\n",
        f"{_RA}test_a_dirty_tree_refuses_and_writes_only_refusal_json",
    ),
    _r210c(
        168,
        "a libc database may carry a datlocale",
        RETRIEVAL_PROBES,
        "        if raw_locale is not None:\n",
        "        if False:\n",
        f"{_RP}test_a_locale_that_does_not_fit_its_provider_refuses",
    ),
    _r210c(
        169,
        "builtin and icu may have a NULL datlocale",
        RETRIEVAL_PROBES,
        "    elif raw_locale is None:\n",
        "    elif False:\n",
        f"{_RP}test_a_locale_that_does_not_fit_its_provider_refuses",
    ),
    _r210c(
        170,
        "any column of the database row may be NULL",
        RETRIEVAL_PROBES,
        '    row = _one(fetch, DATABASE_SQL, {}, "database", frozenset({DATLOCALE_COLUMN}))\n',
        '    row = _one(fetch, DATABASE_SQL, {}, "database", frozenset(range(7)))\n',
        f"{_RP}test_any_other_null_in_the_database_row_refuses",
    ),
    _r210c(
        171,
        "any dictionary may have NULL init options",
        RETRIEVAL_PROBES,
        "            if key != fp.NULL_OPTIONS_DICTIONARY:\n",
        "            if False:\n",
        f"{_RP}test_null_init_options_are_only_pg_catalog_simples_and_empty_ones_never",
    ),
    _r210c(
        172,
        "empty init options are accepted",
        RETRIEVAL_PROBES,
        '        elif options == "":\n',
        "        elif False:\n",
        f"{_RP}test_null_init_options_are_only_pg_catalog_simples_and_empty_ones_never",
    ),
    _r210c(
        173,
        "any column of a dictionary row may be NULL",
        RETRIEVAL_PROBES,
        "            frozenset({DICTINITOPTION_COLUMN}),\n",
        "            frozenset(range(4)),\n",
        f"{_RP}test_any_other_null_in_a_dictionary_row_refuses",
    ),
    _r210c(
        174,
        "the manifest does not hold the locale to its provider",
        RETRIEVAL_FINGERPRINT,
        '    if libc != (database["locale"] is None):\n',
        "    if False:\n",
        f"{_RF}test_the_manifest_holds_the_locale_to_its_provider",
    ),
    _r210c(
        175,
        "the manifest accepts null init options for any dictionary",
        RETRIEVAL_FINGERPRINT,
        "        if (key, named) != (NULL_OPTIONS_DICTIONARY, NULL_OPTIONS_DICTIONARY):\n",
        "        if False:\n",
        f"{_RF}test_the_manifest_allows_null_init_options_only_for_pg_catalog_simple",
    ),
    _r210c(
        176,
        "the declared type accepts empty init options",
        RETRIEVAL_FINGERPRINT,
        '            init_options=Spec("string", nullable=True, pattern="nonempty"),\n',
        '            init_options=Spec("string", nullable=True),\n',
        f"{_RF}test_the_manifest_allows_null_init_options_only_for_pg_catalog_simple",
    ),
    _r210c(
        177,
        "the manifest accepts a NULL collate",
        RETRIEVAL_FINGERPRINT,
        '    collate=STR("nonempty"),\n',
        '    collate=Spec("string", nullable=True),\n',
        f"{_RF}test_null_appears_only_where_12_2_allows_it",
    ),
    _r210c(
        178,
        "the upload action is pinned to a SHA that is not v4.6.2's",
        ".github/workflows/ci.yml",
        # The retrieval upload's own pin (A3 and A9 added two more uploads to ci.yml).
        "        if: always() && matrix.shard == 1\n"
        "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n",
        "        if: always() && matrix.shard == 1\n"
        "        uses: actions/upload-artifact@ea165f8d65b6e75b8a5d1f2a6bd1ed9b6d7f7e0b # v4.6.2\n",
        f"{_RA}test_every_artifact_is_printed_and_uploaded_whatever_the_tests_did",
        f"{_RA}test_the_upload_pin_carries_its_version_comment",
    ),
    _r210c(
        179,
        "an absent Docker variant is recorded as an empty string",
        RETRIEVAL_FINGERPRINT,
        "        variant = None\n",
        '        variant = ""\n',
        f"{_RF}test_an_absent_variant_is_a_typed_null_and_a_named_one_is_kept",
    ),
    _r210c(
        180,
        "a present empty Docker variant is accepted",
        RETRIEVAL_FINGERPRINT,
        "    elif not isinstance(variant, str) or not variant:\n",
        "    elif not isinstance(variant, str):\n",
        f"{_RF}test_a_present_variant_that_is_not_a_nonempty_string_refuses",
    ),
    _r210c(
        181,
        "a present Docker variant that is not a string is accepted",
        RETRIEVAL_FINGERPRINT,
        "    elif not isinstance(variant, str) or not variant:\n",
        "    elif not variant:\n",
        f"{_RF}test_a_present_variant_that_is_not_a_nonempty_string_refuses",
    ),
    _r210c(
        182,
        "the declared type accepts an empty variant",
        RETRIEVAL_FINGERPRINT,
        '        variant=Spec("string", nullable=True, pattern="nonempty"),\n',
        '        variant=Spec("string", nullable=True),\n',
        f"{_RF}test_the_manifest_holds_the_variant_to_null_or_a_nonempty_string",
    ),
    _r210c(
        183,
        "the declared type refuses the absent variant's null",
        RETRIEVAL_FINGERPRINT,
        '        variant=Spec("string", nullable=True, pattern="nonempty"),\n',
        '        variant=STR("nonempty"),\n',
        f"{_RF}test_the_manifest_accepts_a_null_or_a_named_variant",
    ),
    _r210c(
        184,
        "an empty template lexize is accepted",
        RETRIEVAL_FINGERPRINT,
        '            lexize=STR("nonempty"),\n',
        "            lexize=STR(),\n",
        f"{_RF}test_an_empty_template_lexize_refuses",
        f"{_RA}test_an_empty_lexize_or_token_description_from_the_server_refuses",
    ),
    _r210c(
        185,
        "an empty token-type description is accepted",
        RETRIEVAL_FINGERPRINT,
        '        OBJ(id=INT(), alias=STR("nonempty"), description=STR("nonempty")), ordered=True\n',
        '        OBJ(id=INT(), alias=STR("nonempty"), description=STR()), ordered=True\n',
        f"{_RF}test_an_empty_token_type_description_refuses",
        f"{_RA}test_an_empty_lexize_or_token_description_from_the_server_refuses",
    ),
    _r210c(
        186,
        "a package __init__ the harness loads is not fingerprinted",
        RETRIEVAL_FINGERPRINT,
        '    "backend/app/schemas/__init__.py",\n',
        "",
        f"{_RF}test_the_source_inventory_is_exactly_12_3s",
        f"{_RF}test_the_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        187,
        "a harness module is not fingerprinted",
        RETRIEVAL_FINGERPRINT,
        '    "tests/evaluation/retrieval_numerics.py",\n',
        "",
        f"{_RF}test_the_source_inventory_is_exactly_12_3s",
        f"{_RF}test_the_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        188,
        "the exclusion names models/base.py, which does not exist",
        RETRIEVAL_FINGERPRINT,
        '    "backend/app/db/base.py": (\n',
        '    "backend/app/models/base.py": (\n',
        f"{_RF}test_the_exclusions_are_exactly_12_3s_each_with_a_reason",
        f"{_RF}test_every_excluded_source_exists_in_this_tree",
        f"{_RF}test_the_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        189,
        "an excluded source may be missing at the measured commit",
        RETRIEVAL_FINGERPRINT,
        "    if gone:\n",
        "    if False:\n",
        f"{_RF}test_an_excluded_source_missing_at_the_commit_refuses",
    ),
    _r210c(
        190,
        "an untracked file is accepted",
        RETRIEVAL_FINGERPRINT,
        "    if strays:\n",
        "    if False:\n",
        f"{_RF}test_an_untracked_conftest_refuses",
        f"{_RF}test_an_untracked_file_of_any_kind_refuses",
        f"{_RA}test_an_untracked_file_refuses_the_measurement",
    ),
    _r210c(
        191,
        "an ignored file Python could execute is accepted",
        RETRIEVAL_FINGERPRINT,
        "    if executable:\n",
        "    if False:\n",
        f"{_RF}test_an_ignored_file_python_could_execute_refuses",
    ),
    _r210c(
        192,
        "an ignored directory's files are never looked at",
        RETRIEVAL_FINGERPRINT,
        '                for found in (repository / entry).rglob("*")\n',
        "                for found in ()\n",
        f"{_RF}test_an_ignored_file_python_could_execute_refuses",
    ),
    _r210c(
        193,
        "an ignored node_modules refuses the measurement",
        RETRIEVAL_FINGERPRINT,
        (
            '    {".git", ".venv", "venv", "__pycache__", "node_modules", '
            '".mypy_cache", ".pytest_cache",\n'
        ),
        '    {".git", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache",\n',
        f"{_RF}test_ignored_caches_environments_and_inert_files_pass",
    ),
    _r210c(
        194,
        "the measurement never looks for strays",
        RETRIEVAL_ARTIFACTS,
        "    if require_no_strays:\n",
        "    if False:\n",
        f"{_RA}test_an_untracked_file_refuses_the_measurement",
    ),
    _r210c(
        195,
        "a module outside the inventory goes unreported",
        RETRIEVAL_FINGERPRINT,
        (
            "        {path for path in paths if path not in SOURCE_FILES and path not in "
            "EXCLUDED_SOURCES}\n"
        ),
        "        {path for path in paths if False}\n",
        f"{_RF}test_a_new_unlisted_repository_module_is_reported",
    ),
    _r210c(
        196,
        "a package __init__ is looked up as <package>.__init__",
        RETRIEVAL_FINGERPRINT,
        '    return name.removesuffix(".__init__")  # a package is imported by its own name\n',
        "    return name\n",
        f"{_RF}test_module_names_follow_the_import_roots",
    ),
    _r210c(
        197,
        "a relative output directory is accepted",
        RETRIEVAL_ARTIFACTS,
        "    if not path.is_absolute():\n",
        "    if False:\n",
        f"{_RA}test_a_relative_output_directory_refuses",
    ),
    _r210c(
        198,
        "an output directory inside the repository is accepted",
        RETRIEVAL_ARTIFACTS,
        "        if resolved.is_relative_to(root):\n",
        "        if False:\n",
        f"{_RA}test_an_output_directory_inside_the_repository_refuses",
        f"{_RA}test_a_symlink_that_resolves_inside_the_repository_refuses",
        f"{_RA}test_a_measurement_into_the_repository_refuses_and_writes_nothing",
    ),
    _r210c(
        199,
        "a symlink into the repository is not followed",
        RETRIEVAL_ARTIFACTS,
        "    resolved = path.resolve()\n",
        "    resolved = path.absolute()\n",
        f"{_RA}test_a_symlink_that_resolves_inside_the_repository_refuses",
    ),
    _r210c(
        200,
        "run_measurement writes wherever it is told",
        RETRIEVAL_ARTIFACTS,
        "    require_output_directory(out_dir, repository)\n",
        "    pass\n",
        f"{_RA}test_a_measurement_into_the_repository_refuses_and_writes_nothing",
    ),
    _r210c(
        201,
        "the workflow variable's directory is not checked",
        RETRIEVAL_ARTIFACTS,
        "    return require_output_directory(Path(value), repository)\n",
        "    return Path(value)\n",
        f"{_RA}test_a_relative_output_directory_refuses",
        f"{_RA}test_an_output_directory_inside_the_repository_refuses",
    ),
    _r210c(
        202,
        "a run writes beside stale or partial files",
        RETRIEVAL_ARTIFACTS,
        (
            "    stale = sorted(entry.name for entry in directory.iterdir()"
            " if entry.name != DOCKER_FILE)\n"
        ),
        "    stale = [name for name in OUTPUTS if (directory / name).exists()]\n",
        f"{_RA}test_a_directory_holding_anything_but_docker_json_refuses_before_writing",
    ),
    _r210c(
        203,
        "a refusal is reported only after the missing report",
        RETRIEVAL_ARTIFACTS,
        "    if REFUSAL_FILE in names:\n",
        "    if REFUSAL_FILE in names and SUCCESS_SET <= names:\n",
        f"{_RA}test_a_refused_run_has_nothing_to_pin",
        f"{_RA}test_a_real_refusal_leaves_exactly_the_refusal_set",
    ),
    _r210c(
        204,
        "a refused run may hold other files",
        RETRIEVAL_ARTIFACTS,
        "        if names != REFUSAL_SET:\n",
        "        if False:\n",
        f"{_RA}test_a_refused_run_holds_exactly_docker_json_and_refusal_json",
    ),
    _r210c(
        205,
        "extra, stale or partial files pass verification",
        RETRIEVAL_ARTIFACTS,
        "    if extra:\n",
        "    if False:\n",
        f"{_RA}test_a_success_directory_holds_exactly_its_four_files",
    ),
    _r210c(
        206,
        "an artifact that is not a regular file passes",
        RETRIEVAL_ARTIFACTS,
        "    if irregular:\n",
        "    if False:\n",
        f"{_RA}test_an_artifact_that_is_not_a_regular_file_fails",
    ),
    _r210c(
        207,
        "the environment record's digest is not checked against the job log",
        RETRIEVAL_ARTIFACTS,
        "    if environment_log_digest != digest:\n",
        "    if False:\n",
        f"{_RA}test_a_wrong_or_missing_environment_log_digest_fails",
        f"{_RA}test_a_tampered_environment_record_fails_before_its_tree_is_trusted",
    ),
    _r210c(
        208,
        "a missing environment digest is not refused",
        RETRIEVAL_ARTIFACTS,
        "    if not _SHA256_HEX.fullmatch(environment_log_digest):\n",
        "    if False:\n",
        f"{_RA}test_a_wrong_or_missing_environment_log_digest_fails",
    ),
    _r210c(
        209,
        "the tree id of an unproven environment record is trusted",
        RETRIEVAL_ARTIFACTS,
        "    if untrusted:\n",
        "    if False:\n",
        f"{_RA}test_a_tampered_environment_record_fails_before_its_tree_is_trusted",
    ),
    _r210c(
        210,
        "a malformed tree id is compared as if it were one",
        RETRIEVAL_ARTIFACTS,
        "    if not isinstance(tree, str) or not _TREE_ID.fullmatch(tree):\n",
        "    if not isinstance(tree, str):\n",
        f"{_RA}test_an_environment_record_without_a_tree_id_fails",
    ),
    _r210c(
        211,
        "the environment record carries no tree id",
        RETRIEVAL_FINGERPRINT,
        '        "tree": tree,\n',
        "",
        f"{_RF}test_the_environment_record_lists_what_it_cannot_read_and_is_canonical",
        f"{_RA}test_the_environment_record_is_separate_and_never_in_the_fingerprint",
    ),
    _r210c(
        212,
        "the measurement records no tree id",
        RETRIEVAL_ARTIFACTS,
        "            tree=tree,\n",
        "",
        f"{_RA}test_the_environment_record_is_separate_and_never_in_the_fingerprint",
    ),
    _r210c(
        213,
        "the pinned environment record may have its line endings rewritten",
        ".gitattributes",
        "tests/evaluation/retrieval_report_v2.environment.json -text\n",
        "",
        f"{_RA}test_both_pinned_files_are_marked_minus_text_in_gitattributes",
    ),
    _r210c(
        214,
        "the environment record is pinned elsewhere",
        RETRIEVAL_ARTIFACTS,
        'PINNED_ENVIRONMENT: Final = "tests/evaluation/retrieval_report_v2.environment.json"\n',
        'PINNED_ENVIRONMENT: Final = "tests/evaluation/retrieval_report_v2.env.json"\n',
        f"{_RA}test_the_pinned_paths_are_exact",
    ),
    _r210c(
        215,
        "the environment digest may be left out of the command line",
        RETRIEVAL_ARTIFACTS,
        "        required=True,\n",
        '        default="",\n',
        f"{_RA}test_the_command_line_reports_and_exits",
    ),
    _r210c(
        216,
        "a missing get_db override is not refused",
        RETRIEVAL_ARTIFACTS,
        "    if override is None:\n",
        "    if False:\n",
        f"{_C4R}test_a_missing_get_db_override_refuses",
    ),
    _r210c(
        217,
        "the override and fetch may use different engines",
        RETRIEVAL_ARTIFACTS,
        "    if bind is not engine:\n",
        "    if False:\n",
        f"{_C4R}test_an_override_bound_to_another_engine_refuses",
    ),
    _r210c(
        218,
        "a fetch bound to no engine is accepted",
        RETRIEVAL_ARTIFACTS,
        "    if not isinstance(engine, Engine):\n",
        "    if False:\n",
        f"{_C4R}test_a_fetch_without_an_engine_refuses",
    ),
    _r210c(
        219,
        "the production session factory stays usable while measuring",
        RETRIEVAL_ARTIFACTS,
        '    setattr(deps, "get_session_factory", forbidden)  # noqa: B010 - a module attribute\n',
        "    pass\n",
        f"{_C4R}test_the_production_session_factory_refuses_while_measuring",
    ),
    _r210c(
        220,
        "the production session factory is not restored afterwards",
        RETRIEVAL_ARTIFACTS,
        '        setattr(deps, "get_session_factory", original)  # noqa: B010\n',
        "        pass\n",
        f"{_C4R}test_the_production_session_factory_refuses_while_measuring",
    ),
    _r210c(
        221,
        "an unexpected HTTP status passes",
        RETRIEVAL_ARTIFACTS,
        "    if isinstance(status, bool) or status != expected_status:\n",
        "    if False:\n",
        f"{_C4R}test_an_unexpected_status_refuses",
        f"{_C4R}test_a_failed_search_response_stops_the_measurement",
        f"{_C4R}test_a_failed_ingest_response_stops_the_measurement",
    ),
    _r210c(
        222,
        "a body that is not a JSON object passes",
        RETRIEVAL_ARTIFACTS,
        "    if not isinstance(body, dict):\n",
        "    if False:\n",
        f"{_C4R}test_a_body_that_is_not_a_json_object_refuses",
    ),
    _r210c(
        223,
        "two harness hotels may resolve to one row",
        RETRIEVAL_PROBES,
        "    if len(out) != len(HOTEL_ROLES):\n",
        "    if False:\n",
        f"{_C4R}test_hotel_ids_refuse_anything_but_two_distinct_rows",
    ),
    _r210c(
        224,
        "the hotel mapping takes any set of roles",
        RETRIEVAL_PROBES,
        "    if sorted(public_ids) != sorted(HOTEL_ROLES):\n",
        "    if False:\n",
        f"{_C4R}test_hotel_ids_refuse_anything_but_two_distinct_rows",
    ),
    _r210c(
        225,
        "an excluded model gains a relationship to the knowledge documents",
        "backend/app/models/hotel.py",
        (
            "    daily_metrics: Mapped[list[DailyHotelMet"
            'ric]] = relationship(back_populates="hotel")\n'
        ),
        (
            "    daily_metrics: Mapped[list[DailyHotelMet"
            'ric]] = relationship(back_populates="hotel")\n'
            "    documents: Mapped[list[HotelDocument]] = relationship(viewonly=True)\n"
        ),
        f"{_C4R}test_the_knowledge_models_have_no_relationships_and_none_point_at_them",
    ),
    _r210c(
        226,
        "an excluded schema reads the environment",
        "backend/app/schemas/meta.py",
        "from pydantic import BaseModel, ConfigDict, Field\n",
        (
            "import os\n"
            "\n"
            "from pydantic import BaseModel, ConfigDict, Field\n"
            "\n"
            'PREFIX = os.environ.get("META_PREFIX", "")\n'
        ),
        f"{_C4R}test_the_audited_exclusions_register_no_listeners_read_no_environment_import_nothing",
    ),
    _r210c(
        227,
        "an excluded model imports SQLAlchemy's event system",
        "backend/app/models/room.py",
        "from sqlalchemy.orm import Mapped, mapped_column, relationship\n",
        (
            "from sqlalchemy import event  # noqa: F401\n"
            "from sqlalchemy.orm import Mapped, mapped_column, relationship\n"
        ),
        f"{_C4R}test_the_audited_exclusions_register_no_listeners_read_no_environment_import_nothing",
    ),
    _r210c(
        228,
        "an excluded module imports dynamically",
        "backend/app/core/request_id.py",
        "import re\n",
        "import importlib  # noqa: F401\nimport re\n",
        f"{_C4R}test_the_audited_exclusions_register_no_listeners_read_no_environment_import_nothing",
    ),
    _r210c(
        229,
        "a service reaches the production session factory directly",
        "backend/app/services/knowledge.py",
        "from app.knowledge.chunking import checksum, chunk_text\n",
        (
            "from app.db.session import get_session_factory  # noqa: F401\n"
            "from app.knowledge.chunking import checksum, chunk_text\n"
        ),
        f"{_C4R}test_the_production_engine_is_reached_only_through_get_db_and_the_jobs",
    ),
    _r210c(
        230,
        "the integration conftest no longer overrides get_db",
        "tests/integration/conftest.py",
        "    app.dependency_overrides[get_db] = override_get_db\n",
        "    pass\n",
        f"{_C4R}test_the_conftest_app_reads_through_the_conftest_engine",
    ),
    _r210c(
        231,
        "scope leakage never fails the gate",
        RETRIEVAL_ARTIFACTS,
        "    if count != 0 or leaking:\n",
        "    if False:\n",
        f"{_C4R}test_scope_leakage_fails_the_gate_from_the_count_or_any_query_row",
    ),
    _r210c(
        232,
        "a query row that leaks passes when the overall count is 0",
        RETRIEVAL_ARTIFACTS,
        "    if count != 0 or leaking:\n",
        "    if count != 0:\n",
        f"{_C4R}test_scope_leakage_fails_the_gate_from_the_count_or_any_query_row",
    ),
    _r210c(
        233,
        "a baseline with no pinned report passes the gate",
        RETRIEVAL_ARTIFACTS,
        "    if pinned is None:\n",
        ("    if pinned is None:\n        return []\n    if False:\n"),
        f"{_C4R}test_with_no_pinned_report_the_baseline_fails_the_gate",
    ),
    _r210c(
        234,
        "a pinned report that is not a valid report is trusted",
        RETRIEVAL_ARTIFACTS,
        ("    found = report_problems(pinned_report)\n    if found:\n"),
        ("    found = report_problems(pinned_report)\n    if False:\n"),
        f"{_C4R}test_a_pinned_report_that_is_not_a_valid_report_fails",
    ),
    _r210c(
        235,
        "the in-memory report is compared with the read-back pin",
        RETRIEVAL_ARTIFACTS,
        "    change = fp.compare(pinned_report, canon.loads(measured_bytes))\n",
        "    change = fp.compare(pinned_report, report)\n",
        f"{_C4R}test_a_report_equal_to_its_pin_passes_both_gates",
    ),
    _r210c(
        236,
        "a changed fingerprint or result is not reported",
        RETRIEVAL_ARTIFACTS,
        "    if change is not None:\n",
        "    if False:\n",
        f"{_C4R}test_a_report_that_differs_from_its_pin_fails_and_says_how",
    ),
    _r210c(
        237,
        "a report that differs only byte for byte passes",
        RETRIEVAL_ARTIFACTS,
        "    elif measured_bytes != pinned:\n",
        "    elif False:\n",
        f"{_C4R}test_a_report_that_differs_from_its_pin_fails_and_says_how",
    ),
    _r210c(
        238,
        "the pinned report is never read",
        RETRIEVAL_ARTIFACTS,
        "    return path.read_bytes() if path.is_file() else None\n",
        "    return None\n",
        f"{_C4R}test_the_pinned_report_is_read_from_its_pinned_path",
    ),
    _r210c(
        239,
        "the C.4 test ignores the hard gates",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        "    problems = ra.gate_problems(report, ra.pinned_report_bytes())\n",
        "    problems: list[str] = []\n",
        f"{_C4R}test_the_c4_test_applies_both_hard_gates_to_what_it_measured",
    ),
    _r210c(
        240,
        "the C.4 measurement may fall back to the production session factory",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        ("    with ra.production_sessions_forbidden():\n        report = ra.run_measurement(\n"),
        ("    if True:\n        report = ra.run_measurement(\n"),
        f"{_C4R}test_the_c4_test_is_wired_to_the_conftest_engine_with_no_fallback",
    ),
    _r210c(
        241,
        "the C.4 measurement runs without checking its wiring",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        (
            "    ra.require_measurement_wiring(app, fetch)\n"
            "    live = LiveHarness(TestClient(app), fetch)\n"
            "    with ra.production_sessions_forbidden():\n"
            "        report = ra.run_measurement(\n"
        ),
        (
            "    live = LiveHarness(TestClient(app), fetch)\n"
            "    with ra.production_sessions_forbidden():\n"
            "        report = ra.run_measurement(\n"
        ),
        f"{_C4R}test_the_c4_test_is_wired_to_the_conftest_engine_with_no_fallback",
    ),
    _r210c(
        242,
        "C.4's hotel ownership does not come from SQL",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        (
            "            hotels=rp.hotel_ids(self._fetch, se"
            "lf.hotels), documents=documents, chunks=chunks\n"
        ),
        "            hotels={}, documents=documents, chunks=chunks\n",
        f"{_C4R}test_the_c4_test_maps_hotels_by_sql_only",
    ),
    _r210c(
        243,
        "the search status is not a literal",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        ('            200,\n            "search",\n'),
        ('            int("200"),\n            "search",\n'),
        f"{_C4R}test_every_c4_request_has_an_explicit_status",
    ),
    _r210c(
        244,
        "the withdrawal response is not checked",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        (
            "                ra.checked_json(\n"
            "                    self._client.post(\n"
            '                        f"/api/v1/hotels/{self.hotels[document.hotel]}/documents/"\n'
        ),
        (
            "                (\n"
            "                    self._client.post(\n"
            '                        f"/api/v1/hotels/{self.hotels[document.hotel]}/documents/"\n'
        ),
        f"{_C4R}test_every_c4_request_has_an_explicit_status",
    ),
    _r210c(
        245,
        "C.4 is skipped in CI too when its directory is missing",
        "tests/integration/test_knowledge_retrieval_v2_eval.py",
        '    if os.environ.get(ra.OUT_VARIABLE) is None and os.environ.get("CI") != "true":\n',
        "    if os.environ.get(ra.OUT_VARIABLE) is None:\n",
        f"{_C4R}test_in_ci_a_missing_directory_refuses_and_is_never_skipped",
    ),
    _r210c(
        246,
        "the route table that dispatches the measured requests is not fingerprinted",
        RETRIEVAL_FINGERPRINT,
        ('    "backend/app/api/v1/router.py",\n    "backend/app/api/v1/endpoints/knowledge.py",\n'),
        '    "backend/app/api/v1/endpoints/knowledge.py",\n',
        f"{_C4R}test_the_application_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        247,
        "an application file is neither fingerprinted nor excluded",
        RETRIEVAL_FINGERPRINT,
        ('            "request_id",\n            "security_headers",\n'),
        '            "security_headers",\n',
        f"{_C4R}test_the_application_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        248,
        "the application closure leaves out the C.4 test",
        "tests/evaluation/test_retrieval_c4_requirements.py",
        ("import tests.integration.test_knowledge_retrieval_v2_eval\nroot = "),
        "root = ",
        f"{_C4R}test_the_application_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        249,
        "the application closure exempts the application like a virtual environment",
        "tests/evaluation/test_retrieval_c4_requirements.py",
        (
            '    return [path for path in loaded if not set(path.split("/")) '
            "& fp.EXEMPT_DIRECTORIES]\n"
        ),
        (
            '    return [path for path in loaded if not set(path.split("/")) '
            '& (fp.EXEMPT_DIRECTORIES | {"backend"})]\n'
        ),
        f"{_C4R}test_the_application_import_closure_is_fingerprinted_or_excluded_by_reason",
    ),
    _r210c(
        250,
        "a search the snapshot does not hold is answered with no results",
        COPILOT_SNAPSHOT,
        "        if chunks is None:\n",
        ("        if chunks is None:\n            chunks = ()\n        if False:\n"),
        f"{_C5}test_a_search_the_snapshot_does_not_hold_refuses_and_is_recorded",
    ),
    _r210c(
        251,
        "the snapshot is keyed by the query alone",
        COPILOT_SNAPSHOT,
        "        chunks = self.snapshot.searches.get((query, limit))\n",
        (
            "        chunks = next((c for (q, _), c in self."
            "snapshot.searches.items() if q == query), None)\n"
        ),
        f"{_C5}test_the_limit_is_part_of_the_key",
    ),
    _r210c(
        252,
        "the snapshot serves another hotel",
        COPILOT_SNAPSHOT,
        "        if hotel_public_id != EVAL_HOTEL:\n",
        "        if False:\n",
        f"{_C5}test_another_hotel_refuses_and_is_recorded",
    ),
    _r210c(
        253,
        "a snapshot miss does not refuse the run",
        KNOWLEDGE_HARNESS,
        "        if knowledge is not None and knowledge.misses:\n",
        "        if False:\n",
        f"{_C5}test_a_snapshot_miss_refuses_the_run",
    ),
    _r210c(
        254,
        "the snapshot becomes the default document search",
        KNOWLEDGE_HARNESS,
        ("    knowledge_diagnostics: bool = False,\n    knowledge_source: str = FIXTURE,\n"),
        ("    knowledge_diagnostics: bool = False,\n    knowledge_source: str = SNAPSHOT,\n"),
        f"{_C5}test_the_stand_in_stays_the_default",
    ),
    _r210c(
        255,
        "a snapshot run's report is not labelled",
        KNOWLEDGE_HARNESS,
        ('    if snapshot is not None:\n        report["knowledge_source"] = {\n'),
        ('    if False:\n        report["knowledge_source"] = {\n'),
        f"{_C5}test_a_snapshot_run_is_labelled_and_says_what_its_search_was",
    ),
    _r210c(
        256,
        "a snapshot run's statement says the stand-in searched",
        KNOWLEDGE_HARNESS,
        (
            "        statement = REFERENCE_STATEMENT if snap"
            "shot is None else SNAPSHOT_REFERENCE_STATEMENT\n"
        ),
        "        statement = REFERENCE_STATEMENT\n",
        f"{_C5}test_a_snapshot_run_is_labelled_and_says_what_its_search_was",
    ),
    _r210c(
        257,
        "a snapshot that leaks is loaded",
        COPILOT_SNAPSHOT,
        "            if item is None or not _in_scope(item):\n",
        "            if item is None:\n",
        f"{_C5}test_a_result_outside_the_evaluated_hotels_active_documents_refuses",
    ),
    _r210c(
        258,
        "a snapshot entry longer than its limit is loaded",
        COPILOT_SNAPSHOT,
        '        if len(entry["results"]) > key[1]:\n',
        "        if False:\n",
        f"{_C5}test_more_results_than_the_limit_refuse",
    ),
    _r210c(
        259,
        "a served hash that is not the fixture chunk is loaded",
        COPILOT_SNAPSHOT,
        '            if row["served_sha256"] != identity:\n',
        "            if False:\n",
        f"{_C5}test_a_served_hash_that_is_not_the_fixture_chunk_refuses",
    ),
    _r210c(
        260,
        "a snapshot that does not hold exactly the copilot's searches is loaded",
        COPILOT_SNAPSHOT,
        "    if sorted(searches) != list(copilot_searches()):\n",
        "    if False:\n",
        f"{_C5}test_a_missing_or_an_extra_search_refuses",
    ),
    _r210c(
        261,
        "the snapshot is read without its pinned digest",
        COPILOT_SNAPSHOT,
        "    if actual != SNAPSHOT_SHA256:\n",
        "    if False:\n",
        f"{_C5}test_the_snapshot_is_pinned_by_its_bytes",
    ),
    _r210c(
        262,
        "a leaking live result can be written as the snapshot",
        COPILOT_SNAPSHOT,
        "            if served is None or not _in_scope(served):\n",
        "            if served is None:\n",
        f"{_C5}test_building_refuses_a_leak_a_long_list_or_other_searches",
    ),
    _r210c(
        263,
        "a copy that is not its fixture chunk is accepted",
        COPILOT_SNAPSHOT,
        (
            "        if copied != (role, chunk.status, chun"
            "k.title, (chunk.text,)) or chunk.ordinal != 0:\n"
        ),
        "        if False:\n",
        f"{_C5}test_a_copy_that_is_not_its_fixture_chunk_refuses",
    ),
    _r210c(
        264,
        "a replayed search's limit is not the tool's",
        COPILOT_SNAPSHOT,
        '    return {_effective(a, REPLAYS_FILE) for a in _search_arguments(replays["cases"])}\n',
        (
            '    return {(str(a["query"]), int(a.get("limit", 6'
            '))) for a in _search_arguments(replays["cases"])}\n'
        ),
        f"{_C5}test_a_replay_without_a_limit_gets_the_tools_default",
    ),
    _r210c(
        265,
        "the snapshot may be regenerated in CI",
        COPILOT_SNAPSHOT,
        '    if environ.get("CI") == "true":\n',
        "    if False:\n",
        f"{_C5}test_the_snapshot_is_regenerated_only_on_an_explicit_request_outside_ci",
    ),
    _r210c(
        266,
        "the replays are read without their pinned digest",
        COPILOT_SNAPSHOT,
        "    if actual != REPLAYS_SHA256:\n",
        "    if False:\n",
        f"{_C5}test_replays_that_are_not_the_pinned_file_refuse",
    ),
    Mutation(
        "R2.10C-M267",
        "R2.10C",
        "search drops its language's stemming, which gate 3 must see",
        one(
            "backend/app/repositories/knowledge.py",
            (
                "        tsquery = func.websearch_to_tsquery(ca"
                "st(HotelDocument.language, REGCONFIG), query)\n"
            ),
            '        tsquery = func.websearch_to_tsquery(cast("simple", REGCONFIG), query)\n',
        ),
        (
            "tests/integration/test_copilot_retrieval_snapshot.py::"
            "test_gate_3_the_pinned_snapshot_equals_live_search",
        ),
        needs_database=True,
    ),
    _r210c(
        268,
        "a stand-in verdict that is not the diagnostics row's is reported",
        SNAPSHOT_FAILURE,
        "        if stand_in != recorded:\n",
        "        if False:\n",
        f"{_C6}test_a_stand_in_verdict_that_is_not_the_diagnostics_rows_refuses",
    ),
    _r210c(
        269,
        "a returned search the snapshot does not hold is judged as finding nothing",
        SNAPSHOT_FAILURE,
        "        if chunks is None:\n",
        ("        if chunks is None:\n            chunks = ()\n        if False:\n"),
        f"{_C6}test_a_returned_search_the_snapshot_does_not_hold_refuses",
        f"{_C6}test_a_search_the_model_made_outside_the_snapshot_refuses",
    ),
    _r210c(
        270,
        "a key that is not the search the stand-in answered is looked up",
        SNAPSHOT_FAILURE,
        (
            '        if query != search["query"] or _stand_i'
            'n_titles(query, limit) != search["hit_titles"]:\n'
        ),
        "        if False:\n",
        f"{_C6}test_a_key_that_is_not_the_search_that_ran_refuses",
    ),
    _r210c(
        271,
        "a returned search with refused arguments is not refused",
        SNAPSHOT_FAILURE,
        "        if key is None:\n",
        "        if False:\n",
        f"{_C6}test_a_returned_search_with_arguments_the_tool_refuses_refuses",
    ),
    _r210c(
        272,
        "searches and keys that differ in number are not refused",
        SNAPSHOT_FAILURE,
        "    if len(observed) != len(keys):\n",
        "    if False:\n",
        f"{_C6}test_searches_and_keys_that_do_not_match_in_number_refuse",
    ),
    _r210c(
        273,
        "a search that was not shown is judged as returned",
        SNAPSHOT_FAILURE,
        '                    "outcome": search["outcome"],\n',
        '                    "outcome": "returned",\n',
        f"{_C6}test_a_search_that_was_not_shown_keeps_its_outcome",
    ),
    _r210c(
        274,
        "the snapshot verdict is not judged on the snapshot's text",
        SNAPSHOT_FAILURE,
        "        shown.extend(chunk.text for chunk in chunks)\n",
        "        shown.extend(())\n",
        f"{_C6}test_a_not_found_case_is_judged_on_the_snapshots_text",
    ),
    _r210c(
        275,
        "the snapshot verdict is the stand-in's",
        SNAPSHOT_FAILURE,
        ('                "snapshot": {**judged(case, searches, shown), "searches": searches},\n'),
        (
            '                "snapshot": {**judged(case, observe'
            'd.searches, observed.shown), "searches": searches},\n'
        ),
        f"{_C6}test_the_reference_replays_verdicts",
    ),
    _r210c(
        276,
        "the snapshot verdict is labelled as the stand-in",
        SNAPSHOT_FAILURE,
        '                "source": snapshots.SOURCE_LABEL,\n',
        '                "source": STAND_IN_SOURCE,\n',
        f"{_C6}test_the_block_is_labelled_with_both_sources",
    ),
    _r210c(
        277,
        "the cases where the verdicts differ are the ones where they agree",
        SNAPSHOT_FAILURE,
        (
            '            if row["stand_in"]["retrieval_fail'
            'ure"] != row["snapshot"]["retrieval_failure"]\n'
        ),
        (
            '            if row["stand_in"]["retrieval_fail'
            'ure"] == row["snapshot"]["retrieval_failure"]\n'
        ),
        f"{_C6}test_the_reference_replays_verdicts",
    ),
    _r210c(
        278,
        "a search whose arguments the tool refuses is keyed at the default limit",
        SNAPSHOT_FAILURE,
        "                keys.append(None)\n",
        '                keys.append((str(call.arguments.get("query")), 5))\n',
        f"{_C6}test_search_keys_follow_the_tool_and_the_call_order",
    ),
    _r210c(
        279,
        "sequences that name different cases are not refused",
        SNAPSHOT_FAILURE,
        "    if any(names != ids for names in named):\n",
        "    if False:\n",
        f"{_C6}test_sequences_that_name_different_cases_refuse",
    ),
    _r210c(
        280,
        "the snapshot retrieval-failure block is on by default",
        KNOWLEDGE_HARNESS,
        "    snapshot_retrieval_failure: bool = False,\n",
        "    snapshot_retrieval_failure: bool = True,\n",
        f"{_C6}test_the_block_is_off_by_default_and_adds_nothing_else",
    ),
    _r210c(
        281,
        "the block runs without the diagnostics it sits beside",
        KNOWLEDGE_HARNESS,
        "    if snapshot_retrieval_failure and not knowledge_diagnostics:\n",
        "    if False:\n",
        f"{_C6}test_the_block_needs_the_diagnostics_beside_it",
    ),
    _r210c(
        282,
        "the block runs when the snapshot, not the stand-in, served the run",
        KNOWLEDGE_HARNESS,
        "    if snapshot_retrieval_failure and knowledge_source != FIXTURE:\n",
        "    if False:\n",
        f"{_C6}test_the_block_needs_the_stand_in_to_serve_the_run",
    ),
]


# --- R1.4 / R1.5 (v2.0 roadmap, E2): 429 on every limited route; IANA time zones ----------------

HOTEL_SCHEMA = "backend/app/schemas/hotel.py"
AUTH_ENDPOINTS = "backend/app/api/v1/endpoints/auth.py"
_TZ = "tests/backend/test_hotel_timezone.py::"
_RL = "tests/backend/test_rate_limit_openapi.py::"
_UNCHECKED_ZONE = "Annotated[str, Field(min_length=1, max_length=64)]"


def _r14(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R1.4-M{number}", "R1.4", breaks, one(path, old, new), killers)


def _r15(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R1.5-M{number}", "R1.5", breaks, one(path, old, new), killers)


STAGE_R1_4 = [
    _r14(
        1,
        "a rate-limited route stops declaring 429",
        AUTH_ENDPOINTS,
        "    status.HTTP_429_TOO_MANY_REQUESTS: {\n",
        "    status.HTTP_418_IM_A_TEAPOT: {\n",
        f"{_RL}test_every_limited_route_declares_429",
    ),
    _r14(
        2,
        "a route loses its rate limit",
        AUTH_ENDPOINTS,
        "    dependencies=[Depends(change_password_rate_limit)],\n",
        "    dependencies=[],\n",
        f"{_RL}test_the_limiters_reach_the_routes_they_are_meant_to",
    ),
]

STAGE_R1_5 = [
    _r15(
        1,
        "a time zone the IANA database does not define is accepted",
        HOTEL_SCHEMA,
        "    if value not in iana_zone_names():\n",
        "    if False:\n",
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_create[Mars/Olympus]",
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_update[Mars/Olympus]",
    ),
    _r15(
        2,
        "a zone name is matched regardless of case",
        HOTEL_SCHEMA,
        "    if value not in iana_zone_names():\n",
        "    if value.lower() not in {zone.lower() for zone in iana_zone_names()}:\n",
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_create[europe/athens]",
    ),
    _r15(
        3,
        "the create payload's zone is not checked",
        HOTEL_SCHEMA,
        '    timezone: TimezoneField = "UTC"\n',
        f'    timezone: {_UNCHECKED_ZONE} = "UTC"\n',
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_create[Mars/Olympus]",
    ),
    _r15(
        4,
        "the update payload's zone is not checked",
        HOTEL_SCHEMA,
        "    timezone: TimezoneField | None = None\n",
        f"    timezone: {_UNCHECKED_ZONE} | None = None\n",
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_update[Mars/Olympus]",
    ),
    _r15(
        5,
        "only a fixed subset of the IANA database is accepted",
        HOTEL_SCHEMA,
        "    return frozenset(zoneinfo.available_timezones()) - NOT_A_PLACE\n",
        '    return frozenset({"UTC", "Europe/Athens"})\n',
        f"{_TZ}test_every_iana_name_is_accepted",
        f"{_TZ}test_the_check_is_the_installed_iana_database",
    ),
    _r15(
        6,
        "a row stored before R1.5 with an unknown zone no longer reads",
        HOTEL_SCHEMA,
        "    timezone: str\n    currency: str\n",
        "    timezone: TimezoneField\n    currency: str\n",
        f"{_TZ}test_a_row_written_before_r1_5_still_reads",
    ),
    _r15(
        7,
        "a host alias such as Debian's localtime is accepted as a zone",
        HOTEL_SCHEMA,
        "    return frozenset(zoneinfo.available_timezones()) - NOT_A_PLACE\n",
        "    return frozenset(zoneinfo.available_timezones())\n",
        f"{_TZ}test_a_name_the_iana_database_does_not_define_is_refused_on_create[Factory]",
        f"{_TZ}test_a_host_alias_is_refused_even_where_the_host_lists_it",
    ),
]


# --- R6.2 (v2.0 roadmap, E3): every count the README states is computed from the code ---------

README = "README.md"
PRODUCTION_BUILDER = "ml/pipelines/build_production_artifact.py"
_README_COUNTS = "tests/backend/test_readme_counts.py::"


def _r62(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    return Mutation(
        f"R6.2-M{number}", "R6.2", breaks, one(path, old, new), (f"{_README_COUNTS}{killer}",)
    )


STAGE_R6_2 = [
    _r62(
        1,
        "the README's API path count goes stale",
        README,
        "**73 API paths / 109 operations**",
        "**72 API paths / 109 operations**",
        "test_api_paths_and_operations",
    ),
    _r62(
        2,
        "the Swagger row's operation count goes stale",
        README,
        "Swagger UI — 73 paths, 109 operations.",
        "Swagger UI — 73 paths, 108 operations.",
        "test_api_paths_and_operations",
    ),
    _r62(
        3,
        "the README's authenticated-operation count goes stale",
        README,
        "**99 require authentication**",
        "**100 require authentication**",
        "test_operations_that_require_authentication",
    ),
    _r62(
        4,
        "the architecture diagram's table count goes stale",
        README,
        "<br/>31 application tables<br/>",
        "<br/>30 application tables<br/>",
        "test_application_tables",
    ),
    _r62(
        5,
        "the README's model-module count goes stale again",
        README,
        "| Data mapping across 20 model modules |",
        "| Data mapping across 19 model modules |",
        "test_model_modules",
    ),
    _r62(
        6,
        "the README's migration count goes stale",
        README,
        "| 24 linear revisions, head",
        "| 23 linear revisions, head",
        "test_migrations_and_head",
    ),
    _r62(
        7,
        "the README states test-suite sizes again",
        README,
        "> **The backend and frontend suites run in CI on every push.**",
        "> **7984 backend tests and 1346 frontend tests pass in CI.**",
        "test_no_test_suite_size_is_stated",
    ),
    _r62(
        8,
        "the README's approved-value count goes stale",
        README,
        "verified against 22 approved values before",
        "verified against 21 approved values before",
        "test_approved_values_the_production_build_verifies",
    ),
    _r62(
        9,
        "the production build verifies one approved value fewer than the README says",
        PRODUCTION_BUILDER,
        '    checks.equal("artifact format", ARTIFACT_FORMAT, artifact_block.get("format"))\n',
        "",
        "test_approved_values_the_production_build_verifies",
    ),
    _r62(
        10,
        "the README's badge states test-suite sizes again",
        README,
        "![Tests](https://img.shields.io/badge/tests-run%20in%20CI-success)",
        "![Tests](https://img.shields.io/badge/tests-7984%20backend%20%C2%B7%201346%20frontend-success)",
        "test_no_test_suite_size_is_stated",
    ),
]


# --- R0.4a (v2.0 roadmap, E5): the prepared Dependabot configuration covers every manifest -------

DEPENDABOT = ".github/dependabot.yml"
_DB = "tests/backend/test_dependabot_config.py::"


def _r04a(number: int, breaks: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(
        f"R0.4a-M{number}",
        "R0.4a",
        breaks,
        one(DEPENDABOT, old, new),
        tuple(_DB + k for k in killers),
    )


STAGE_R0_4A = [
    _r04a(
        1,
        "the ML requirements are no longer watched (its entry duplicates the backend's)",
        "    directory: /ml\n",
        "    directory: /backend\n",
        "test_every_manifest_in_the_repository_is_covered",
        "test_no_ecosystem_and_directory_is_listed_twice",
    ),
    _r04a(
        2,
        "the npm entry points at a directory with no package.json",
        "  - package-ecosystem: npm\n    directory: /frontend\n",
        "  - package-ecosystem: npm\n    directory: /\n",
        "test_every_entry_points_at_its_ecosystems_manifest",
        "test_every_manifest_in_the_repository_is_covered",
    ),
    _r04a(
        3,
        "an entry is checked daily, not weekly",
        "    directory: /ml\n    schedule:\n      interval: weekly\n",
        "    directory: /ml\n    schedule:\n      interval: daily\n",
        "test_updates_are_weekly_grouped_and_limited",
    ),
    _r04a(
        4,
        "an entry may keep many pull requests open at once",
        "    open-pull-requests-limit: 3\n    groups:\n      actions:\n",
        "    open-pull-requests-limit: 20\n    groups:\n      actions:\n",
        "test_updates_are_weekly_grouped_and_limited",
    ),
    _r04a(
        5,
        "an entry's updates are no longer grouped",
        '    groups:\n      actions:\n        patterns: ["*"]\n',
        "",
        "test_updates_are_weekly_grouped_and_limited",
    ),
    _r04a(
        6,
        "an entry targets a branch other than the default",
        "  - package-ecosystem: github-actions\n    directory: /\n",
        "  - package-ecosystem: github-actions\n    directory: /\n    target-branch: develop\n",
        "test_it_targets_the_default_branch",
    ),
    _r04a(
        7,
        "the workflows' actions are no longer watched",
        "  - package-ecosystem: github-actions\n",
        "  - package-ecosystem: docker-compose\n",
        "test_every_manifest_in_the_repository_is_covered",
        "test_no_ecosystem_and_directory_is_listed_twice",
    ),
    _r04a(
        8,
        "the frontend image is no longer watched (its entry duplicates the backend's)",
        "  - package-ecosystem: docker\n    directory: /frontend\n",
        "  - package-ecosystem: docker\n    directory: /backend\n",
        "test_every_manifest_in_the_repository_is_covered",
        "test_no_ecosystem_and_directory_is_listed_twice",
    ),
]


# --- R4.2 (v2.0 roadmap, E6): the opt-in retention scheduler and the archival command ----------

SCHEDULER = "backend/app/jobs/scheduler.py"
ARCHIVE_COMMAND = "backend/app/jobs/archive_audit_events.py"
SCHEDULER_COMPOSE = "docker-compose.scheduler.yml"
_JS = "tests/backend/test_job_scheduler.py::"
_AJ = "tests/integration/test_audit_archive_job.py::"


def _r42(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R4.2-M{number}", "R4.2", breaks, one(path, old, new), killers)


def _r42_db(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R4.2 mutation whose killers run the archival command against PostgreSQL."""
    return Mutation(
        f"R4.2-M{number}", "R4.2", breaks, one(path, old, new), killers, needs_database=True
    )


STAGE_R4_2 = [
    _r42(
        1,
        "a retention job is dropped from the schedule",
        SCHEDULER,
        '    Job("demand prediction purge", purge_demand_predictions.main),\n',
        "",
        f"{_JS}test_it_schedules_the_three_purges_and_the_archival",
        f"{_JS}test_every_job_module_is_scheduled_or_excluded_by_reason",
    ),
    _r42(
        2,
        "a failed job stops the jobs after it",
        SCHEDULER,
        "        if status != 0:\n            failed.append(job.name)\n",
        "        if status != 0:\n            failed.append(job.name)\n            break\n",
        f"{_JS}test_a_failed_job_does_not_stop_the_others_and_fails_the_run",
    ),
    _r42(
        3,
        "a cycle with a failed job reports success",
        SCHEDULER,
        '            + ", ".join(failed)\n        )\n        return 1\n',
        '            + ", ".join(failed)\n        )\n        return 0\n',
        f"{_JS}test_once_fails_when_a_job_fails",
        f"{_JS}test_a_failed_job_does_not_stop_the_others_and_fails_the_run",
    ),
    _r42(
        4,
        "a job that raises reports its message, which can carry a connection string",
        SCHEDULER,
        '            print(f"{job.name} FAILED ({type(exc).__name__})", file=sys.stderr)\n',
        '            print(f"{job.name} FAILED ({exc})", file=sys.stderr)\n',
        f"{_JS}test_a_job_that_raises_is_reported_by_type_only",
    ),
    _r42(
        5,
        "the interval runs from the end of a cycle, so a slow cycle pushes every later one back",
        SCHEDULER,
        "        sleep(max(0, interval - (time.monotonic() - started)))\n",
        "        sleep(interval + (time.monotonic() - started) + 60)\n",
        f"{_JS}test_the_loop_repeats_on_the_interval_from_each_cycles_start",
    ),
    _r42(
        6,
        "an interval of zero hours, or under a second, is accepted",
        SCHEDULER,
        "    if seconds < 1:\n",
        "    if seconds < 0:\n",
        f"{_JS}test_an_invalid_interval_is_a_usage_error[0]",
        f"{_JS}test_an_invalid_interval_is_a_usage_error[0.0001]",
    ),
    _r42(
        7,
        "a failing cycle stops the schedule",
        SCHEDULER,
        "        run_once(settings, jobs)\n        cycles += 1\n",
        "        if run_once(settings, jobs):\n            return 1\n        cycles += 1\n",
        f"{_JS}test_a_failing_cycle_does_not_stop_the_schedule",
    ),
    _r42(
        8,
        "the scheduler service starts before the schema is migrated",
        SCHEDULER_COMPOSE,
        "      migrate:\n        condition: service_completed_successfully\n",
        "      migrate:\n        condition: service_started\n",
        f"{_JS}test_the_scheduler_waits_for_the_migration",
    ),
    _r42(
        9,
        "the scheduler service publishes a port",
        SCHEDULER_COMPOSE,
        '    command: ["python", "-m", "app.jobs.scheduler"]\n',
        '    command: ["python", "-m", "app.jobs.scheduler"]\n    ports: ["8001:8000"]\n',
        f"{_JS}test_the_scheduler_runs_the_scheduler_and_publishes_nothing",
    ),
    _r42(
        10,
        "the scheduler service runs one cycle and exits",
        SCHEDULER_COMPOSE,
        '    command: ["python", "-m", "app.jobs.scheduler"]\n',
        '    command: ["python", "-m", "app.jobs.scheduler", "--once"]\n',
        f"{_JS}test_the_scheduler_runs_the_scheduler_and_publishes_nothing",
    ),
    _r42_db(
        11,
        "the archival command reports a failure's message, which can carry the connection URL",
        ARCHIVE_COMMAND,
        '            f"audit archival FAILED ({type(exc).__name__}); every committed batch was',
        '            f"audit archival FAILED ({exc}); every committed batch was',
        f"{_AJ}test_it_exits_non_zero_without_leaking_the_connection",
        f"{_AJ}test_an_invalid_setting_is_refused_without_archiving",
    ),
    _r42_db(
        12,
        "the archival command exits 0 when it failed",
        ARCHIVE_COMMAND,
        "            file=sys.stderr,\n        )\n        return 1\n",
        "            file=sys.stderr,\n        )\n        return 0\n",
        f"{_AJ}test_it_exits_non_zero_without_leaking_the_connection",
        f"{_AJ}test_an_invalid_setting_is_refused_without_archiving",
    ),
    _r42_db(
        13,
        "the archival command says complete when the batch ceiling stopped it",
        ARCHIVE_COMMAND,
        '    state = "complete" if result.complete else ',
        '    state = "complete" if True else ',
        f"{_AJ}test_it_says_when_the_batch_ceiling_stopped_it",
    ),
    _r42_db(
        14,
        "the archival command ignores the retention setting",
        ARCHIVE_COMMAND,
        "                result = archive_audit_events(session, settings)\n",
        "                result = archive_audit_events(\n"
        '                    session, settings.model_copy(update={"audit_retention_days": 730})\n'
        "                )\n",
        f"{_AJ}test_it_reads_the_retention_from_the_environment",
    ),
]


# --- R1.3a (v2.0 roadmap, E4): the audited platform-administrator command ---------------------

PLATFORM_ADMIN_COMMAND = "backend/app/jobs/platform_admin.py"
GRANTS_MIGRATION = "database/migrations/versions/20261119_0021_audit_platform_grants.py"
_PA = "tests/integration/test_platform_admin_command.py::"
_PL = "tests/backend/test_platform_admin_layering.py::"


def _r13a(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R1.3a-M{number}", "R1.3a", breaks, one(path, old, new), killers)


def _r13a_db(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R1.3a mutation whose killers run the command or the migration against PostgreSQL."""
    return Mutation(
        f"R1.3a-M{number}", "R1.3a", breaks, one(path, old, new), killers, needs_database=True
    )


STAGE_R1_3A = [
    _r13a_db(
        1,
        "a grant is made without its audit event",
        PLATFORM_ADMIN_COMMAND,
        "    AuditTrail(AuditRepository(session)).record(\n"
        "        AuditAction.PLATFORM_ADMIN_GRANTED,\n",
        "    (lambda *_, **__: None)(\n        AuditAction.PLATFORM_ADMIN_GRANTED,\n",
        f"{_PA}test_a_grant_and_its_audit_event_commit_together",
        f"{_PL}test_it_records_each_change_with_an_enum_member",
    ),
    _r13a_db(
        2,
        "a revocation is made without its audit event",
        PLATFORM_ADMIN_COMMAND,
        "    AuditTrail(AuditRepository(session)).record(\n"
        "        AuditAction.PLATFORM_ADMIN_REVOKED,\n",
        "    (lambda *_, **__: None)(\n        AuditAction.PLATFORM_ADMIN_REVOKED,\n",
        f"{_PA}test_a_revocation_and_its_audit_event_commit_together",
        f"{_PL}test_it_records_each_change_with_an_enum_member",
    ),
    _r13a_db(
        3,
        "a grant is recorded as a revocation",
        PLATFORM_ADMIN_COMMAND,
        "    AuditTrail(AuditRepository(session)).record(\n"
        "        AuditAction.PLATFORM_ADMIN_GRANTED,\n",
        "    AuditTrail(AuditRepository(session)).record(\n"
        "        AuditAction.PLATFORM_ADMIN_REVOKED,\n",
        f"{_PA}test_a_grant_and_its_audit_event_commit_together",
        f"{_PL}test_it_records_each_change_with_an_enum_member",
    ),
    _r13a_db(
        4,
        "the email is matched exactly as typed, not as registration stores it",
        PLATFORM_ADMIN_COMMAND,
        "select(User).where(User.email == email.strip().lower())",
        "select(User).where(User.email == email)",
        f"{_PA}test_the_email_is_matched_as_registration_stores_it",
    ),
    _r13a_db(
        5,
        "an unregistered email reaches the grant instead of being refused",
        PLATFORM_ADMIN_COMMAND,
        "    if user is None:\n",
        "    if user is None and False:\n",
        f"{_PA}test_an_unregistered_email_is_refused_and_nothing_is_created",
    ),
    _r13a_db(
        6,
        "a deactivated account is granted platform administration",
        PLATFORM_ADMIN_COMMAND,
        "    if not user.is_active:\n",
        "    if False:\n",
        f"{_PA}test_a_deactivated_account_is_refused",
    ),
    _r13a_db(
        7,
        "a repeated grant is attempted again instead of changing nothing",
        PLATFORM_ADMIN_COMMAND,
        "    if session.get(PlatformAdmin, user.id) is not None:\n"
        '        return "already a platform administrator; nothing changed"\n',
        "",
        f"{_PA}test_a_repeated_grant_changes_nothing_and_records_nothing",
    ),
    _r13a_db(
        8,
        "revoking from a non-administrator revokes someone else",
        PLATFORM_ADMIN_COMMAND,
        '    if held is None:\n        return "not a platform administrator; nothing changed"\n',
        "    if held is None:\n        held = granted[0]\n",
        f"{_PA}test_revoking_from_a_non_administrator_changes_nothing",
    ),
    _r13a_db(
        9,
        "the last administrator can be revoked without --allow-none",
        PLATFORM_ADMIN_COMMAND,
        "    if len(granted) == 1 and not allow_none:\n",
        "    if False:\n",
        f"{_PA}test_the_last_administrator_is_kept_unless_none_is_intended",
    ),
    _r13a(
        10,
        "the revocation counts the administrators without locking them",
        PLATFORM_ADMIN_COMMAND,
        "select(PlatformAdmin).with_for_update()",
        "select(PlatformAdmin)",
        f"{_PL}test_the_revocation_locks_every_grant_before_counting",
    ),
    _r13a_db(
        11,
        "the output names the account",
        PLATFORM_ADMIN_COMMAND,
        '    return "platform administration granted"\n',
        '    return f"platform administration granted to {user.email}"\n',
        f"{_PA}test_the_output_names_nobody",
    ),
    _r13a_db(
        12,
        "a failure prints the exception, which can carry the connection string",
        PLATFORM_ADMIN_COMMAND,
        '            f"platform administration FAILED ({type(exc).__name__}); nothing changed",\n',
        '            f"platform administration FAILED ({exc}); nothing changed",\n',
        f"{_PA}test_a_failure_changes_nothing_and_leaks_nothing",
        f"{_PL}test_it_prints_nothing_about_the_account",
    ),
    _r13a(
        13,
        "the grant events become hotel-scoped",
        "backend/app/models/enums.py",
        "        AuditAction.PLATFORM_ADMIN_GRANTED.value,\n"
        "        AuditAction.PLATFORM_ADMIN_REVOKED.value,\n",
        "",
        "tests/backend/test_audit_layering.py::"
        "test_the_hotel_scoped_actions_are_the_thirteen_a_property_owns",
        f"{_PL}test_both_actions_are_platform_scoped",
    ),
    _r13a_db(
        14,
        "the migration does not widen the action CHECK, so the database refuses every grant",
        GRANTS_MIGRATION,
        "    op.execute(_check((*_PREVIOUS_ACTIONS, *_ADDED_ACTIONS)))\n",
        "    op.execute(_check(_PREVIOUS_ACTIONS))\n",
        f"{_PA}test_a_grant_and_its_audit_event_commit_together",
        f"{_PA}test_the_head_permits_both_actions_and_the_downgrade_removes_only_them",
    ),
    _r13a_db(
        15,
        "the downgrade keeps the two actions, so it is no downgrade",
        GRANTS_MIGRATION,
        "    op.execute(_check(_PREVIOUS_ACTIONS))\n",
        "    op.execute(_check((*_PREVIOUS_ACTIONS, *_ADDED_ACTIONS)))\n",
        f"{_PA}test_the_head_permits_both_actions_and_the_downgrade_removes_only_them",
        f"{_PA}test_the_downgrade_is_refused_while_a_grant_event_exists",
    ),
]


# --- R3.3 (v2.0 roadmap, E7): If-Match on the three global catalogues ------------------------

CATALOGUE_VERSIONS_MIGRATION = "database/migrations/versions/20261120_0022_catalogue_versions.py"
_CC = "tests/integration/test_catalogue_concurrency.py::"
_CC_STALE = f"{_CC}test_a_stale_version_is_refused_and_nothing_is_written_or_audited"
_CC_WAIT = f"{_CC}test_a_writer_that_commits_while_the_update_waits_is_seen_not_overwritten"
_CC_UI = f"{PLATFORM_UI}::keeps the draft on a stale save, and reloads only when asked"


def _r33(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R3.3-M{number}", "R3.3", breaks, one(path, old, new), killers)


def _r33_db(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R3.3 mutation whose killers need PostgreSQL: the lock, the trigger, the migration."""
    return Mutation(
        f"R3.3-M{number}", "R3.3", breaks, one(path, old, new), killers, needs_database=True
    )


def _r33_ui(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R3.3 mutation of the client, caught by Vitest."""
    return Mutation(
        f"R3.3-M{number}", "R3.3", breaks, one(path, old, new), killers, runner=Runner.VITEST
    )


STAGE_R3_3 = [
    _r33_db(
        1,
        "a stale If-Match on the amenity PATCH is ignored and the write lands",
        "backend/app/services/amenity.py",
        "            amenity = self._repository.lock_for_update(amenity)\n"
        "            require_unchanged(amenity.updated_at, expected_updated_at)\n",
        "            pass\n",
        f"{_CC_STALE}[amenity]",
    ),
    _r33_db(
        2,
        "a stale If-Match on the revenue-category PATCH is ignored and the write lands",
        "backend/app/services/finance.py",
        '        category is still that version."""\n'
        "        category = self._require(code)\n"
        "        if expected_updated_at is not None:\n",
        '        category is still that version."""\n'
        "        category = self._require(code)\n"
        "        if expected_updated_at is not None and False:\n",
        f"{_CC_STALE}[revenue-category]",
    ),
    _r33_db(
        3,
        "a stale If-Match on the expense-category PATCH is ignored and the write lands",
        "backend/app/services/finance.py",
        '``expected_updated_at``, conditionally."""\n'
        "        category = self._require(code)\n"
        "        if expected_updated_at is not None:\n",
        '``expected_updated_at``, conditionally."""\n'
        "        category = self._require(code)\n"
        "        if expected_updated_at is not None and False:\n",
        f"{_CC_STALE}[expense-category]",
    ),
    _r33_db(
        4,
        "the amenity is compared without the row lock, so a concurrent write is overwritten",
        "backend/app/services/amenity.py",
        "            amenity = self._repository.lock_for_update(amenity)\n",
        "",
        f"{_CC_WAIT}[amenity]",
    ),
    _r33_db(
        5,
        "the category lock no longer locks, so a concurrent write is overwritten",
        "backend/app/repositories/finance.py",
        "            select(RevenueCategory)\n"
        "            .where(RevenueCategory.id == category.id)\n"
        "            .with_for_update(key_share=True)\n",
        "            select(RevenueCategory)\n"
        "            .where(RevenueCategory.id == category.id)\n",
        f"{_CC_WAIT}[revenue-category]",
    ),
    _r33_db(
        6,
        "the lock re-read keeps the version first loaded, so a concurrent write is overwritten",
        "backend/app/repositories/amenity.py",
        "            .execution_options(populate_existing=True)\n",
        "",
        f"{_CC_WAIT}[amenity]",
    ),
    _r33_db(
        7,
        "the expense endpoint drops the precondition it parsed",
        "backend/app/api/v1/endpoints/expense_categories.py",
        "    return service.update(code.upper(), payload, expected_updated_at=if_match)\n",
        "    return service.update(code.upper(), payload)\n",
        f"{_CC_STALE}[expense-category]",
    ),
    _r33(
        8,
        "the revenue-category PATCH no longer documents its 412",
        "backend/app/api/v1/endpoints/revenue_categories.py",
        "    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE, **STALE_UPDATE_RESPONSE},\n",
        "    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},\n",
        f"{PRECONDITION_TESTS}::test_exactly_the_conditional_operations_declare_412",
    ),
    _r33(
        9,
        "the amenity response hides the version a client must send back",
        "backend/app/schemas/amenity.py",
        "    #: The value an ``If-Match`` names (R3.3).\n    updated_at: dt.datetime\n",
        "",
        "tests/backend/test_amenity_layering.py::"
        "test_response_is_exactly_the_three_business_columns_and_the_version",
    ),
    _r33_db(
        10,
        "the migration versions the catalogues without the trigger that maintains the version",
        CATALOGUE_VERSIONS_MIGRATION,
        "        op.execute(\n"
        '            f"CREATE TRIGGER trg_{table}_set_updated_at BEFORE UPDATE ON {table} "\n'
        '            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"\n'
        "        )\n",
        "",
        f"{_CC}test_the_trigger_moves_the_version_on_any_write[amenity]",
        "tests/backend/test_migration_integrity.py::test_the_canonical_digest_is_unchanged",
    ),
    _r33_db(
        11,
        "the downgrade leaves the triggers behind",
        CATALOGUE_VERSIONS_MIGRATION,
        '        op.execute(f"DROP TRIGGER trg_{table}_set_updated_at ON {table}")\n',
        "",
        f"{_CC}test_the_downgrade_removes_only_the_versions_and_the_upgrade_fills_existing_rows",
    ),
    _r33_ui(
        12,
        "the catalogue edit is sent without the version it was loaded at",
        "frontend/src/pages/PlatformPage.tsx",
        "                        : catalogue.update(editing.code, payload, editing.updatedAt)\n",
        "                        : catalogue.update(editing.code, payload)\n",
        f"{PLATFORM_UI}::sends a cleared amenity group as null, with the loaded version",
    ),
    _r33_ui(
        13,
        "a revenue category's version is lost on the way into the form",
        "frontend/src/features/platform/useCatalogue.ts",
        "      flag: row.is_room_revenue,\n      updatedAt: row.updated_at,\n",
        "      flag: row.is_room_revenue,\n      updatedAt: '',\n",
        f"{PLATFORM_UI}::sends a retired revenue category as is_active alone",
    ),
    _r33_ui(
        14,
        "a stale catalogue save offers no way to reload",
        "frontend/src/pages/PlatformPage.tsx",
        "                  {writeFailure.canReload === true ? (\n",
        "                  {writeFailure.canReload === false ? (\n",
        _CC_UI,
    ),
    _r33_ui(
        15,
        "a reload leaves the stale draft in the form",
        "frontend/src/pages/PlatformPage.tsx",
        "key={editing === null ? 'create' : `${editing.code}@${editing.updatedAt}`}\n",
        "key={editing === null ? 'create' : editing.code}\n",
        _CC_UI,
    ),
    _r33_ui(
        16,
        "a reload keeps editing the entry as it was first loaded",
        "frontend/src/pages/PlatformPage.tsx",
        "      current === null ? null : (catalogue.rows.find((row) => row.code === current.code)"
        " ?? null),\n",
        "      current,\n",
        _CC_UI,
    ),
]


# --- R1.1 (v2.0 roadmap, E8): the browser's cookie session -----------------------------------

_CS = "tests/integration/test_cookie_sessions.py::"
_CL = "tests/backend/test_cookie_session_layering.py::"
_AUTH_UI = "src/session/auth.test.tsx"


def _r11(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R1.1-M{number}", "R1.1", breaks, one(path, old, new), killers)


def _r11_db(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R1.1 mutation whose killers drive real sessions against PostgreSQL."""
    return Mutation(
        f"R1.1-M{number}", "R1.1", breaks, one(path, old, new), killers, needs_database=True
    )


def _r11_ui(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """An R1.1 mutation of the client, caught by Vitest."""
    return Mutation(
        f"R1.1-M{number}", "R1.1", breaks, one(path, old, new), killers, runner=Runner.VITEST
    )


STAGE_R1_1 = [
    _r11_db(
        1,
        "a cookie-authenticated write goes through without its CSRF token",
        "backend/app/api/deps.py",
        "    if request.method not in SAFE_METHODS and not csrf_matches(\n",
        "    if False and not csrf_matches(\n",
        f"{_CS}test_a_write_without_the_csrf_token_is_refused_and_writes_nothing",
    ),
    _r11(
        2,
        "any CSRF token matches any session",
        "backend/app/core/security.py",
        '    return hmac.compare_digest(presented.encode("utf-8"), '
        "csrf_token(settings, session_id).encode())\n",
        "    return True\n",
        f"{_CL}test_a_csrf_token_matches_only_its_own_session",
    ),
    _r11(
        3,
        "the CSRF token is no longer bound to its session",
        "backend/app/core/security.py",
        '_CSRF_DOMAIN + str(session_id).encode("ascii"), "sha256"',
        '_CSRF_DOMAIN, "sha256"',
        f"{_CL}test_the_csrf_token_is_bound_to_its_session",
    ),
    _r11_db(
        4,
        "a replayed refresh token is honoured instead of ending the session",
        "backend/app/services/session.py",
        "        if row.used_at is not None:\n",
        "        if False:\n",
        f"{_CS}test_a_replayed_refresh_token_ends_the_whole_session",
    ),
    _r11_db(
        5,
        "a refresh no longer consumes its token",
        "backend/app/services/session.py",
        "        row.used_at = now\n",
        "",
        f"{_CS}test_a_replayed_refresh_token_ends_the_whole_session",
    ),
    _r11_db(
        6,
        "an ended session's access tokens keep working until they expire",
        "backend/app/services/auth.py",
        "        if claims.session_id is not None and not self._sessions.family_is_live(\n",
        "        if False and not self._sessions.family_is_live(\n",
        f"{_CS}test_signing_out_ends_the_session_and_clears_the_cookies",
    ),
    _r11_db(
        7,
        "signing out ends nothing on the server",
        "backend/app/services/session.py",
        "        self._sessions.revoke_family(row.family_id, dt.datetime.now(dt.UTC))\n",
        "",
        f"{_CS}test_signing_out_ends_the_session_and_clears_the_cookies",
    ),
    _r11_db(
        8,
        "a password change leaves the account's other sessions alive",
        "backend/app/services/auth.py",
        "            self._sessions.revoke_all_for_user(user.id, changed_at)\n",
        "",
        f"{_CS}test_a_password_change_ends_every_session_and_continues_the_callers",
    ),
    _r11_db(
        9,
        "a deactivated account can still renew its session",
        "backend/app/services/session.py",
        "        if user is None or not user.is_active or row.created_at <= "
        "user.password_changed_at:\n",
        "        if user is None or row.created_at <= user.password_changed_at:\n",
        f"{_CS}test_a_deactivated_account_cannot_refresh",
    ),
    _r11_db(
        10,
        "an expired session can still be renewed",
        "backend/app/services/session.py",
        "        if row.revoked_at is not None or row.expires_at <= now:\n",
        "        if row.revoked_at is not None:\n",
        f"{_CS}test_an_expired_session_cannot_be_refreshed_and_its_access_token_stops",
    ),
    _r11_db(
        11,
        "a renewal is accepted without its CSRF token",
        "backend/app/services/session.py",
        "            raise InvalidTokenError\n"
        "        if not csrf_matches(self._settings, row.family_id, presented_csrf):\n",
        "            raise InvalidTokenError\n        if False:\n",
        f"{_CS}test_a_refresh_without_the_csrf_token_is_refused_and_consumes_nothing",
    ),
    _r11_db(
        12,
        "a bearer token planted in the access cookie authenticates",
        "backend/app/services/auth.py",
        "        if session_id is None:\n",
        "        if False:\n",
        f"{_CS}test_a_bearer_token_in_the_access_cookie_is_refused",
    ),
    _r11(
        13,
        "the access cookie is readable by script",
        "backend/app/api/session_cookies.py",
        "        issued.access_token,\n"
        "        max_age=lifetime,\n"
        '        path="/",\n'
        "        secure=True,\n"
        "        httponly=True,\n",
        "        issued.access_token,\n"
        "        max_age=lifetime,\n"
        '        path="/",\n'
        "        secure=True,\n"
        "        httponly=False,\n",
        f"{_CL}test_the_tokens_are_httponly_and_the_csrf_token_is_not",
    ),
    _r11(
        14,
        "the refresh cookie is sent to every route",
        "backend/app/api/session_cookies.py",
        "        issued.refresh_secret,\n        max_age=lifetime,\n        path=REFRESH_PATH,\n",
        '        issued.refresh_secret,\n        max_age=lifetime,\n        path="/",\n',
        f"{_CL}test_the_refresh_cookie_is_sent_only_to_the_session_routes",
    ),
    _r11(
        15,
        "the OpenAPI document no longer says a cookie write can be refused for CSRF",
        "backend/app/api/openapi.py",
        '                    responses["403"] = _error(CSRF_FORBIDDEN_DESCRIPTION)\n',
        "                    pass\n",
        "tests/backend/test_openapi_authorization.py::"
        "test_a_403_is_claimed_only_where_it_can_be_answered",
    ),
    _r11_ui(
        16,
        "the client sends writes without the CSRF token",
        "frontend/src/services/api/client.ts",
        "        ...(csrf === null ? {} : { [CSRF_HEADER]: csrf }),\n",
        "",
        "src/features/bookings/mutations.test.tsx::carries the token on the mutation itself",
    ),
    _r11_ui(
        17,
        "the client stops sending the session's cookies",
        "frontend/src/services/api/client.ts",
        "      credentials: withoutCookies ? 'omit' : 'include',\n",
        "      credentials: 'omit',\n",
        "src/features/bookings/bookings.test.tsx::carries the session token",
    ),
    _r11_ui(
        18,
        "an expired access cookie signs the user out instead of renewing the session",
        "frontend/src/services/api/client.ts",
        "      if (bridge.getToken() !== null && (await refreshSession())) {\n",
        "      if (false) {\n",
        f"{_AUTH_UI}::renews an expired access cookie once, retries, and keeps the session",
    ),
    _r11_ui(
        19,
        "signing out leaves the session alive on the server",
        "frontend/src/session/AuthProvider.tsx",
        "    authService.logout().catch(() => {})\n",
        "",
        f"{_AUTH_UI}::ends the session on the server too, with its CSRF token",
    ),
    _r11_ui(
        20,
        "a new session's CSRF token is ignored, so the next write is refused",
        "frontend/src/services/api/client.ts",
        "    bridge.adoptToken?.(issued)\n",
        "",
        "src/features/administration/administration.test.tsx::"
        "adopts the CSRF token of the new session, because the old one has ended",
    ),
    _r11(
        21,
        "the session service drops out of the retrieval fingerprint",
        "tests/evaluation/retrieval_fingerprint.py",
        '    "backend/app/services/session.py",\n    "backend/app/api/session_cookies.py",\n)\n',
        '    "backend/app/api/session_cookies.py",\n)\n',
        "tests/evaluation/test_retrieval_fingerprint.py::"
        "test_the_cookie_session_modules_are_fingerprinted_and_not_excluded",
    ),
    _r11(
        22,
        "the cookie session's modules are no longer fingerprinted at all",
        "tests/evaluation/retrieval_fingerprint.py",
        "    *AUTH_SOURCES,\n",
        "",
        "tests/evaluation/test_retrieval_fingerprint.py::"
        "test_the_cookie_session_modules_are_fingerprinted_and_not_excluded",
    ),
]


# --- R0.2 (v2.0 roadmap, E8): Docker Hub pulls through a mirror in CI ------------------------

CI_WORKFLOW = ".github/workflows/ci.yml"
_MIRROR = "tests/backend/test_ci_registry_mirror.py::"


def _r02(number: int, breaks: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(f"R0.2-M{number}", "R0.2", breaks, one(CI_WORKFLOW, old, new), killers)


CAPABILITY_DOCS = "tests/backend/test_capability_and_breakpoint_docs.py"


def capability_docs(name: str, breaks: str, path: str, old: str, new: str, test: str) -> Mutation:
    """An A6 documentation mutation, killed by the capability and breakpoint guards."""
    return Mutation(name, "A6", breaks, one(path, old, new), (f"{CAPABILITY_DOCS}::{test}",))


STAGE_A6 = [
    capability_docs(
        "A6-M1",
        "the README says again that no LLM/RAG/agent capability is implemented",
        "README.md",
        "What is **not** implemented, and not claimed anywhere in this repository:"
        " vector search or\n",
        "What is **not** implemented, and not claimed anywhere in this repository:"
        " any LLM/RAG/agent capability, vector search or\n",
        STALE_ABSENT,
    ),
    capability_docs(
        "A6-M2",
        "the frontend README gives the pre-redesign breakpoints again",
        "frontend/README.md",
        "**Breakpoints.** A media query cannot read `var()`",
        "Breakpoints are `< 768px` (mobile), `>= 768px` (tablet) and `>= 1024px` (desktop).\n\n"
        "**Breakpoints.** A media query cannot read `var()`",
        STALE_ABSENT,
    ),
    capability_docs(
        "A6-M3",
        "the README's tool list drops a registered copilot tool",
        "README.md",
        "`get_revenue_breakdown`, `get_demand_forecast`, `get_forecast_accuracy`,\n",
        "`get_revenue_breakdown`, `get_demand_forecast`,\n",
        "test_the_readme_lists_exactly_the_registered_copilot_tools",
    ),
    capability_docs(
        "A6-M4",
        "the README states the wrong number of copilot tools",
        "README.md",
        "about one hotel through seven read-only tools",
        "about one hotel through six read-only tools",
        "test_the_readme_lists_exactly_the_registered_copilot_tools",
    ),
    capability_docs(
        "A6-M5",
        "the demand-forecast tool stops declaring its write, so the README's one write is false",
        "backend/app/copilot/tools/demand_forecast.py",
        '    side_effect="records_served_prediction",',
        '    side_effect="none",',
        "test_the_readme_s_one_declared_write_is_the_only_tool_with_a_side_effect",
    ),
    capability_docs(
        "A6-M6",
        "the frontend README names a breakpoint no stylesheet uses",
        "frontend/README.md",
        "| below 768px | tighter page padding",
        "| below 700px | tighter page padding",
        "test_every_breakpoint_row_is_a_media_query_the_stylesheets_use",
    ),
    capability_docs(
        "A6-M7",
        "the card switch moves away from 1024px while the README still says 1023px",
        "frontend/src/lib/useIsCompact.ts",
        "export function useIsCompact(maxWidth = 1023): boolean {",
        "export function useIsCompact(maxWidth = 767): boolean {",
        "test_the_card_switch_the_readme_states_is_use_is_compact_s_default",
    ),
    capability_docs(
        "A6-M8",
        "the matcher no longer ignores line wrapping, so a re-wrapped claim would slip through",
        CAPABILITY_DOCS,
        '    return re.sub(r"\\s+", " ", text)',
        "    return text",
        "test_the_matcher_finds_each_claim_rewrapped_across_lines",
    ),
]

FE = "frontend/src/"
A4_GUESTS = "src/features/guests/guests.test.tsx"
A4_AUTH = "src/session/auth.test.tsx"
A4_REVIEWS = "src/features/reviews/reviews.test.tsx"
A4_SHELL = "src/components/layout/AppShell.test.tsx"
A4_BOOKINGS = "src/features/bookings/bookings.test.tsx"
A4_DASHBOARD = "src/features/dashboard/dashboard.test.tsx"


def a11y(name: str, breaks: str, edits: tuple[Edit, ...], killer: str) -> Mutation:
    """An A4 accessibility mutation: killed by the axe check of the page it breaks (Vitest)."""
    return Mutation(name, "A4", breaks, edits, (killer,), runner=Runner.VITEST)


STAGE_A4 = [
    a11y(
        "A4-M1",
        "a form control loses its label: the guest form's first-name label names no control",
        one(
            FE + "features/guests/GuestForm.tsx",
            "          <label className={styles.label} htmlFor={firstId}>\n            First name",
            "          <label className={styles.label}>\n            First name",
        ),
        f"{A4_GUESTS}::the open create form has no axe violations",
    ),
    a11y(
        "A4-M2",
        "the sign-in email field loses its label",
        one(
            FE + "pages/LoginPage.tsx",
            "              <label className={styles.label} htmlFor={emailId}>\n"
            "                Email address",
            "              <label className={styles.label}>\n                Email address",
        ),
        f"{A4_AUTH}::the sign-in page has no axe violations",
    ),
    a11y(
        "A4-M3",
        "the review rating, an image, loses its alternative text",
        one(
            FE + "features/reviews/ReviewCard.tsx",
            "            aria-label={describeReviewRating(review.rating, review.rating_scale)}\n",
            "",
        ),
        f"{A4_REVIEWS}::the summary band and the review list have no axe violations",
    ),
    a11y(
        "A4-M4",
        "the guest table loses its caption, so it is an unnamed table",
        one(
            FE + "features/guests/GuestTable.tsx",
            "        <caption className={styles.caption}>\n"
            "          Guests of this property, ordered by surname then forename.\n"
            "        </caption>\n",
            "",
        ),
        f"{A4_GUESTS}::the guest table has no axe violations",
    ),
    a11y(
        "A4-M5",
        "the icon-only navigation button loses its accessible name",
        one(
            FE + "components/layout/Header.tsx",
            "        aria-label={isSidebarOpen ? 'Close navigation' : 'Open navigation'}\n",
            "",
        ),
        f"{A4_SHELL}::the shell around the real not-found page has no axe violations, landmarks "
        "included",
    ),
    a11y(
        "A4-M6",
        "the shell's main landmark becomes a plain div",
        (
            Edit(
                FE + "components/layout/AppShell.tsx",
                '      <main className={styles.main} id="main-content">',
                '      <div className={styles.main} id="main-content">',
            ),
            Edit(FE + "components/layout/AppShell.tsx", "      </main>", "      </div>"),
        ),
        f"{A4_SHELL}::the shell around the real not-found page has no axe violations, landmarks "
        "included",
    ),
    a11y(
        "A4-M7",
        "booking detail's first section heading skips a level again (h1 -> h3)",
        one(
            FE + "pages/BookingDetailPage.tsx",
            '      <CardHeader level={2} title="Operations" />',
            '      <CardHeader title="Operations" />',
        ),
        f"{A4_BOOKINGS}::the booking detail page has no axe violations",
    ),
    a11y(
        "A4-M8",
        "a page-level state message ignores its level and skips from h1 to h3",
        one(
            FE + "features/dashboard/StateMessage.tsx",
            "  const Heading = level === 2 ? 'h2' : 'h3'",
            "  const Heading = 'h3'",
        ),
        f"{A4_BOOKINGS}::the loading, empty and failure states have no axe violations",
    ),
    a11y(
        "A4-M9",
        "a KPI tile's caption is a paragraph inside the definition list again",
        one(
            FE + "features/dashboard/KpiCard.tsx",
            "        <dd className={styles.caption}>{caption}</dd>",
            "        <p className={styles.caption}>{caption}</p>",
        ),
        f"{A4_DASHBOARD}::the KPI tiles, trend charts and summaries have no axe violations",
    ),
    a11y(
        "A4-M10",
        "the review rating loses role=img, so its aria-label is prohibited again",
        one(FE + "features/reviews/ReviewCard.tsx", '            role="img"\n', ""),
        f"{A4_REVIEWS}::the summary band and the review list have no axe violations",
    ),
]

A7_ROUTER = FE + "router/AppRouter.tsx"
A7_GUARD = "src/router/navigationRoutes.test.tsx"


def nav_route(name: str, breaks: str, old: str, new: str, killer: str) -> Mutation:
    """An A7 router mutation: a navigation area or detail page loses its real route (Vitest)."""
    killers = (f"{A7_GUARD}::{killer}",)
    return Mutation(name, "A7", breaks, one(A7_ROUTER, old, new), killers, runner=Runner.VITEST)


STAGE_A7 = [
    nav_route(
        "A7-M1",
        "the Reviews route is dropped, so its sidebar entry falls through to the not-found page",
        "          { path: ROUTES.reviews, element: onDemand(<ReviewsPage />) },\n",
        "",
        "every sidebar entry reaches its own route, not the not-found fallback",
    ),
    nav_route(
        "A7-M2",
        "the dashboard's index route is dropped",
        "          { index: true, element: <DashboardPage /> },\n",
        "",
        "every sidebar entry reaches its own route, not the not-found fallback",
    ),
    nav_route(
        "A7-M3",
        "the Platform route is declared at a path its sidebar entry does not link to",
        "          { path: ROUTES.platform, element: onDemand(<PlatformPage />) },",
        "          { path: '/platforms', element: onDemand(<PlatformPage />) },",
        "every sidebar entry reaches its own route, not the not-found fallback",
    ),
    nav_route(
        "A7-M4",
        "the room detail route is dropped, so a room's own page is a 404",
        "          { path: ROOM_DETAIL_PATTERN, element: onDemand(<RoomDetailPage />) },\n",
        "",
        "every detail page keeps its own route",
    ),
]

STAGE_R0_2 = [
    _r02(
        1,
        "the runtime job carries on when the mirror did not take effect",
        '            *) echo "::error::the registry mirror is not active"; exit 1 ;;\n'
        "          esac\n\n      - name: Docker and Compose versions\n",
        '            *) echo "  carrying on without it" ;;\n'
        "          esac\n\n      - name: Docker and Compose versions\n",
        f"{_MIRROR}test_it_fails_the_job_unless_the_mirror_took_effect[docker-runtime]",
    ),
    _r02(
        2,
        "the reproducibility job carries on when the mirror did not take effect",
        '            *) echo "::error::the registry mirror is not active"; exit 1 ;;\n'
        "          esac\n\n      - name: Docker version\n",
        '            *) echo "  carrying on without it" ;;\n'
        "          esac\n\n      - name: Docker version\n",
        f"{_MIRROR}test_it_fails_the_job_unless_the_mirror_took_effect[image-reproducibility]",
    ),
]


# --- A2 (completion audit): dependency vulnerability scanning in CI ---------------------------

AUDIT_SCRIPT = "scripts/dependency_audit.py"
#: The scan's own workflow since the A2 trigger correction (it was a job in ci.yml).
AUDIT_WORKFLOW = ".github/workflows/dependency-audit.yml"
_AUDIT = "tests/backend/test_ci_dependency_audit.py::"
_PY = '          "$RUNNER_TEMP/pip-audit/bin/python" scripts/dependency_audit.py'
_FRONTEND_STEP = (
    "      - name: Audit the shipped frontend dependencies\n"
    '        run: \'"$RUNNER_TEMP/pip-audit/bin/python" scripts/dependency_audit.py'
    " npm frontend'\n"
    "\n"
)


def _a2(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(
        f"A2-M{number}", "A2", breaks, one(path, old, new), tuple(_AUDIT + k for k in killers)
    )


STAGE_A2 = [
    _a2(
        1,
        "the scanning steps are removed, so the job installs a scanner and audits nothing",
        AUDIT_WORKFLOW,
        _FRONTEND_STEP + "      - name: Audit the Python locks\n"
        "        # The image's lock, the test environment's lock, the scanner's own and the SBOM\n"
        "        # checker's (A3).\n"
        "        run: |\n"
        f"{_PY} python backend/requirements-lock.txt backend/requirements-dev-lock.txt"
        " scripts/dependency_audit_lock.txt scripts/sbom_lock.txt\n",
        "",
        "test_the_dependency_vulnerability_gate_exists",
    ),
    _a2(
        2,
        "the frontend threshold is lowered to critical, so a high advisory passes",
        AUDIT_SCRIPT,
        'NPM_AUDIT = ("audit", "--omit=dev", "--audit-level=high")',
        'NPM_AUDIT = ("audit", "--omit=dev", "--audit-level=critical")',
        "test_the_frontend_production_dependency_scan_is_present",
    ),
    _a2(
        3,
        "the test environment's lock is left out of the backend scan",
        AUDIT_WORKFLOW,
        " python backend/requirements-lock.txt backend/requirements-dev-lock.txt"
        " scripts/dependency_audit_lock.txt scripts/sbom_lock.txt\n",
        " python backend/requirements-lock.txt scripts/dependency_audit_lock.txt"
        " scripts/sbom_lock.txt\n",
        "test_both_backend_locks_and_the_scanners_own_are_scanned",
    ),
    _a2(
        4,
        "the frontend production dependency scan is removed",
        AUDIT_WORKFLOW,
        _FRONTEND_STEP,
        "",
        "test_the_frontend_production_dependency_scan_is_present",
    ),
    _a2(
        5,
        "a high npm advisory is no longer counted as a finding",
        AUDIT_SCRIPT,
        'FAILING_NPM_SEVERITIES = ("high", "critical")',
        'FAILING_NPM_SEVERITIES = ("critical",)',
        "test_high_severity_findings_fail_the_gate[high]",
    ),
    _a2(
        6,
        "pip-audit is no longer told to require a hash for every lock entry",
        AUDIT_SCRIPT,
        'PIP_AUDIT_FLAGS = ("--require-hashes", "--disable-pip", "--strict",',
        'PIP_AUDIT_FLAGS = ("--disable-pip", "--strict",',
        "test_hash_enforcement_is_active",
    ),
    _a2(
        7,
        "an advisory service outage passes once the retries are spent",
        AUDIT_SCRIPT,
        '    raise AuditUnavailableError(f"{what}: no report after {attempts} attempts")',
        '    return Attempt(0, {"dependencies": []})',
        "test_an_advisory_service_outage_fails_after_every_retry",
    ),
    _a2(
        8,
        "a lock entry the scanner silently skipped is tolerated",
        AUDIT_SCRIPT,
        "    if audited != here:",
        "    if not audited <= here:",
        "test_an_entry_the_scanner_did_not_audit_fails_the_gate",
    ),
    _a2(
        9,
        "the positive control is removed, so a scanner that reports nothing can pass",
        AUDIT_WORKFLOW,
        "      - name: Prove the scanners report a known advisory\n"
        "        run: |\n"
        f"{_PY} expect-python-finding tests/fixtures/dependency_audit/pyjwt-2.13.0.lock"
        " GHSA-ffc3-869f-jxw9\n"
        f"{_PY} expect-npm-finding tests/fixtures/dependency_audit GHSA-35jh-r3h4-6jhm\n"
        "\n",
        "",
        "test_the_positive_controls_run_before_the_real_audits",
    ),
    # The A2 trigger correction: a push to any branch runs the scan.
    _a2(
        10,
        "the scan's push trigger is restricted to main again, so a feature branch is not scanned",
        AUDIT_WORKFLOW,
        "on:\n  push:\n  pull_request:\n",
        "on:\n  push:\n    branches: [main]\n  pull_request:\n",
        "test_a_push_to_any_branch_triggers_the_scan[changed0-feature/sbom]",
        "test_the_push_trigger_carries_no_filter_at_all",
    ),
    _a2(
        11,
        "the push trigger is removed, so only pull requests are scanned",
        AUDIT_WORKFLOW,
        "on:\n  push:\n  pull_request:\n",
        "on:\n  pull_request:\n",
        "test_a_push_to_any_branch_triggers_the_scan[changed0-r2.10c3c-adjudication]",
        "test_it_runs_on_every_push_and_pull_request_and_nothing_skips_it",
    ),
    _a2(
        12,
        "a paths filter is added, so a push that changes only the frontend is not scanned",
        AUDIT_WORKFLOW,
        "on:\n  push:\n  pull_request:\n",
        "on:\n  push:\n    paths: ['backend/**']\n  pull_request:\n",
        "test_a_push_to_any_branch_triggers_the_scan[changed1-feature/sbom]",
        "test_the_push_trigger_carries_no_filter_at_all",
    ),
    _a2(
        13,
        "the job is made conditional on main, so a branch push starts a run that scans nothing",
        AUDIT_WORKFLOW,
        "    runs-on: ubuntu-latest\n    timeout-minutes: 20\n",
        "    runs-on: ubuntu-latest\n    if: github.ref == 'refs/heads/main'\n"
        "    timeout-minutes: 20\n",
        "test_it_runs_on_every_push_and_pull_request_and_nothing_skips_it",
    ),
]


# --- A5 (completion audit): the internal metrics exporter ------------------------------------

_METRICS_CORE = "backend/app/core/metrics.py"
_METRICS_MIDDLEWARE = "backend/app/middleware/metrics.py"
_METRICS_ROUTE = "backend/app/api/routes/metrics.py"
_A5 = "tests/backend/test_metrics_endpoint.py::"


def _a5(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(
        f"A5-M{number}", "A5", breaks, one(path, old, new), tuple(_A5 + k for k in killers)
    )


STAGE_A5 = [
    _a5(
        1,
        "requests are labelled by the requested path, so identifiers become label values",
        _METRICS_MIDDLEWARE,
        '    template = getattr(scope.get("route"), "path_format", None)\n',
        '    template = scope.get("path")\n',
        "test_requests_are_counted_by_route_template_never_by_path",
        "test_every_unknown_path_shares_one_series",
    ),
    _a5(
        2,
        "a request carrying forwarding headers is served the metrics",
        _METRICS_ROUTE,
        "    if any(name in request.headers for name in FORWARDING_HEADERS):\n",
        "    if False and any(name in request.headers for name in FORWARDING_HEADERS):\n",
        "test_a_proxied_request_gets_the_ordinary_404[x-forwarded-for]",
    ),
    _a5(
        3,
        "X-Real-IP, which nginx adds, no longer marks a request as proxied",
        _METRICS_ROUTE,
        '"x-forwarded-proto",\n                      "x-real-ip")  # fmt: skip',
        '"x-forwarded-proto")  # fmt: skip',
        "test_the_headers_nginx_adds_are_all_refused",
    ),
    _a5(
        4,
        "the route is published in the OpenAPI document",
        _METRICS_ROUTE,
        '@router.get("/metrics", include_in_schema=False)',
        '@router.get("/metrics", include_in_schema=True)',
        "test_it_is_not_in_the_openapi_document",
    ),
    _a5(
        5,
        "the histogram's buckets stop being cumulative",
        _METRICS_CORE,
        "            if seconds <= bound:\n                self.buckets[index] += 1\n",
        "            if seconds <= bound:\n                self.buckets[index] += 1\n"
        "                break\n",
        "test_the_latency_histogram_is_cumulative_and_agrees_with_the_counter",
    ),
    _a5(
        6,
        "an invented HTTP method mints a series of its own",
        _METRICS_CORE,
        "    return upper if upper in METHODS else OTHER_METHOD\n",
        "    return upper\n",
        "test_an_invented_method_cannot_mint_a_series",
    ),
    _a5(
        7,
        "an exception that escapes the application is counted as a success",
        _METRICS_MIDDLEWARE,
        "        status = 500\n",
        "        status = 200\n",
        "test_an_exception_is_counted_as_the_500_it_becomes",
    ),
    _a5(
        8,
        "the middleware is not installed, so nothing is ever counted",
        "backend/app/main.py",
        "    app.add_middleware(RequestMetricsMiddleware, metrics=app.state.metrics)\n",
        "",
        "test_the_first_scrape_sees_no_request_but_its_own_is_counted_by_the_next",
        "test_requests_are_counted_by_route_template_never_by_path",
    ),
    _a5(
        9,
        "the response is no longer the Prometheus text format",
        _METRICS_CORE,
        'CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"',
        'CONTENT_TYPE = "application/json"',
        "test_the_endpoint_serves_the_prometheus_text_format",
    ),
    _a5(
        10,
        "label values are written unescaped, so a quote breaks the exposition",
        _METRICS_CORE,
        '    return value.replace("\\\\", "\\\\\\\\")'
        '.replace(\'"\', \'\\\\"\').replace("\\n", "\\\\n")\n',
        "    return value\n",
        "test_label_values_are_escaped",
    ),
    _a5(
        11,
        "an included router's prefix is dropped from the route label",
        _METRICS_MIDDLEWARE,
        "    if isinstance(full, str) and full.endswith(template):\n",
        "    if False:\n",
        "test_requests_are_counted_by_route_template_never_by_path",
    ),
    _a5(
        12,
        "a scrape is no longer marked uncacheable",
        _METRICS_ROUTE,
        '        headers={"Cache-Control": "no-store"},\n',
        "",
        "test_the_endpoint_serves_the_prometheus_text_format",
    ),
]


# --- A3 (completion audit): one CycloneDX SBOM per image, generated and checked in CI ----------

_SBOM = "scripts/sbom_check.py"
_A3 = "tests/backend/test_ci_sbom.py::"


def _a3(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(
        f"A3-M{number}", "A3", breaks, one(path, old, new), tuple(_A3 + k for k in killers)
    )


STAGE_A3 = [
    _a3(
        1,
        "the frontend image is no longer catalogued, so it ships without an SBOM",
        CI_WORKFLOW,
        '"$TAG_A backend a" "$TAG_B backend b" "$FE_TAG_A frontend a" "$FE_TAG_B frontend b"',
        '"$TAG_A backend a" "$TAG_B backend b"',
        "test_both_images_and_both_builds_are_catalogued_from_the_daemon",
    ),
    _a3(
        2,
        "the Syft archive is opened without its SHA-256 being checked",
        CI_WORKFLOW,
        '          echo "${SYFT_SHA256}  ${archive}" | sha256sum --check --strict -\n',
        "",
        "test_syft_is_pinned_by_version_and_sha256_and_checked_before_it_is_opened",
    ),
    _a3(
        3,
        "the lock-coverage check tolerates a few missing packages",
        _SBOM,
        "    if missing:\n        raise CheckFailedError(\n",
        "    if len(missing) > 4:\n        raise CheckFailedError(\n",
        "test_a_package_missing_from_the_image_fails[pyjwt]",
    ),
    _a3(
        4,
        "the SBOM upload no longer fails when there is no SBOM",
        CI_WORKFLOW,
        "          path: ${{ runner.temp }}/sbom/\n          if-no-files-found: error\n",
        "          path: ${{ runner.temp }}/sbom/\n          if-no-files-found: warn\n",
        "test_one_validated_sbom_per_image_is_uploaded_and_a_missing_one_fails",
    ),
    _a3(
        5,
        "schema validation is skipped",
        _SBOM,
        '    error = (schema or schema_errors)(path.read_text(encoding="utf-8"))\n',
        "    error = None\n",
        "test_a_schema_error_fails_validation",
        "test_the_control_fixture_fails_only_on_its_schema",
    ),
    _a3(
        6,
        "a locked package counts as present at any version",
        _SBOM,
        "        if not any(_same_version(found, version) for found in"
        " pypi.get(canonicalize_name(name), []))\n",
        "        if not pypi.get(canonicalize_name(name))\n",
        "test_a_package_at_another_version_fails",
    ),
    _a3(
        7,
        "two builds count as the same when they share any component",
        _SBOM,
        "    if first != second:\n",
        "    if not set(first) & set(second):\n",
        "test_two_builds_that_differ_fail[second0]",
        "test_two_builds_that_differ_fail[second2]",
    ),
    _a3(
        8,
        "credential-named environment values are no longer searched for",
        _SBOM,
        'SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PRIVATE|'
        'API_KEY|_KEY$")',
        'SECRET_NAME = re.compile(r"(?!)")',
        "test_a_credential_value_fails_the_clean_check[API_TOKEN]",
    ),
    _a3(
        9,
        "the positive control is removed, so a validator that accepts anything can pass",
        CI_WORKFLOW,
        "      - name: Prove the SBOM checker rejects an invalid SBOM\n"
        '        run: \'"$RUNNER_TEMP/sbom-check/bin/python" scripts/sbom_check.py expect-invalid'
        " tests/fixtures/sbom/invalid-component-type.cdx.json'\n\n",
        "",
        "test_the_sbom_steps_run_in_order_after_both_images_are_built",
        "test_the_positive_control_runs_before_the_real_sboms_are_checked",
    ),
    _a3(
        10,
        "an SBOM from any generator is accepted",
        _SBOM,
        '    if ("syft", SYFT_VERSION) not in generators:\n',
        "    if False:\n",
        "test_an_sbom_from_another_generator_fails",
    ),
    _a3(
        11,
        "the leak check is no longer run on the real SBOMs",
        CI_WORKFLOW,
        '          check clean "$out"/*.cdx.json\n',
        "",
        "test_every_check_runs_on_the_real_sboms",
    ),
    _a3(
        12,
        "the backend SBOM's coverage of the image's lock is no longer checked",
        CI_WORKFLOW,
        '          check backend "$out/backend-a.cdx.json" backend/requirements-lock.txt\n',
        "",
        "test_every_check_runs_on_the_real_sboms",
    ),
]


# --- A9 (completion audit): UI-10's 51-check responsive audit, automated ---------------------

_A9_CHECKS = "frontend/e2e/responsive-checks.mjs"
_A9_VITEST = "e2e/responsive-checks.test.mjs::"
_A9_CI = "tests/backend/test_ci_responsive_audit.py::"


def _a9_rule(number: int, breaks: str, old: str, new: str, killer: str) -> Mutation:
    """The audit's specification or verdict is weakened; its Vitest suite must fail."""
    return Mutation(
        f"A9-M{number}",
        "A9",
        breaks,
        one(_A9_CHECKS, old, new),
        (_A9_VITEST + killer,),
        runner=Runner.VITEST,
    )


def _a9_ci(number: int, breaks: str, old: str, new: str, *killers: str) -> Mutation:
    return Mutation(
        f"A9-M{number}",
        "A9",
        breaks,
        one(CI_WORKFLOW, old, new),
        tuple(_A9_CI + k for k in killers),
    )


STAGE_A9 = [
    _a9_rule(
        1,
        "a route is dropped from the audit, so /platform is never checked",
        "  '/platform',\n",
        "",
        "is UI-10s 17 routes at 375, 768 and 1440px: 51 checks",
    ),
    _a9_rule(
        2,
        "the phone width is widened from 375px to 390px",
        "export const WIDTHS = Object.freeze([375, 768, 1440])",
        "export const WIDTHS = Object.freeze([390, 768, 1440])",
        "is UI-10s 17 routes at 375, 768 and 1440px: 51 checks",
    ),
    _a9_rule(
        3,
        "the escape tolerance is raised from half a pixel to twenty",
        "export const TOLERANCE_PX = 0.5",
        "export const TOLERANCE_PX = 20",
        "ignores sub-pixel overhang within half a pixel",
    ),
    _a9_rule(
        4,
        "a page with two h1 elements passes",
        "  if (m.h1Count !== 1) {",
        "  if (m.h1Count < 1) {",
        "fails a page with two h1 elements",
    ),
    _a9_rule(
        5,
        "sideways scrolling no longer fails a check",
        "  if (m.docScrollWidth !== m.clientWidth) {",
        "  if (false) {",
        "fails a page that scrolls sideways",
    ),
    _a9_rule(
        6,
        "content that only <main> clips is no longer counted as escaping",
        "    return !c || c.tagName === 'MAIN' || c.getBoundingClientRect().right > cw + tolerance",
        "    return !c || c.getBoundingClientRect().right > cw + tolerance",
        "counts content that only main clips as escaping",
    ),
    _a9_rule(
        7,
        "a redirect to sign-in counts as the page asked for",
        "  if (m.path !== check.path) {",
        "  if (false) {",
        "does not count a redirect to sign-in as the page",
    ),
    _a9_rule(
        8,
        "a run that checked fewer than 51 pages can pass",
        "  const ok = results.length === CHECK_COUNT && failed.length === 0",
        "  const ok = failed.length === 0",
        "passes a run only when all 51 checks ran and passed",
    ),
    _a9_rule(
        9,
        "an escaping element no longer fails a check",
        "  if (m.escaping.length > 0) {",
        "  if (false) {",
        "fails a page with an escaping element",
    ),
    _a9_ci(
        10,
        "the audit step is removed, so the job builds a stack and checks nothing",
        "      - name: Run the 51-check responsive audit\n",
        "      - name: Skip the 51-check responsive audit\n        if: false\n",
        "test_the_responsive_audit_job_exists_with_its_steps_in_order",
        "test_nothing_can_skip_or_excuse_the_audit",
    ),
    _a9_ci(
        11,
        "the browser image is no longer pinned by digest",
        "      PLAYWRIGHT_IMAGE: mcr.microsoft.com/playwright:v1.65.2-noble@sha256:"
        "d25b33f3d4d72b7cdc149823ebe8ced8df5d9cd2ceb543cfc92e1bfac071d2e5\n",
        "      PLAYWRIGHT_IMAGE: mcr.microsoft.com/playwright:v1.65.2-noble\n",
        "test_the_browser_image_is_pinned_by_digest_at_the_lockfiles_playwright",
    ),
    _a9_ci(
        12,
        "the job may fail without failing the run",
        "    name: Responsive audit\n    runs-on: ubuntu-latest\n",
        "    name: Responsive audit\n    runs-on: ubuntu-latest\n    continue-on-error: true\n",
        "test_nothing_can_skip_or_excuse_the_audit",
    ),
    _a9_ci(
        13,
        "the audit user loses the platform role, so /platform is audited as an error page",
        "            run --rm --no-deps -T api python -m app.jobs.platform_admin grant"
        ' "$DEMO_OWNER_EMAIL"\n',
        "",
        "test_the_stack_is_seeded_and_the_audit_user_holds_the_platform_role",
    ),
]


# --- A8 (completion audit, roadmap R6.1): the documentation index and its link checker ---------

_A8_CHECKER = "scripts/doc_links.py"
_A8_TESTS = "tests/backend/test_doc_links.py::"
_A8_CONSOLIDATED = "tests/backend/test_consolidated_docs.py::"
_A8_INDEX = "docs/README.md"
#: The real documentation's own test: no broken link or anchor, nothing unreachable.
_A8_DOCS_CLEAN = "test_the_documentation_has_no_broken_link_anchor_or_unreachable_document"
_A8_MOVED = (
    "Re-pinned by R6.1 (2026-11-25): the stage snapshot whose banner this edited was consolidated "
    "into a maintained document and became a redirect. The corrected statement moved with it; "
    "the mutation applies the same edit there, and its killer, renamed for the new location, "
    "asserts the same thing."
)


def _a8(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str, note: str = ""
) -> Mutation:
    """The checker stops looking, or the documentation gains the fault it exists to catch."""
    return Mutation(
        f"A8-M{number}",
        "A8",
        breaks,
        one(path, old, new),
        tuple(_A8_TESTS + k for k in killers),
        note=note,
    )


STAGE_A8 = [
    _a8(
        1,
        "a link to a file that does not exist is no longer reported",
        _A8_CHECKER,
        "                if not _exists_exactly(root, resolved):",
        "                if False:",
        "test_a_broken_relative_file_link_is_caught",
    ),
    _a8(
        2,
        "an anchor that names no heading is no longer reported",
        _A8_CHECKER,
        "                if fragment not in anchors_of(target):",
        "                if False:",
        "test_a_missing_heading_anchor_is_caught",
        "test_a_missing_anchor_in_the_same_file_is_caught",
    ),
    _a8(
        3,
        "a document the index cannot reach is no longer reported",
        _A8_CHECKER,
        '        if name.startswith(DOCS_DIR + "/") and name not in seen',
        '        if name.startswith(DOCS_DIR + "/") and name not in seen and False',
        "test_an_unreachable_document_is_caught",
    ),
    _a8(
        4,
        "reachability starts from the root README as well, so the index need not list everything",
        _A8_CHECKER,
        "    seen = reachable(INDEX, graph)",
        "    seen = reachable(INDEX, graph) | reachable(ROOT_README, graph)",
        "test_a_document_linked_only_from_the_root_readme_is_still_unreachable",
    ),
    _a8(
        5,
        "file names are matched ignoring case, as a Windows checkout would",
        _A8_CHECKER,
        "        if part not in names:",
        "        if part.lower() not in {name.lower() for name in names}:",
        "test_a_link_spelled_in_the_wrong_case_is_caught",
    ),
    _a8(
        6,
        "inline code is no longer blanked, so a path quoted as code is checked as a link",
        _A8_CHECKER,
        '            out.append(_INLINE_CODE.sub(lambda m: " " * len(m.group(0)), line))',
        "            out.append(line)",
        "test_links_inside_code_are_not_checked",
    ),
    _a8(
        7,
        "fenced code blocks are no longer skipped",
        _A8_CHECKER,
        "            if opened:",
        "            if False:",
        "test_links_inside_code_are_not_checked",
        "test_headings_inside_code_are_not_anchors",
    ),
    _a8(
        8,
        "any fragment into a non-Markdown file is accepted",
        _A8_CHECKER,
        "            elif not _LINE_ANCHOR.match(fragment):",
        "            elif False:",
        "test_anchors_into_other_files_must_be_line_anchors",
    ),
    _a8(
        9,
        "repeated headings all get the same anchor, as GitHub does not",
        _A8_CHECKER,
        '        found.add(slug if count == 0 else f"{slug}-{count}")',
        "        found.add(slug)",
        "test_duplicate_headings_are_numbered_and_setext_headings_count",
    ),
    _a8(
        10,
        "a file under docs/ that nothing links is no longer reported",
        _A8_CHECKER,
        "        if asset not in referenced:",
        "        if False:",
        "test_an_unlinked_file_under_docs_is_caught",
    ),
    _a8(
        11,
        "a link that climbs out of the repository is treated as an ordinary path",
        _A8_CHECKER,
        "            if not parts:\n                return None\n",
        "            if not parts:\n                continue\n",
        "test_a_link_out_of_the_repository_is_caught",
    ),
    _a8(
        12,
        "the command exits 0 when it found a problem, so CI would not fail",
        _A8_CHECKER,
        "    return 1 if report.problems else 0",
        "    return 0",
        "test_the_command_exits_non_zero_on_a_problem",
    ),
    _a8(
        13,
        "slugs keep punctuation, so every numbered-section anchor stops resolving",
        _A8_CHECKER,
        '        if category[0] in "LMN" or category == "Pc" or character in " -":',
        '        if category[0] in "LMNP" or character in " -":',
        _A8_DOCS_CLEAN,
    ),
    _a8(
        14,
        "the index drops a document's entry, leaving it unreachable",
        _A8_INDEX,
        "| [ml-public-dataset-feasibility.md](ml-public-dataset-feasibility.md) | R2.4: whether a "
        "public hotel-demand dataset could replace the current one (sources read 2026-10-11) "
        "| Frozen record |\n",
        "",
        _A8_DOCS_CLEAN,
        "test_the_index_gives_every_document_exactly_one_entry",
    ),
    _a8(
        15,
        "an index link names a file that does not exist",
        _A8_INDEX,
        "| [deployment/tls.md](deployment/tls.md) |",
        "| [deployment/tls.md](deployment/tsl.md) |",
        _A8_DOCS_CLEAN,
    ),
    _a8(
        16,
        "a README anchor names a heading that does not exist",
        "README.md",
        "(docs/architecture.md#71-session-handling-and-its-limitation)",
        "(docs/architecture.md#71-session-handling)",
        _A8_DOCS_CLEAN,
    ),
    _a8(
        17,
        "an index entry carries none of the three statuses",
        _A8_INDEX,
        "| Redirect to [roadmap-v2.0-execution.md §5]"
        "(roadmap-v2.0-execution.md#5-the-proposal-as-written-on-2026-10-10) |",
        "| See [roadmap-v2.0-execution.md §5]"
        "(roadmap-v2.0-execution.md#5-the-proposal-as-written-on-2026-10-10) |",
        "test_every_index_entry_states_one_of_the_three_statuses",
        note=(
            "Re-pinned by R6.1 (2026-11-25): the row it edited said 'Superseded for status by'; "
            "the proposal is now a redirect, and the three statuses are Current, Frozen record "
            "and Redirect. The edit still strips the status from the same row."
        ),
    ),
    *(
        Mutation(
            f"A8-M{number}",
            "A8",
            breaks,
            one(path, old, new),
            (killer,),
            note=_A8_MOVED if number in (21, 22, 23) else "",
        )
        for number, breaks, path, old, new, killer in (
            (
                18,
                "the README's package tree gives a package's old file count",
                "README.md",
                "├── api/            39  HTTP layer",
                "├── api/            34  HTTP layer",
                f"{_README_COUNTS}test_backend_package_file_counts",
            ),
            (
                19,
                "the README's package tree leaves out a package",
                "README.md",
                "├── jobs/            8  operator commands: retention, platform admin, scheduler\n",
                "",
                f"{_README_COUNTS}test_backend_package_file_counts",
            ),
            (
                20,
                "the project-structure table's migration count goes stale again",
                "README.md",
                "Alembic migrations — 24 linear revisions",
                "Alembic migrations — 11 linear revisions",
                f"{_README_COUNTS}test_migrations_and_head",
            ),
            # M21-M23 held the banners of three stage snapshots. R6.1 consolidated the
            # snapshots (2026-11-25) and their corrected statements moved; each mutation now
            # breaks the same statement where it lives, with the same edit.
            (
                21,
                "the schema's table count is the one before R1.1 again",
                "database/README.md",
                "The schema has 31 application tables:",
                "The schema has 28 application tables:",
                f"{_A8_CONSOLIDATED}test_the_database_readme_states_the_table_count",
            ),
            (
                22,
                "the count of migrations after the first is wrong again",
                "database/README.md",
                "Twenty-three migrations have been added after `0001_initial_schema`",
                "Sixteen migrations have been added after `0001_initial_schema`",
                f"{_A8_CONSOLIDATED}test_the_database_readme_counts_the_migrations_after_the_first",
            ),
            (
                23,
                "the statistical layer's sentence says again that the repository holds no LLM",
                "docs/architecture.md",
                "a deterministic standard-library baseline that uses no LLM — and",
                "a deterministic standard-library baseline, with no LLM anywhere in the "
                "repository — and",
                f"{_A8_CONSOLIDATED}"
                "test_the_statistical_layer_no_longer_says_the_repository_holds_no_llm",
            ),
            (
                24,
                "the tests README states a frontend test count again",
                "tests/README.md",
                "CI runs them in their own `Frontend quality gates` job",
                "There are 37 test files and 1,444 tests. CI runs them in their own "
                "`Frontend quality gates` job",
                f"{_A8_CONSOLIDATED}test_the_tests_readme_states_no_frontend_test_count",
            ),
        )
    ),
]


# --- R6.1, read literally: the six stage snapshots consolidated, their paths kept as redirects ---

_R61_TESTS = "tests/backend/test_snapshot_consolidation.py::"
_R61_REDIRECT_TEST = f"{_R61_TESTS}test_a_redirect_is_a_short_map_to_its_destination"
_R61_SECTIONS_TEST = f"{_R61_TESTS}test_every_section_of_the_snapshots_lives_in_its_destination"


def _r61(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """A redirect grows back, a moved section goes missing, or a quoted figure goes stale."""
    return Mutation(f"R6.1-M{number}", "R6.1", breaks, one(path, old, new), killers)


STAGE_R6_1 = [
    _r61(
        1,
        "the index calls a consolidated snapshot superseded again",
        _A8_INDEX,
        "| Redirect to [roadmap-v2.0-execution.md §5]"
        "(roadmap-v2.0-execution.md#5-the-proposal-as-written-on-2026-10-10) |",
        "| Superseded by [roadmap-v2.0-execution.md §5]"
        "(roadmap-v2.0-execution.md#5-the-proposal-as-written-on-2026-10-10) |",
        f"{_R61_TESTS}test_the_index_marks_exactly_the_six_snapshots_as_redirects",
        f"{_R61_TESTS}test_no_document_is_superseded_any_more",
    ),
    _r61(
        2,
        "a redirect grows a section of its own back, a second copy of moved content",
        "docs/analytics-design.md",
        "| 8. Deferred to later stages | the same section, and [the database README §8]"
        "(../database/README.md#8-daily-metrics-strategy) |\n",
        "| 8. Deferred to later stages | the same section, and [the database README §8]"
        "(../database/README.md#8-daily-metrics-strategy) |\n\n## 2. Metric definitions\n\n"
        "Occupancy is counted from the night rows.\n",
        _R61_REDIRECT_TEST,
    ),
    _r61(
        3,
        "a redirect no longer names the commit at which its snapshot can be read",
        "docs/ml-design.md",
        "(`git show 2a07405:docs/ml-design.md`)",
        "(`git log -- docs/ml-design.md`)",
        _R61_REDIRECT_TEST,
    ),
    _r61(
        4,
        "a section moved from the backend snapshot goes missing from architecture.md",
        "docs/architecture.md",
        "### 4.1 Error handling",
        "### Error handling",
        _R61_SECTIONS_TEST,
        f"{_A8_TESTS}{_A8_DOCS_CLEAN}",
    ),
    _r61(
        5,
        "the design register loses a decision: two rows claim number 19",
        "database/README.md",
        "| 20 | **`checked_out` releases inventory",
        "| 19 | **`checked_out` releases inventory",
        f"{_R61_TESTS}test_the_design_register_keeps_each_decision_once",
    ),
    _r61(
        6,
        "the moved statistical-layer text quotes a fallback threshold the code does not use",
        "docs/architecture.md",
        "`MIN_BUCKET_OBSERVATIONS` (2)",
        "`MIN_BUCKET_OBSERVATIONS` (3)",
        f"{_R61_TESTS}test_the_statistical_layer_quotes_its_own_constants",
    ),
    _r61(
        7,
        "the moved analytics text quotes a range limit the code does not enforce",
        "docs/architecture.md",
        "maximum range is **366 days**",
        "maximum range is **365 days**",
        f"{_R61_TESTS}test_analytics_quotes_its_own_range_limit",
    ),
    _r61(
        8,
        "the link checker stops reading the database README, which now holds the schema record",
        _A8_CHECKER,
        'MAINTAINED_OUTSIDE_DOCS: Final = ("database/README.md",)',
        "MAINTAINED_OUTSIDE_DOCS: Final = ()",
        f"{_A8_TESTS}test_the_checker_reads_the_maintained_documents_outside_docs",
        f"{_A8_TESTS}test_the_check_reads_the_root_readme_and_every_document_under_docs",
    ),
    _r61(
        9,
        "the index drops a redirect, so a path code comments cite is no longer listed",
        _A8_INDEX,
        "| [ml-design.md](ml-design.md) | Stage 3B.11: the deterministic statistical intelligence "
        "layer | Redirect to [architecture.md §5]"
        "(architecture.md#the-statistical-intelligence-layer-stage-3b11) |\n",
        "",
        f"{_R61_TESTS}test_the_index_marks_exactly_the_six_snapshots_as_redirects",
        f"{_A8_TESTS}test_the_index_gives_every_document_exactly_one_entry",
    ),
    _r61(
        10,
        "a redirect carries the old stage-snapshot banner again",
        "docs/database-design.md",
        "# Database design — moved\n",
        "# Database design — moved\n\n> **Stage snapshot, not a current-state document.** "
        "Kept as written.\n",
        f"{_R61_TESTS}test_no_document_is_superseded_any_more",
    ),
    _r61(
        11,
        "a code comment cites a decision number the register does not hold",
        "backend/app/models/finance.py",
        "Room revenue is NOT posted here (approved decision 21).",
        "Room revenue is NOT posted here (approved decision 22).",
        f"{_R61_TESTS}test_every_decision_number_cited_in_code_is_in_the_register",
    ),
    _r61(
        12,
        "a section of the moved roadmap proposal goes missing",
        "docs/roadmap-v2.0-execution.md",
        "### 5.4 The recommended order, as proposed",
        "### The recommended order",
        _R61_SECTIONS_TEST,
        f"{_A8_TESTS}{_A8_DOCS_CLEAN}",
    ),
]


# --- R5 decided: Academic / Professional Portfolio, recorded in the decision register ----------

_R5_TESTS = "tests/backend/test_decision_records.py::"
_R5_REGISTER = "docs/roadmap-v2.0-execution.md"


def _r5(
    number: int, breaks: str, path: str, old: str, new: str, *killers: str, note: str = ""
) -> Mutation:
    """The R5 record goes missing, another brief is marked decided, or a summary miscounts."""
    return Mutation(
        f"R5-M{number}",
        "R5",
        breaks,
        one(path, old, new),
        tuple(_R5_TESTS + k for k in killers),
        note=note,
    )


#: Why M1-M4 changed on 2026-12-04, when the owner's decisions of 2026-12-01 were recorded.
_R5_CLOSURE_NOTE = (
    "Re-anchored for the closure decisions of 2026-12-01: every brief now carries a decided "
    "status, so the break and its anchor target one record or one figure that is still unique."
)

STAGE_R5 = [
    _r5(
        1,
        "R5 is recorded as proposed rather than decided",
        _R5_REGISTER,
        "- **Decision:** Academic / Professional Portfolio.\n- **Status:** Decided.\n",
        "- **Decision:** Academic / Professional Portfolio.\n- **Status:** Proposed.\n",
        "test_r5_is_recorded_as_decided_by_the_project_owner",
        "test_r5_decides_no_other_brief",
        note=_R5_CLOSURE_NOTE,
    ),
    _r5(
        2,
        "R0.1's decision record loses its decided status",
        _R5_REGISTER,
        "`v1.0.1` is not cut: v2.0 supersedes it.\n- **Status:** Decided.\n",
        "`v1.0.1` is not cut: v2.0 supersedes it.\n",
        "test_r5_decides_no_other_brief",
        note=_R5_CLOSURE_NOTE
        + " Until then R0.1 was open, and the break marked it decided as if R5 had authorised "
        "a release.",
    ),
    _r5(
        3,
        "a row the portfolio target defers loses its mark, as if it were deleted from scope",
        _R5_REGISTER,
        "**decision** — §3.11; **deferred, outside the current R5 target** (§3.13) "
        "**Closed by owner decision, 2026-12-01:**",
        "**decision** — §3.11 **Closed by owner decision, 2026-12-01:**",
        "test_the_rows_the_decision_defers_stay_in_the_matrix_marked",
        note=_R5_CLOSURE_NOTE,
    ),
    _r5(
        4,
        "the completion audit drops a recorded decision and counts one more open brief",
        "docs/project-completion-audit.md",
        "## 5. Remaining user decisions — 0 open briefs, all 13 decided",
        "## 5. Remaining user decisions — 1 open brief, 12 decided",
        "test_the_audits_count_the_open_decisions_as_the_register_does",
        note=_R5_CLOSURE_NOTE,
    ),
]


# --- R0.1 audit follow-up: the README's evaluation wording, open items and stage table ---------

_R01D_TESTS = "tests/backend/test_readme_disclosures.py::"


def _r01d(number: int, breaks: str, old: str, new: str, killer: str) -> Mutation:
    """The README misstates what R2.2 ran on, hides an open item, or drops a completed stage."""
    return Mutation(
        f"R0.1-docs-M{number}",
        "R0.1-docs",
        breaks,
        one("README.md", old, new),
        (_R01D_TESTS + killer,),
    )


STAGE_R0_1_DOCS = [
    _r01d(
        1,
        "the stage table says again that R2.2 ran on the synthetic demo data",
        "it was trained on, not on the synthetic demo data; no generalisation",
        "it was trained on, on the synthetic demo data; no generalisation",
        "test_the_r22_row_names_the_dataset_the_frozen_record_names",
    ),
    Mutation(
        "R0.1-docs-M2",
        "R0.1-docs",
        "the README says again that the fixed expenses-table clipping is open",
        one(
            "README.md",
            "- **The Analytics expenses-table clipping is fixed.** Until 2026-11-27",
            "- **The Analytics expenses table is clipped at 1440px. Open, not fixed.**"
            " Until 2026-11-27",
        ),
        (_R01D_TESTS + "test_known_limitations_lists_the_walkthrough_and_the_fixed_clipping",),
        note=(
            "Re-pinned by the A9 fix (2026-11-27): the defect this mutation hid was fixed, so the "
            "README now states the fix and the mutation restores the old open claim instead."
        ),
    ),
    Mutation(
        "R0.1-docs-M3",
        "R0.1-docs",
        "the README no longer points to the demo walkthrough",
        one(
            "README.md",
            "- **The scripted demo walkthrough is"
            " [docs/demo-walkthrough.md](docs/demo-walkthrough.md).**",
            "- **The scripted demo walkthrough is not yet written.**",
        ),
        (_R01D_TESTS + "test_known_limitations_lists_the_walkthrough_and_the_fixed_clipping",),
        note=(
            "Re-pinned by the demo walkthrough (2026-11-27): the walkthrough this mutation hid the "
            "absence of now exists, so the README links it and the mutation removes the link."
        ),
    ),
    _r01d(
        4,
        "the stage table drops a completed audit task",
        "| A8 | The documentation index",
        "| The documentation index",
        "test_the_stage_table_lists_the_completed_audit_tasks_r61_and_the_r5_decision",
    ),
]


# --- A9 fix (2026-11-27): the Analytics breakdown tables fit their cards, held by table checks --

_A9F_CHECKS = "frontend/e2e/responsive-checks.mjs"
_A9F_RULES = "e2e/responsive-checks.test.mjs::"
_A9F_TABLE = "frontend/src/features/analytics/BreakdownTable.tsx"
_A9F_HOOK = "frontend/src/lib/useHorizontalOverflow.ts"
_A9F_UNIT = "src/features/analytics/BreakdownTable.test.tsx::"
_A9F_PAGE_CSS = "frontend/src/pages/AnalyticsPage.module.css"
_A9F_TABLE_CSS = "frontend/src/features/analytics/BreakdownTable.module.css"
_A9F_CSS = "src/features/analytics/architecture.node.test.ts::"
_A9F_RUNNER = "frontend/e2e/responsive-audit.mjs"
_A9F_CI = (
    "tests/backend/test_ci_responsive_audit.py::"
    "test_the_runner_signs_in_and_fails_unless_every_check_passed"
)


def _a9f(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """The fix or its table checks are weakened; a Vitest test must fail."""
    return Mutation(
        f"A9-fix-M{number}", "A9-fix", breaks, one(path, old, new), (killer,), runner=Runner.VITEST
    )


STAGE_A9_FIX = [
    _a9f(
        1,
        "an overflowing table's box is no longer a focusable, named region",
        _A9F_TABLE,
        "      {...(overflowing ? { tabIndex: 0, role: 'region', 'aria-labelledby': captionId }"
        " : {})}",
        "      {...(overflowing ? {} : {})}",
        _A9F_UNIT
        + "is a focusable region named by its caption while the table is wider than its box",
    ),
    _a9f(
        2,
        "a table exactly as wide as its box counts as overflowing, adding a useless tab stop",
        _A9F_HOOK,
        "      setOverflowing(element.scrollWidth > element.clientWidth)",
        "      setOverflowing(element.scrollWidth >= element.clientWidth)",
        _A9F_UNIT + "is a plain container with no tab stop while the table fits its box",
    ),
    _a9f(
        3,
        "the box is measured once and never again after a resize",
        _A9F_HOOK,
        "    const observer = new ResizeObserver(measure)",
        "    const observer = new ResizeObserver(() => {})",
        _A9F_UNIT + "follows a resize from scrolling to fitting and back",
    ),
    _a9f(
        4,
        "the breakdown cards go back to the 340px grid that clipped the expenses table",
        _A9F_PAGE_CSS,
        ".breakdownGrid {\n  display: flex;\n  flex-wrap: wrap;\n",
        ".breakdownGrid {\n  display: grid;\n"
        "  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));\n",
        _A9F_CSS + "places the breakdown cards side by side only when both tables fit",
    ),
    _a9f(
        5,
        "a card's minimum width is no longer capped, so a phone page scrolls sideways",
        _A9F_PAGE_CSS,
        "  flex: 1 1 0;\n  max-width: 100%;\n",
        "  flex: 1 1 0;\n",
        _A9F_CSS + "places the breakdown cards side by side only when both tables fit",
    ),
    _a9f(
        6,
        "the category cell is unbreakable again, the widest thing in the table",
        _A9F_TABLE_CSS,
        ".table .category {\n  white-space: normal;\n}",
        ".table .category {\n  white-space: nowrap;\n}",
        _A9F_CSS + "lets a category tag wrap under its code, and nothing else wrap",
    ),
    _a9f(
        7,
        "a table wider than its box passes at 1440px, the recorded defect included",
        _A9F_CHECKS,
        "    if (width >= FIT_FROM_PX) {",
        "    if (false) {",
        _A9F_RULES + "fail the recorded defect: a 525px expenses table in a 482px box at 1440px",
    ),
    _a9f(
        8,
        "the tables need fit only above 1440px, so no audited width requires it",
        _A9F_CHECKS,
        "export const FIT_FROM_PX = 768",
        "export const FIT_FROM_PX = 1441",
        _A9F_RULES + "are the Analytics breakdown tables at five widths: 5 checks",
    ),
    _a9f(
        9,
        "the 1280px width is dropped from the table checks",
        _A9F_CHECKS,
        "export const TABLE_WIDTHS = Object.freeze([375, 768, 1024, 1280, 1440])",
        "export const TABLE_WIDTHS = Object.freeze([375, 768, 1024, 1440])",
        _A9F_RULES + "are the Analytics breakdown tables at five widths: 5 checks",
    ),
    _a9f(
        10,
        "a phone-width scroll box need only be focusable, not a region named after its table",
        _A9F_CHECKS,
        "    if (table.boxTabIndex !== 0 || table.boxRole !== 'region' || "
        "!table.boxLabel.startsWith(name)) {",
        "    if (table.boxTabIndex !== 0) {",
        _A9F_RULES + "fail a phone-width scroll box that is not a region named after its table",
    ),
    _a9f(
        11,
        "keyboard scrolling passes without bringing the last column into view",
        _A9F_CHECKS,
        "    } else if (!k.scrolled || !k.lastColumnVisible) {",
        "    } else if (!k.scrolled) {",
        _A9F_RULES
        + "fail a phone-width table the keyboard never reached or could not scroll to its end",
    ),
    _a9f(
        12,
        "a run with fewer than five table checks can pass",
        _A9F_CHECKS,
        "  const ok = results.length === TABLE_CHECK_COUNT && failed.length === 0",
        "  const ok = failed.length === 0",
        _A9F_RULES + "pass a run only when all 5 table checks ran and passed",
    ),
    _a9f(
        13,
        "an empty financial cell no longer fails a table check",
        _A9F_CHECKS,
        "    if (table.emptyCells > 0) {",
        "    if (false) {",
        _A9F_RULES
        + "fail a missing table, a missing column, an empty cell, no rows and a sideways page",
    ),
    _a9f(
        14,
        "the measurement reports every box as focusable",
        _A9F_CHECKS,
        "        boxTabIndex: box ? box.tabIndex : -1,",
        "        boxTabIndex: 0,",
        _A9F_RULES
        + "reports each table, its columns and cells, its width against its box, and its box",
    ),
    Mutation(
        "A9-fix-M15",
        "A9-fix",
        "the runner ignores the table checks' verdict, so a clipped table passes CI",
        one(_A9F_RUNNER, "    if (!verdict.ok || !tableVerdict.ok) {", "    if (!verdict.ok) {"),
        (_A9F_CI,),
    ),
    Mutation(
        "A9-fix-M16",
        "A9-fix",
        "the runner reports keyboard scrolling as done without pressing a key",
        one(
            _A9F_RUNNER,
            "          keyboard[name] = await scrollByKeyboard(page, name)",
            "          keyboard[name] = { focused: true, scrolled: true, lastColumnVisible: true }",
        ),
        (_A9F_CI,),
    ),
]


# --- The scripted demo walkthrough (2026-11-27): held to the repository it describes ---------

_DW = "docs/demo-walkthrough.md"
_DW_TESTS = "tests/backend/test_demo_walkthrough.py::"


def _dw(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """The walkthrough loses a part, names what does not exist, or claims what is not so."""
    return Mutation(
        f"DW-M{number}",
        "DW",
        breaks,
        one(path, old, new),
        (_DW_TESTS + killer,),
    )


STAGE_WALKTHROUGH = [
    _dw(
        1,
        "the reset-and-cleanup part is renamed away",
        _DW,
        "\n## E. Reset and cleanup\n",
        "\n## E. Cleanup\n",
        "test_the_walkthrough_has_every_required_part_in_order",
    ),
    _dw(
        2,
        "a core step no longer says what it demonstrates",
        _DW,
        "- **Demonstrates:** the answer comes from the database.",
        "The answer comes from the database.",
        "test_every_core_step_says_where_what_to_expect_and_what_it_demonstrates",
    ),
    _dw(
        3,
        "it names a test file that does not exist",
        _DW,
        "the test CI runs to reproduce it: `tests/ml/test_frozen_holdout_record.py`;",
        "the test CI runs to reproduce it: `tests/ml/test_frozen_holdout_records.py`;",
        "test_every_repository_path_it_names_exists",
    ),
    _dw(
        4,
        "it runs an operator module that does not exist",
        _DW,
        "PYTHONPATH=backend .venv/Scripts/python.exe -m app.jobs.platform_admin grant",
        "PYTHONPATH=backend .venv/Scripts/python.exe -m app.jobs.platform_administration grant",
        "test_every_python_module_it_runs_exists",
    ),
    _dw(
        5,
        "it runs a script that does not exist",
        _DW,
        "`.venv/Scripts/python.exe scripts/testdb.py create walkthrough_scratch_test`",
        "`.venv/Scripts/python.exe scripts/test_db.py create walkthrough_scratch_test`",
        "test_every_script_it_runs_exists",
    ),
    _dw(
        6,
        "it sends the reader to a screen route the application does not have",
        _DW,
        "**Operations → Availability** (`/availability`)",
        "**Operations → Availability** (`/availability-search`)",
        "test_every_screen_route_it_names_is_a_route_of_the_application",
    ),
    _dw(
        7,
        "it names an API route that does not exist",
        _DW,
        "(`GET …/ml/demand-forecast`)",
        "(`GET …/ml/demand-forecasts`)",
        "test_every_api_route_it_names_exists",
    ),
    _dw(
        8,
        "it states an operation count the API does not have",
        _DW,
        "73 paths and 109 operations",
        "73 paths and 108 operations",
        "test_the_api_counts_and_migration_head_it_states_are_the_codes",
    ),
    _dw(
        9,
        "it writes a demo password down",
        _DW,
        "   - **Password:** the value you set in `DEMO_OWNER_PASSWORD`.",
        "   - **Password:** `DEMO_OWNER_PASSWORD=demo-owner-2026`.",
        "test_the_demo_account_is_the_seeds_own_and_no_password_is_written_down",
    ),
    _dw(
        10,
        "it quotes a room type the seed does not create",
        _DW,
        "`SEA` Superior Sea View",
        "`SEA` Sea View",
        "test_the_seeded_facts_it_quotes_are_the_seeds",
    ),
    _dw(
        11,
        "its Docker seeding command drifts from the one CI runs",
        _DW,
        '-e DEMO_OWNER_PASSWORD -v "$PWD/scripts:/app/scripts:ro" migrate',
        '-e DEMO_OWNER_PASSWORD -v "$PWD/scripts:/app/scripts" migrate',
        "test_the_docker_seed_command_is_the_one_ci_runs",
    ),
    _dw(
        12,
        "it tells the reader to create a demo database the integration suite would accept",
        _DW,
        'psql -U postgres -c "CREATE DATABASE hotel_intelligence_demo"',
        'psql -U postgres -c "CREATE DATABASE hotel_intelligence_demo_test"',
        "test_it_never_points_the_test_suite_at_the_demo_database",
    ),
    _dw(
        13,
        "it says the synthetic demo data is used to evaluate the model",
        _DW,
        "It is never used to train, evaluate or measure anything",
        "It is used to evaluate the model",
        "test_it_keeps_the_synthetic_demo_data_apart_from_the_published_dataset",
    ),
    _dw(
        14,
        "it claims the platform is production ready",
        _DW,
        "**demo ready and not production ready**",
        "**demo ready and production ready**",
        "test_it_states_the_portfolio_scope_and_never_claims_production_readiness",
    ),
    _dw(
        15,
        "it no longer says the optional copilot path was not verified",
        _DW,
        "**Optional, Route A only, not verified for this walkthrough:**",
        "**Optional, Route A only:**",
        "test_it_says_the_copilot_is_off_and_the_optional_path_unverified",
    ),
    _dw(
        16,
        "it calls the fixed expenses-table clipping open",
        _DW,
        "- **Fixed:** the Analytics expenses-table clipping, since 2026-11-27 (C10).",
        "- **Open:** the Analytics expenses-table clipping (C10).",
        "test_it_describes_the_clipping_as_fixed",
    ),
    _dw(
        17,
        "the documentation index no longer lists the walkthrough",
        "docs/README.md",
        "| [demo-walkthrough.md](demo-walkthrough.md) | The scripted demo:",
        "| demo-walkthrough.md | The scripted demo:",
        "test_the_readme_and_the_index_lead_to_the_walkthrough",
    ),
    _dw(
        18,
        "the README's pointer beside the documentation index is dropped",
        "README.md",
        "follow the scripted\n[demo walkthrough](docs/demo-walkthrough.md).",
        "follow the scripted\ndemo walkthrough.",
        "test_the_readme_and_the_index_lead_to_the_walkthrough",
    ),
    _dw(
        19,
        "it says a generated file is committed, and .gitignore stops ignoring it",
        ".gitignore",
        "\ncerts/\n",
        "\ncertificates/\n",
        "test_the_paths_it_says_are_not_committed_are_git_ignored",
    ),
    Mutation(
        "DW-M20",
        "DW",
        "the closure audit says the walkthrough is still missing",
        one(
            "docs/project-closure-audit.md",
            "a single scripted demo walkthrough, added\n  since (§15).",
            "a single scripted demo walkthrough, which\n  the README does not have.",
        ),
        (
            "tests/backend/test_readme_disclosures.py::"
            "test_the_closure_audit_records_the_walkthrough_as_added",
        ),
    ),
]


# --- PM (2026-11-28): after PR #1's merge, current documents say so and dated ones keep history --

_PM_STATE = "tests/backend/test_post_merge_state.py::"
_PM_RECORDS = "tests/backend/test_decision_records.py::"


def _pm(
    number: int, breaks: str, path: str, old: str, new: str, killer: str, *, note: str = ""
) -> Mutation:
    """A document calls Dependabot inert or PR #1 open again, or rewrites a recorded figure."""
    return Mutation(f"PM-M{number}", "PM", breaks, one(path, old, new), (killer,), note=note)


STAGE_POST_MERGE = [
    _pm(
        1,
        "the README's stage table calls Dependabot inert again",
        "README.md",
        "Dependabot configuration (active on `main` since the merge of 2026-11-28);",
        "Dependabot configuration (inert until it reaches `main`);",
        _PM_STATE + "test_no_current_document_calls_dependabot_inert_or_absent",
    ),
    _pm(
        2,
        "the README says again that nothing updates the pins",
        "README.md",
        "- **Dependabot proposes pin updates; nothing applies them.**",
        "- **Nothing updates the pins yet.**",
        _PM_STATE + "test_the_readme_says_dependabot_proposes_and_nothing_applies",
    ),
    _pm(
        3,
        "the walkthrough calls Dependabot inert again",
        "docs/demo-walkthrough.md",
        "`.github/dependabot.yml` is active on `main` since PR #1 was merged on 2026-11-28:",
        "`.github/dependabot.yml` exists but is inert:",
        _PM_STATE + "test_no_current_document_calls_dependabot_inert_or_absent",
    ),
    _pm(
        4,
        "the reproducibility guide says again that no SBOM is generated",
        "docs/deployment/reproducibility.md",
        "CI generates CycloneDX SBOMs of both builds of each image\n  (A3, §4), but nothing",
        "No SBOM is generated,\n  nothing",
        _PM_STATE + "test_the_reproducibility_guide_states_what_it_does_not_claim_as_it_now_is",
    ),
    _pm(
        5,
        "the closure audit's gap register calls PR #1 unmerged again",
        "docs/project-closure-audit.md",
        "| G16 | Nothing is released: PR #1 is merged (`main` is `eb0a54b` since 2026-11-28, "
        "§16), but the last tag is still `v1.0.0` |",
        "| G16 | Nothing is released: `main` is `2a14dc6`, PR #1 is unmerged, and the last tag "
        "is `v1.0.0` |",
        _PM_STATE + "test_the_closure_audit_records_the_merge_in_an_addendum",
    ),
    _pm(
        6,
        "the closure audit's summary drops the audited strict figure for the current one",
        "docs/project-closure-audit.md",
        "**55 / 71 = 77.5%** (54 / 71 = 76.1% at `15a29d1`; R0.4a in effect since the merge, §16)",
        "**55 / 71 = 77.5%**",
        _PM_STATE + "test_the_closure_audit_records_the_merge_in_an_addendum",
    ),
    _pm(
        7,
        "the completion audit stops counting R0.4a as in effect",
        "docs/project-completion-audit.md",
        "- **Strict** (R0.2 not counted as done): 55 of 71 = 77.5% since 2026-11-28",
        "- **Strict** (R0.2 and R0.4a not counted as done): 54 of 71 = 76.1% since 2026-11-28",
        _PM_STATE + "test_the_completion_audit_counts_r04a_as_in_effect",
    ),
    _pm(
        8,
        "the register loses R0.4a's decided status",
        "docs/roadmap-v2.0-execution.md",
        "- **Status:** Decided.\n- **Decision authority:** Project owner, who accepted",
        "- **Decision authority:** Project owner, who accepted",
        _PM_RECORDS + "test_r04a_is_recorded_as_decided_and_activated_by_the_merge",
    ),
    _pm(
        9,
        "R0.1's merge record says the merge itself chose a tag",
        "docs/roadmap-v2.0-execution.md",
        "  implied: which tag, and on which commit, is still this brief's open choice.\n",
        "  implied: the merge itself chose the tag `v2.0.0`.\n",
        _PM_RECORDS + "test_r5_decides_no_other_brief",
        note=(
            "Re-anchored for the closure decisions of 2026-12-01: R0.1 now carries its own decided "
            "status, so adding one no longer breaks anything; the break instead rewrites the "
            "merge's bullet to say the merge chose the tag."
        ),
    ),
    _pm(
        10,
        "the closure audit's R5 addendum is rewritten with the later count",
        "docs/project-closure-audit.md",
        "- **Open decisions: 12**, not 13.",
        "- **Open decisions: 11**, not 13.",
        _PM_RECORDS + "test_the_audits_count_the_open_decisions_as_the_register_does",
    ),
]


# --- UI-P (2026-11-29): the UI polish pass P1-P5 (PR #8, 11511c0), each behaviour held ---------
#
# P1-P5 merged with 9 Vitest tests and no mutation stage. Every mutation below undoes one
# behaviour that commit introduced; the killers are the tests written for that behaviour, in
# the polish pass or with this stage. Stylesheet rules are held by their source
# (`src/styles/polish-pass.node.test.ts`), as the A9 fix's are: jsdom has no layout and no
# media queries, and the CI responsive audit holds their effect in a real browser.

_UIP = "frontend/src/"
_UIP_DECIMAL = _UIP + "lib/decimal.ts"
_UIP_DECIMAL_TESTS = "src/lib/groupDecimalDigits.test.ts::"
_UIP_TABLE = _UIP + "features/analytics/BreakdownTable.tsx"
_UIP_TABLE_TESTS = "src/features/analytics/BreakdownTable.test.tsx::"
_UIP_WIDTH = _UIP + "lib/useElementWidth.ts"
_UIP_CHART_TESTS = "src/lib/useElementWidth.test.tsx::"
_UIP_TREND = _UIP + "features/dashboard/TrendChart.tsx"
_UIP_FORECAST = _UIP + "features/intelligence/ForecastChart.tsx"
_UIP_DASHBOARD = _UIP + "pages/DashboardPage.tsx"
_UIP_DASHBOARD_TESTS = "src/features/dashboard/dashboard.test.tsx::"
_UIP_INTELLIGENCE = _UIP + "pages/IntelligencePage.tsx"
_UIP_INTELLIGENCE_TESTS = "src/features/intelligence/intelligence.test.tsx::"
_UIP_STYLES = "src/styles/polish-pass.node.test.ts::"
#: The polish-pass test titles use the typographic apostrophe, as the copilot screen's do.
_Q = TYPOGRAPHIC_APOSTROPHE


def _uip(
    number: int, breaks: str, path: str, old: str, new: str, killer: str, *, note: str = ""
) -> Mutation:
    """One P1-P5 behaviour is undone; the Vitest test written for it must fail."""
    return Mutation(
        f"UI-P-M{number}",
        "UI-P",
        breaks,
        one(path, old, new),
        (killer,),
        runner=Runner.VITEST,
        note=note,
    )


STAGE_UI_POLISH = [
    # P4: amounts grouped in thousands, as strings, never through a float.
    _uip(
        1,
        "a separator goes before every digit that has three after it, not only at thousands",
        _UIP_DECIMAL,
        "whole.replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',')",
        "whole.replace(/\\B(?=(\\d{3})+)/g, ',')",
        _UIP_DECIMAL_TESTS + "groups the whole part in thousands and keeps the fraction exactly",
    ),
    _uip(
        2,
        "a correcting line loses its minus sign once grouped",
        _UIP_DECIMAL,
        "  return `${sign}${whole",
        "  return `${whole",
        _UIP_DECIMAL_TESTS + "keeps the sign of a correcting line",
    ),
    _uip(
        3,
        "grouping cuts the fraction to two places",
        _UIP_DECIMAL,
        "',')}${fraction}`\n}",
        "',')}${fraction.slice(0, 3)}`\n}",
        _UIP_DECIMAL_TESTS + "never rounds or pads: every decimal place the server sent survives",
    ),
    _uip(
        4,
        "the whole part goes through Number() on its way to the separators",
        _UIP_DECIMAL,
        "const [, sign = '', whole = '', fraction = ''] = match",
        "const [, sign = '', , fraction = ''] = match\n  const whole = String(Number(match[2]))",
        _UIP_DECIMAL_TESTS + "keeps digits a float would lose",
    ),
    _uip(
        5,
        "a string that is not a plain decimal is grouped by guesswork instead of shown as sent",
        _UIP_DECIMAL,
        "const PLAIN_DECIMAL = /^(-?)(\\d+)(\\.\\d+)?$/",
        "const PLAIN_DECIMAL = /(-?)(\\d+)(\\.\\d+)?/",
        _UIP_DECIMAL_TESTS + "returns anything that is not a plain decimal unchanged",
    ),
    _uip(
        6,
        "a breakdown amount is printed ungrouped again",
        _UIP_TABLE,
        "{row.currency} {groupDecimalDigits(row.amount)}",
        "{row.currency} {row.amount}",
        _UIP_TABLE_TESTS + "keeps every column and every figure, the tag beside its code",
    ),
    _uip(
        7,
        "the tax column is left ungrouped while the amount is grouped",
        _UIP_TABLE,
        "{groupDecimalDigits(row.tax_amount)}",
        "{row.tax_amount}",
        _UIP_TABLE_TESTS
        + "groups the tax column in thousands as well as the amount (polish pass P4)",
    ),
    # P1: the charts draw at their measured width, at 1:1, and resize without replaying.
    _uip(
        8,
        "the measurement is discarded, so every chart draws at 720 units and scales its labels",
        _UIP_WIDTH,
        "const next = Math.round(element.clientWidth)",
        "const next = 0",
        _UIP_CHART_TESTS
        + "uses the measured width, so one unit is one pixel and the labels keep their size",
    ),
    _uip(
        9,
        "the chart is measured once and never again after its box resizes",
        _UIP_WIDTH,
        "const observer = new ResizeObserver(measure)",
        "const observer = new ResizeObserver(() => {})",
        _UIP_CHART_TESTS + "follows a resize of its box, not only the first measurement",
    ),
    _uip(
        10,
        "the trend chart draws narrower than the stylesheet minimum",
        _UIP_TREND,
        "const WIDTH = Math.max(MIN_WIDTH, measuredWidth ?? FALLBACK_WIDTH)",
        "const WIDTH = measuredWidth ?? FALLBACK_WIDTH",
        _UIP_CHART_TESTS
        + "never draws narrower than the stylesheet minimum, below which the card scrolls",
    ),
    _uip(
        11,
        "a narrow trend chart still crowds six date labels onto its axis",
        _UIP_TREND,
        "const maxDateLabels = Math.max(2, Math.min(6, "
        "Math.floor(PLOT_WIDTH / PX_PER_DATE_LABEL)))",
        "const maxDateLabels = 6",
        _UIP_CHART_TESTS
        + "spaces the date labels by the plot width: fewer in a narrow box, at most six apart",
    ),
    _uip(
        12,
        "the line is keyed by its geometry again, so a resize remounts it and replays the draw-in",
        _UIP_TREND,
        "<path key={`${series}#${index}`} className={styles.line}",
        "<path key={segment} className={styles.line}",
        _UIP_CHART_TESTS
        + "keeps the drawn line mounted through a resize, so its draw-in does not replay",
    ),
    _uip(
        13,
        "the area is keyed by its geometry again, so every resize remounts it",
        _UIP_TREND,
        "<path key={`${series}#${index}`} className={styles.area}",
        "<path key={area} className={styles.area}",
        _UIP_CHART_TESTS + "keeps the shaded area mounted through a resize as well",
    ),
    _uip(
        14,
        "the forecast chart's box is never measured",
        _UIP_FORECAST,
        "<div className={styles.wrapper} ref={wrapperRef}>",
        "<div className={styles.wrapper}>",
        _UIP_CHART_TESTS
        + "draws the forecast chart at the measured width too, and never below the minimum",
    ),
    _uip(
        15,
        "the forecast chart draws narrower than the stylesheet minimum",
        _UIP_FORECAST,
        "const WIDTH = Math.max(MIN_WIDTH, measuredWidth ?? FALLBACK_WIDTH)",
        "const WIDTH = measuredWidth ?? FALLBACK_WIDTH",
        _UIP_CHART_TESTS
        + "draws the forecast chart at the measured width too, and never below the minimum",
    ),
    # P1: the Reviews layout no longer clips the channel table; the rating stays top-right.
    _uip(
        16,
        "the review panels go back to the auto-fit grid that clipped the channel table",
        _UIP + "features/reviews/ReviewSummary.module.css",
        "  grid-template-columns: minmax(0, 1fr);\n  gap: var(--space-4);",
        "  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));\n  gap: var(--space-4);",
        _UIP_STYLES
        + "puts the review panels side by side only from 1280px, one per row below it (P1)",
    ),
    _uip(
        17,
        "the review panels share a row from 1024px, where the channel table does not fit its half",
        _UIP + "features/reviews/ReviewSummary.module.css",
        "@media (min-width: 1280px) {\n  .panels {",
        "@media (min-width: 1024px) {\n  .panels {",
        _UIP_STYLES
        + "puts the review panels side by side only from 1280px, one per row below it (P1)",
    ),
    _uip(
        18,
        "a review card's header wraps again, dropping the rating onto a line of its own",
        _UIP + "features/reviews/ReviewCard.module.css",
        "  display: grid;\n  grid-template-columns: minmax(0, 1fr) auto;\n  align-items: start;\n",
        "  display: flex;\n  flex-wrap: wrap;\n  align-items: flex-start;\n"
        "  justify-content: space-between;\n",
        _UIP_STYLES
        + f"keeps a review card{_Q}s rating top-right in a header that cannot wrap (P1)",
    ),
    # P2: titles, measure and heading sizes.
    _uip(
        19,
        "the header's area title shows below 640px again, truncated to a few letters",
        _UIP + "components/layout/Header.module.css",
        "  .title {\n    display: none;\n  }",
        "  .title {\n    display: block;\n  }",
        _UIP_STYLES + f"hides the header{_Q}s area title below 640px, where it truncated (P2)",
    ),
    _uip(
        20,
        "a page description runs the full width of the page again",
        _UIP + "components/ui/SectionHeader.module.css",
        "  max-width: 75ch;\n",
        "",
        _UIP_STYLES + "caps a page description at a readable 75ch (P2)",
    ),
    _uip(
        21,
        "the dashboard's section titles go back a step smaller than every other page's",
        _UIP + "pages/DashboardPage.module.css",
        "  font-size: var(--text-xl);\n  font-weight: var(--weight-semibold);",
        "  font-size: var(--text-lg);\n  font-weight: var(--weight-semibold);",
        _UIP_STYLES + f"sets the dashboard{_Q}s section titles at SectionHeader{_Q}s size (P2)",
    ),
    # P3: loading and empty states, and the booking search.
    _uip(
        22,
        "an empty date input's prompt is drawn in the text colour, so it looks filled in",
        _UIP + "components/ui/Form.module.css",
        ".input[type='date'][value='']::-webkit-datetime-edit {\n"
        "  color: var(--color-text-subtle);",
        ".input[type='date'][value='']::-webkit-datetime-edit {\n  color: var(--color-text);",
        _UIP_STYLES + f"draws an empty date input{_Q}s prompt in the placeholder colour (P3)",
    ),
    _uip(
        23,
        "the browser's own clear button returns beside the bar's Clear",
        _UIP + "features/bookings/BookingFilters.module.css",
        ".input::-webkit-search-cancel-button {\n  appearance: none;",
        ".input::-webkit-search-cancel-button {\n  appearance: auto;",
        _UIP_STYLES + f"removes the browser{_Q}s own clear button from the booking search (P3)",
    ),
    _uip(
        24,
        "the loading sentence is no longer announced as a status",
        _UIP_DASHBOARD,
        '<p className={styles.srOnly} role="status">',
        "<p className={styles.srOnly}>",
        _UIP_DASHBOARD_TESTS
        + "shows the two trend charts as skeletons and announces the wait as a status "
        "(polish pass P3)",
    ),
    _uip(
        25,
        "the dashboard loads with no chart skeletons under its skeleton tiles",
        _UIP_DASHBOARD,
        "{['occupancy', 'revenue'].map((chart) => (",
        "{[].map((chart) => (",
        _UIP_DASHBOARD_TESTS
        + "shows the two trend charts as skeletons and announces the wait as a status "
        "(polish pass P3)",
    ),
    # P4/P5: names set in the interface face.
    _uip(
        26,
        "category codes go back to monospace",
        _UIP + "features/analytics/BreakdownTable.module.css",
        ".code {\n  font-family: var(--font-sans);",
        ".code {\n  font-family: var(--font-mono, monospace);",
        _UIP_STYLES + "sets category codes in the interface face, not monospace (P4)",
    ),
    _uip(
        27,
        "insight metric names go back to monospace",
        _UIP + "features/intelligence/InsightList.module.css",
        "  color: var(--color-text-muted);\n  font-family: var(--font-sans);",
        "  color: var(--color-text-muted);\n  font-family: var(--font-mono);",
        _UIP_STYLES + "sets insight metric names as field labels in the interface face (P5)",
        note=(
            "Re-anchored by the light and dark themes (stage TH, 2026-12-18), which set no label "
            "in capitals: the anchor no longer includes `text-transform: uppercase`."
        ),
    ),
    # P5: the method caption and its disclosure.
    _uip(
        28,
        "the caption shows the bare model name, no longer saying it is the method",
        _UIP_INTELLIGENCE,
        "        Method: <span className={styles.modelName}>",
        "        <span className={styles.modelName}>",
        _UIP_INTELLIGENCE_TESTS
        + "names the method on one caption line, its explanation behind a disclosure "
        "(polish pass P5)",
    ),
    _uip(
        29,
        "the disclosure loses its 'How this is computed' summary",
        _UIP_INTELLIGENCE,
        "        <summary className={styles.methodSummary}>How this is computed</summary>\n",
        "",
        _UIP_INTELLIGENCE_TESTS
        + "names the method on one caption line, its explanation behind a disclosure "
        "(polish pass P5)",
    ),
    _uip(
        30,
        "the methodology the server sent is dropped from the page",
        _UIP_INTELLIGENCE,
        "<p className={styles.methodText}>{detail}</p>",
        "<p className={styles.methodText}>{null}</p>",
        _UIP_INTELLIGENCE_TESTS
        + f"keeps every word of the server{_Q}s methodology, inside the disclosure",
    ),
]


# --- NGX (2026-11-29): nginx claimed once, in frontend/Dockerfile; Node held at 24.21.0 --------
#
# Dependabot PR #3's nginx bump could not pass without editing ci.yml (a fingerprinted input), so
# the claim moved into the Dockerfile and CI reads it with scripts/dockerfile_pins.py. Each
# mutation weakens the extractor, puts a version back into ci.yml, or moves a pin it must not.

_NGX_SCRIPT = "scripts/dockerfile_pins.py"
_NGX_CI = ".github/workflows/ci.yml"
_NGX_DOCKERFILE = "frontend/Dockerfile"
_NGX_TESTS = "tests/backend/test_dockerfile_pins.py::"
_NGX_SBOM = "tests/backend/test_ci_sbom.py::"
_NGX_REFUSES = _NGX_TESTS + "test_a_missing_ambiguous_malformed_or_unpinned_declaration_refuses"


def _ngx(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """The nginx claim is weakened, repeated in ci.yml, or a pin moves; a pytest test must fail."""
    return Mutation(f"NGX-M{number}", "NGX", breaks, one(path, old, new), (killer,))


STAGE_NGINX_PIN = [
    _ngx(
        1,
        "a claim from another release line than the pinned tag's is accepted",
        _NGX_SCRIPT,
        '    if image.group("series") != version.group("series"):',
        "    if False:",
        _NGX_REFUSES,
    ),
    _ngx(
        2,
        "a FROM with a shortened digest counts as pinned",
        _NGX_SCRIPT,
        '-alpine@sha256:[0-9a-f]{64} AS runtime\\s*$"',
        '-alpine@sha256:[0-9a-f]+ AS runtime\\s*$"',
        _NGX_REFUSES,
    ),
    _ngx(
        3,
        "a repeated declaration is accepted, so which one CI reads is a matter of order",
        _NGX_SCRIPT,
        "    if len(claims) != 1:",
        "    if not claims:",
        _NGX_REFUSES,
    ),
    _ngx(
        4,
        "a version with a suffix, or more than three parts, is accepted as the claim",
        _NGX_SCRIPT,
        'VERSION = re.compile(r"^(?P<series>\\d+\\.\\d+)\\.\\d+$")',
        'VERSION = re.compile(r"^(?P<series>\\d+\\.\\d+)\\.\\d+")',
        _NGX_REFUSES,
    ),
    _ngx(
        5,
        "a refusal exits 0, so CI would carry on with an empty claim",
        _NGX_SCRIPT,
        '        print(f"dockerfile_pins: {path}: {error}", file=sys.stderr)\n        return 2',
        '        print(f"dockerfile_pins: {path}: {error}", file=sys.stderr)\n        return 0',
        _NGX_TESTS + "test_the_command_prints_the_version_alone_or_refuses_with_status_2",
    ),
    _ngx(
        6,
        "the image check compares against a version written into ci.yml again",
        _NGX_CI,
        '          [ "$got" = "$expected" ] || {',
        '          [ "$got" = "1.31.10" ] || {',
        _NGX_TESTS + "test_ci_repeats_no_nginx_version_and_reads_the_claim_from_the_dockerfile",
    ),
    _ngx(
        7,
        "the SBOM check is handed a version written into ci.yml again",
        _NGX_CI,
        '          check frontend "$out/frontend-a.cdx.json" "$nginx"',
        '          check frontend "$out/frontend-a.cdx.json" 1.31.10',
        _NGX_SBOM + "test_every_check_runs_on_the_real_sboms",
    ),
    _ngx(
        8,
        "an empty claim reaches the SBOM check instead of stopping the step",
        _NGX_CI,
        '          [ -n "$nginx" ] || { echo "::error::frontend/Dockerfile claims no '
        'nginx version"; exit 1; }\n',
        "",
        _NGX_SBOM + "test_every_check_runs_on_the_real_sboms",
    ),
    _ngx(
        9,
        "the Dockerfile claims a version its pinned digest does not ship",
        _NGX_DOCKERFILE,
        "ARG PINNED_NGINX_VERSION=1.31.10",
        "ARG PINNED_NGINX_VERSION=1.31.9",
        _NGX_TESTS + "test_the_dockerfile_claims_the_version_its_pinned_digest_ships",
    ),
    _ngx(
        10,
        "the build stage takes Dependabot's Node 26, which the owner declined",
        _NGX_DOCKERFILE,
        "FROM node:24-alpine@",
        "FROM node:26-alpine@",
        _NGX_TESTS + "test_node_is_24_21_0_in_the_image_and_in_every_setup_node",
    ),
    _ngx(
        11,
        "the dependency scan's Node drifts from the image's",
        ".github/workflows/dependency-audit.yml",
        "          node-version: '24.21.0'",
        "          node-version: '26.13.1'",
        _NGX_TESTS + "test_node_is_24_21_0_in_the_image_and_in_every_setup_node",
    ),
]

# --- PYD (2026-11-29): the python-backend update, and Node 24 kept ----------------------------
#
# The owner kept Node 24 when Dependabot proposed 26 (PRs #3 and #11). Closing a grouped pull
# request does not stop the next one, so `.github/dependabot.yml` ignores Node majors for the
# frontend image. Each mutation weakens or widens that rule; the config test must fail.

_PYD_CONFIG = ".github/dependabot.yml"
_PYD_KILLER = (
    "tests/backend/test_dependabot_config.py::test_node_majors_are_ignored_for_the_frontend_image"
)
_PYD_RULE = (
    "    ignore:\n"
    "      - dependency-name: node\n"
    '        update-types: ["version-update:semver-major"]\n'
)
_PYD_NOTE = (
    "Changed 2026-12-05, when the config gained three more ignore rules (stage DBI): the killer "
    "was renamed from test_node_majors_are_ignored_for_the_frontend_image_and_nothing_else_is, "
    "since the whole mapping is now held by DBI's test, and still holds the Node rule exactly."
)


def _pyd(number: int, breaks: str, old: str, new: str, *, note: str = _PYD_NOTE) -> Mutation:
    """The Node-major ignore rule is removed, narrowed or widened; a pytest test must fail."""
    return Mutation(
        f"PYD-M{number}", "PYD", breaks, one(_PYD_CONFIG, old, new), (_PYD_KILLER,), note=note
    )


STAGE_PYTHON_BACKEND_UPDATE = [
    _pyd(1, "the rule is gone, so Dependabot proposes Node 26 again", _PYD_RULE, ""),
    _pyd(
        2,
        "only minor updates are ignored, so the Node major still arrives",
        '      - dependency-name: node\n        update-types: ["version-update:semver-major"]\n',
        '      - dependency-name: node\n        update-types: ["version-update:semver-minor"]\n',
        note=_PYD_NOTE + " Its anchor now includes the Node line: the bare update type is no "
        "longer unique in the file.",
    ),
    _pyd(
        3,
        "every frontend image's major is ignored, nginx's included",
        "      - dependency-name: node\n",
        '      - dependency-name: "*"\n',
    ),
]

# --- SA21 (2026-11-29): none of the calls SQLAlchemy 2.1 deprecates -------------------------------
#
# Result.tuples() and Select.distinct(<expression>) still work under 2.1, so only the source scan
# in tests/backend/test_sqlalchemy_21_api.py notices one coming back.

_SA21_TESTS = "tests/backend/test_sqlalchemy_21_api.py::"

STAGE_SQLALCHEMY_21 = [
    Mutation(
        "SA21-M1",
        "SA21",
        "a repository calls the deprecated Result.tuples() again",
        one(
            "backend/app/repositories/pricing.py",
            "        ).all()\n        return {\n            room_id: (code, base_price, currency)",
            "        ).tuples().all()\n"
            "        return {\n"
            "            room_id: (code, base_price, currency)",
        ),
        (f"{_SA21_TESTS}test_no_result_tuples",),
    ),
    Mutation(
        "SA21-M2",
        "SA21",
        "DISTINCT ON is generated by the deprecated distinct(<expression>) again",
        one(
            "backend/app/repositories/ml_prediction.py",
            "            .ext(\n                distinct_on(\n",
            "            .distinct(\n                (\n",
        ),
        (f"{_SA21_TESTS}test_distinct_on_is_the_postgresql_extension",),
    ),
]


# --- R2.4: the 7-, 14- and 28-day models served, one per horizon ---------------------------------
#
# Each mutation takes back one guarantee the stage made, and a test of the stage must notice:
# the table of served models, the feature window, the inputs a horizon model needs, the store's
# per-model claims and probe checks, the on-the-books read at the model's OWN cutoff, accuracy
# and drift seeing only their own horizon, the image builder's claims check, and the screen.

_R24_SERVING = "backend/app/ml/serving.py"
_R24_STORE = "backend/app/ml/artifact_store.py"
_R24_SERVICE = "backend/app/services/ml_serving.py"
_R24_UNIT = "tests/backend/test_multi_horizon_serving.py::"
_R24_API = "tests/integration/test_multi_horizon_serving_api.py::"

STAGE_R24 = [
    Mutation(
        "R2.4-M1",
        "R2.4",
        "the 28-day model is dropped from the table of served models",
        one(
            _R24_SERVING,
            "        for model in (APPROVED_MODEL, APPROVED_MODEL_H14, APPROVED_MODEL_H28)\n",
            "        for model in (APPROVED_MODEL, APPROVED_MODEL_H14)\n",
        ),
        (f"{_R24_UNIT}test_exactly_three_horizons_are_served_one_model_each",),
    ),
    Mutation(
        "R2.4-M2",
        "R2.4",
        "the feature window ignores the rolling windows and stops at the longest lag",
        one(
            _R24_SERVING,
            "        reach.extend(self.forecast_horizon_days + window - 1"
            " for window in self.rolling_windows)\n",
            "",
        ),
        (f"{_R24_UNIT}test_the_window_reaches_the_longest_input_and_ends_at_the_cutoff",),
    ),
    Mutation(
        "R2.4-M3",
        "R2.4",
        "a gap in a rolling window is no longer insufficient history",
        one(
            _R24_SERVING,
            "    missing = sorted(name for name, value in {**lags, **rolling}.items()"
            " if value is None)\n",
            "    missing = sorted(name for name, value in {**lags}.items() if value is None)\n",
        ),
        (f"{_R24_UNIT}test_a_gap_in_a_rolling_window_is_insufficient_history",),
    ),
    Mutation(
        "R2.4-M4",
        "R2.4",
        "a missing on-the-books count is silently taken as zero",
        (
            Edit(
                _R24_SERVING,
                "        if on_books_room_nights is None or on_books_room_nights < 0:\n",
                "        if False:\n",
            ),
            Edit(
                _R24_SERVING,
                '        available["on_books_room_nights_at_cutoff"] = on_books_room_nights\n',
                '        available["on_books_room_nights_at_cutoff"] = on_books_room_nights or 0\n',
            ),
        ),
        (f"{_R24_UNIT}test_on_the_books_is_required_and_zero_is_a_value",),
    ),
    Mutation(
        "R2.4-M5",
        "R2.4",
        "a horizon model is probed on the 7-day model's nine-column grid",
        one(
            _R24_STORE,
            "    if model.probe_grid == PROBE_GRID_MODEL_COLUMNS:\n",
            "    if False:\n",
        ),
        (f"{_R24_UNIT}test_each_horizon_model_loads_once_and_predicts",),
    ),
    Mutation(
        "R2.4-M6",
        "R2.4",
        "the store checks one claim instead of the model's whole claims block",
        one(
            _R24_STORE,
            "        {key: claims.get(key) for key in model.expected_claims}"
            " == dict(model.expected_claims),\n",
            '        {key: claims.get(key) for key in ("serving_enabled",)}'
            ' == {"serving_enabled": False},\n',
        ),
        (f"{_R24_UNIT}test_a_horizon_artifact_with_an_edited_claim_is_refused",),
    ),
    Mutation(
        "R2.4-M7",
        "R2.4",
        "on-the-books is read at the 7-day cutoff whatever the model's horizon",
        one(
            _R24_SERVICE,
            "                hotel.id, target_date, target_date, model.forecast_horizon_days\n",
            "                hotel.id, target_date, target_date, 7\n",
        ),
        (f"{_R24_API}test_a_horizon_request_is_served_by_that_horizons_model",),
        needs_database=True,
    ),
    Mutation(
        "R2.4-M8",
        "R2.4",
        "the service always resolves the 7-day model, whatever horizon was asked",
        one(
            _R24_SERVICE,
            "            model = approved_model_for(horizon_days)\n",
            "            model = approved_model_for(7)\n",
        ),
        ("tests/backend/test_ml_serving.py::test_the_service_never_hands_the_store_a_path",),
    ),
    Mutation(
        "R2.4-M9",
        "R2.4",
        "accuracy scores every horizon's predictions against one model",
        one(
            "backend/app/services/ml_accuracy.py",
            "            if candidate.forecast_horizon_days == model.forecast_horizon_days\n",
            "            if True\n",
        ),
        (f"{_R24_UNIT}test_accuracy_scores_only_the_requested_horizons_predictions",),
    ),
    Mutation(
        "R2.4-M10",
        "R2.4",
        "drift counts the 14- and 28-day predictions as out-of-scope 7-day ones",
        one(
            "backend/app/services/ml_drift.py",
            "            if row.forecast_horizon_days == APPROVED_MODEL.forecast_horizon_days\n",
            "            if True\n",
        ),
        (f"{_R24_UNIT}test_drift_observes_only_the_7_day_models_predictions",),
    ),
    Mutation(
        "R2.4-M11",
        "R2.4",
        "the accuracy path passes an unserved horizon through",
        one(
            "backend/app/services/ml_performance.py",
            "        if horizon_days not in SERVED_HORIZONS_DAYS:\n",
            "        if False:\n",
        ),
        (f"{_R24_UNIT}test_the_accuracy_path_refuses_an_unserved_horizon_and_passes_a_served_one",),
    ),
    Mutation(
        "R2.4-M12",
        "R2.4",
        "the image builder stops comparing the horizon model's claims",
        one(
            "ml/pipelines/build_production_horizon_artifact.py",
            '    checks.equal("claims", dict(CLAIMS), dict(claims))\n',
            "",
        ),
        (f"{_R24_UNIT}test_the_production_builder_refuses_a_record_it_does_not_reproduce[claims]",),
    ),
    Mutation(
        "R2.4-M13",
        "R2.4",
        "the 7-day request names a horizon again",
        one(
            "frontend/src/services/ml/mlService.ts",
            "        ...(horizonDays === undefined ? {} : { horizon_days: horizonDays }),\n",
            "        horizon_days: horizonDays ?? 7,\n",
        ),
        (f"{ANALYTICS_TESTS}::asks the model for one explicit day and does not send a horizon",),
        runner=Runner.VITEST,
    ),
    Mutation(
        "R2.4-M14",
        "R2.4",
        "the panel shows the 7-day answer whatever horizon is chosen",
        one(
            "frontend/src/features/analytics/DemandForecastPanel.tsx",
            "  const shown = horizon === 7 ? { outcome, isLoading } : longer\n",
            "  const shown = { outcome, isLoading }\n",
        ),
        (
            f"{ANALYTICS_TESTS}::"
            "asks the 14-day model about the same day and names the model that answered",
        ),
        runner=Runner.VITEST,
    ),
    Mutation(
        "R2.4-M15",
        "R2.4",
        "the screen stops offering the 28-day model",
        one(
            "frontend/src/types/ml.ts",
            "export const SERVED_HORIZONS = [7, 14, 28] as const\n",
            "export const SERVED_HORIZONS = [7, 14] as const\n",
        ),
        (f"{ANALYTICS_TESTS}::offers 7, 14 and 28 days, with 7 chosen and asked first",),
        runner=Runner.VITEST,
    ),
]


# --- CL: the closure decisions of 2026-12-01 recorded, and reported honestly ----------------------

_CL_TESTS = "tests/backend/test_decision_records.py::"

STAGE_CLOSURE = [
    Mutation(
        "CL-M1",
        "CL",
        "the closure audit stops saying a closed row is never counted as built",
        one(
            "docs/project-closure-audit.md",
            "decision with its reason. A closed row is counted as resolved, never as built.\n",
            "decision with its reason.\n",
        ),
        (f"{_CL_TESTS}test_the_audits_report_implemented_and_resolved_apart",),
    ),
    Mutation(
        "CL-M2",
        "CL",
        "a brief decided on 2026-12-01 loses the date of its decision",
        one(
            "docs/roadmap-v2.0-execution.md",
            "- **Date:** 2026-12-01.\n- **Outcome:** **Closed.** Stage 7.15",
            "- **Outcome:** **Closed.** Stage 7.15",
        ),
        (f"{_CL_TESTS}test_every_brief_decided_on_2026_12_01_carries_a_whole_record",),
    ),
    Mutation(
        "CL-M3",
        "CL",
        "the README's current state drops the implemented and resolved figures",
        one(
            "README.md",
            " and R2.4; every roadmap decision taken (implemented 59 / 71, resolved 71 / 71)**",
            " and R2.4**",
        ),
        (f"{_CL_TESTS}test_the_audits_report_implemented_and_resolved_apart",),
    ),
]


# --- DBI (2026-12-05): the updates the owner declined stay declined -------------------------------
#
# Dependabot re-proposed anthropic 2.x, the frontend majors and Python 3.15 a day after the owner
# closed them (PRs #21-#25), because a closed grouped pull request does not stop the next one.
# `.github/dependabot.yml` now ignores each; every mutation removes, widens or narrows one rule.
# M5-M7 (2026-12-06) hold the vitest and @vitest/coverage-v8 minor rules added after PR #32.

_DBI_KILLER = (
    "tests/backend/test_dependabot_config.py::"
    "test_the_declined_updates_are_ignored_and_nothing_else_is"
)


def _dbi(number: int, breaks: str, old: str, new: str) -> Mutation:
    """An ignore rule for a declined update is removed, narrowed or widened; pytest must fail."""
    return Mutation(f"DBI-M{number}", "DBI", breaks, one(_PYD_CONFIG, old, new), (_DBI_KILLER,))


STAGE_DEPENDABOT_IGNORES = [
    _dbi(
        1,
        "the anthropic rule is gone, so Dependabot proposes anthropic 2.x again",
        "    ignore:\n"
        "      - dependency-name: anthropic\n"
        '        update-types: ["version-update:semver-major"]\n',
        "",
    ),
    _dbi(
        2,
        "every backend package's major is ignored, not only anthropic's",
        "      - dependency-name: anthropic\n",
        '      - dependency-name: "*"\n',
    ),
    _dbi(
        3,
        "only React's major is ignored, so TypeScript 7 and Vite 8 arrive again",
        '      - dependency-name: "*"\n',
        "      - dependency-name: react\n",
    ),
    _dbi(
        4,
        "only Python majors are ignored, so the 3.15 image arrives again",
        '        update-types: ["version-update:semver-major", "version-update:semver-minor"]\n',
        '        update-types: ["version-update:semver-major"]\n',
    ),
    # 2026-12-06: vitest and @vitest/coverage-v8 stay on 5.0.x (PRs #5, #29 and #32).
    _dbi(
        5,
        "the vitest rule is gone, so Dependabot proposes vitest 5.1 again",
        '      - dependency-name: vitest\n        update-types: ["version-update:semver-minor"]\n',
        "",
    ),
    _dbi(
        6,
        "the coverage-v8 rule is gone, so Dependabot proposes @vitest/coverage-v8 5.1 again",
        '      - dependency-name: "@vitest/coverage-v8"\n'
        '        update-types: ["version-update:semver-minor"]\n',
        "",
    ),
    _dbi(
        7,
        "vitest's patches are ignored too, though nobody declined them",
        '      - dependency-name: vitest\n        update-types: ["version-update:semver-minor"]\n',
        "      - dependency-name: vitest\n"
        '        update-types: ["version-update:semver-minor", "version-update:semver-patch"]\n',
    ),
]

# --- OB (2026-12-07): the "Obsidian & bioluminescence" restyle keeps its safeguards -------------
#
# A styling-only pass: cyan primary, amber accent, smoked glass, floating filter bars, recessed
# fields and hover lifts (docs/ui-redesign.md §7). Every mutation below undoes one safeguard the
# restyle depends on: ink (not white) on a cyan fill, a lift kept to hovering pointers and
# stopped under reduced motion, a solid fallback behind the glass, and the focus outline beside
# the glow. Held by their source (`src/styles/obsidian.node.test.ts`), as UI-P's are.
#
# Re-pinned by the light and dark themes (stage TH, 2026-12-18), which replaced that look and
# that test: each mutation now takes back the same safeguard as the themes keep it, and
# `src/styles/themes.node.test.ts` catches it. Each note says what moved.

_OB = "frontend/src/"
_OB_TESTS = "src/styles/themes.node.test.ts::"
_OB_REPIN = (
    "Re-pinned by the light and dark themes (stage TH, 2026-12-18), which removed the cyan fill, "
    "the glass, the lift and the glow, and obsidian.node.test.ts with them: "
)
_OB_PRIMARY = "pairs every primary fill with the text colour made for it"


def _ob(
    number: int, breaks: str, path: str, old: str, new: str, killer: str, *, note: str
) -> Mutation:
    """One safeguard of the restyle is undone; the stylesheet test written for it must fail."""
    return Mutation(
        f"OB-M{number}",
        "OB",
        breaks,
        one(_OB + path, old, new),
        (killer,),
        runner=Runner.VITEST,
        note=_OB_REPIN + note,
    )


STAGE_OBSIDIAN = [
    _ob(
        1,
        "the primary button's label takes the page's text colour, not the one made for its fill: "
        "2.9:1 on the light theme's blue, 4.3:1 on the dark one's",
        "components/ui/Button.module.css",
        "  background: var(--color-primary);\n  color: var(--color-on-primary);\n",
        "  background: var(--color-primary);\n  color: var(--color-text);\n",
        _OB_TESTS + _OB_PRIMARY,
        note="white is now the fill's own text colour in both themes, so the break sets the "
        "page's text colour on it instead.",
    ),
    _ob(
        2,
        "the chosen dashboard period sets white text on the light theme's white control, 1:1",
        "features/dashboard/PeriodSelector.module.css",
        ".input:checked + .optionLabel {\n  background: var(--color-control);\n"
        "  color: var(--color-text);",
        ".input:checked + .optionLabel {\n  background: var(--color-control);\n"
        "  color: var(--color-text-inverse);",
        _OB_TESTS
        + "lifts the chosen option of every switch onto its track, in the text measured on it",
        note="the chosen period is no longer a primary fill but a control lifted onto its track; "
        "the break sets white text on that control.",
    ),
    _ob(
        3,
        "the skip link's label takes the page's text colour, not the one made for its fill",
        "components/layout/AppShell.module.css",
        "  background: var(--color-primary);\n  color: var(--color-on-primary);\n",
        "  background: var(--color-primary);\n  color: var(--color-text);\n",
        _OB_TESTS + _OB_PRIMARY,
        note="as OB-M1: the break sets the page's text colour on the fill.",
    ),
    _ob(
        4,
        "a room card's hover applies on every device, touch screens included, where it sticks "
        "after a tap",
        "features/rooms/RoomCards.module.css",
        "@media (hover: hover) {",
        "@media all {",
        _OB_TESTS
        + "keeps every listing card hover to pointers that can hover, its edge and shadow the "
        "only change",
        note="the hover no longer lifts the card but darkens its edge and deepens its shadow; "
        "the same edit applies it on touch screens.",
    ),
    _ob(
        5,
        "the shared listing cards lift 6px on hover again, with or without reduced motion",
        "components/ui/DataTable.module.css",
        "  .card:hover {\n    border-color: var(--color-border-hover);",
        "  .card:hover {\n    transform: translateY(-6px);\n"
        "    border-color: var(--color-border-hover);",
        _OB_TESTS + "never moves or resizes a thing that is hovered or pressed",
        note="no card lifts any more, so there is no reduced-motion exception left to remove; "
        "the break brings the 6px lift back for everyone.",
    ),
    _ob(
        6,
        "a card blurs what is behind it again, the smoked glass back",
        "components/ui/Card.module.css",
        ".card {\n  background: var(--color-surface);",
        ".card {\n  background: var(--color-surface);\n"
        "  backdrop-filter: blur(20px) saturate(160%);",
        _OB_TESTS + "draws every panel solid: nothing blurred behind it, nothing glowing around it",
        note="the glass and its tokens are gone, so the old edit would name an undefined token; "
        "the break puts the glass's blur back behind a card.",
    ),
    _ob(
        7,
        "a focused field loses its outline, left with only its border colour",
        "components/ui/Form.module.css",
        ".textarea:focus-visible {\n  outline: 2px solid var(--color-focus);\n",
        ".textarea:focus-visible {\n  outline: none;\n",
        _OB_TESTS + "keeps the outline on a focused field",
        note="the glow is gone; the same edit leaves a focused field marked by its border alone.",
    ),
]


# --- MR: market readiness -------------------------------------------------------------------------
#
# Each mutation takes back one guarantee Stage MR made, and a test written for it must notice:
# the rate policy's thresholds, band, direction and whole-unit rounding; the calendar pricing new
# bookings and availability quotes, and only a manager or owner changing it; the reset link's
# single use, expiry, hash at rest and the sign-out it forces; a request answer that never says
# whether an address has an account; one reset email per account per cooldown; the console
# mailer keeping links out of a production log; SMTP's verified STARTTLS, with no login sent
# without it; the Docker job counting every migration in the image;
# OpenRouter's key rule and its refusal of proxies and redirects; booking and guest search; and
# the screens, which book without a price, never create a guest twice, offer only the next step
# at the front desk, send weekdays only when some are left out, and ask for a link without
# cookies.

_MR_RATE = "backend/app/services/rate.py"
_MR_PRICING = "backend/app/services/pricing.py"
_MR_RESET = "backend/app/services/password_reset.py"
_MR_EMAIL = "backend/app/notifications/email.py"
_MR_OPENROUTER = "backend/app/llm/providers/openrouter_provider.py"
_MR_BOOKINGS = "backend/app/repositories/booking.py"
_MR_POLICY = "tests/backend/test_rate_policy.py::"
_MR_MAIL = "tests/backend/test_email_backend.py::"
_MR_ROUTER = "tests/backend/test_openrouter_provider.py::"
_MR_RATES_API = "tests/integration/test_rates_api.py::"
_MR_RESET_API = "tests/integration/test_password_reset_api.py::"
_MR_SEARCH_API = "tests/integration/test_booking_search_api.py::"
_MR_NEW_BOOKING = "src/features/newBooking/newBooking.test.tsx::"
_MR_DESK = "src/features/frontDesk/frontDesk.test.tsx::"
_MR_RATES = "src/features/rates/rates.test.tsx::"
_MR_LINK = "if row is None or row.used_at is not None or row.expires_at <= now:"
_MR_RESET_PAGE = "frontend/src/pages/ResetPasswordPage.tsx"
_MR_RESET_SCREEN = "src/session/passwordReset.test.tsx::"
_MR_WORDING = "src/pages/wording.node.test.ts::"
_MR_BOOKING_SERVICE = "backend/app/services/booking.py"
_MR_STATUS_ACTIONS = "frontend/src/features/bookings/StatusActions.tsx"
_MR_ARRIVAL_API = "tests/integration/test_arrival_day.py::"
_MR_BOOKING_PAGE = "src/features/bookings/mutations.test.tsx::"
_MR_OPENER = "urllib.request.ProxyHandler({}), _RefuseRedirects(), *handlers"


def _mr(number: int, breaks: str, path: str, old: str, new: str, *killers: str) -> Mutation:
    """One guarantee of Stage MR is taken back; a test written for it must fail."""
    return Mutation(
        f"MR-M{number}",
        "MR",
        breaks,
        one(path, old, new),
        killers,
        runner=Runner.VITEST if path.startswith("frontend/") else Runner.PYTEST,
        needs_database=any(killer.startswith("tests/integration/") for killer in killers),
    )


STAGE_MR = [
    _mr(
        1,
        "a night exactly 90% booked is no longer nearly sold out",
        _MR_RATE,
        'if occupancy >= decimal.Decimal("0.90"):',
        'if occupancy > decimal.Decimal("0.90"):',
        _MR_POLICY + "test_nearly_sold_out_raises_by_twenty_percent",
    ),
    _mr(
        2,
        "a night exactly 75% booked is no longer strong demand",
        _MR_RATE,
        'if occupancy >= decimal.Decimal("0.75"):',
        'if occupancy > decimal.Decimal("0.75"):',
        _MR_POLICY + "test_the_strong_demand_threshold_is_inclusive",
    ),
    _mr(
        3,
        "a night four days out is cut as if it were last minute",
        _MR_RATE,
        "if demand.days_until <= 3 and",
        "if demand.days_until <= 4 and",
        _MR_POLICY + "test_last_minute_needs_arrival_within_three_days",
    ),
    _mr(
        4,
        "Sunday night is raised as a weekend night",
        _MR_RATE,
        "weekday() in (4, 5) and",
        "weekday() in (4, 5, 6) and",
        _MR_POLICY + "test_sunday_is_not_a_weekend_night_for_this_rule",
    ),
    _mr(
        5,
        "a suggestion may leave the band of 70% to 150% of the base price",
        _MR_RATE,
        "        target = max(base_price * self.FLOOR, min(base_price * self.CEILING, target))\n",
        "",
        _MR_POLICY + "test_the_band_clamps_a_rule_that_would_go_past_it",
    ),
    _mr(
        6,
        "a rule that says raise suggests a cut for a night already priced above its target",
        _MR_RATE,
        "        if change > 0 and target <= current_rate:\n            return None\n",
        "",
        _MR_POLICY + "test_a_raise_is_never_suggested_when_the_night_is_already_priced_above_it",
    ),
    _mr(
        7,
        "a rule that says lower suggests a rise for a night already priced below its target",
        _MR_RATE,
        "        if change < 0 and target >= current_rate:\n            return None\n",
        "",
        _MR_POLICY + "test_a_cut_is_never_suggested_when_the_night_is_already_priced_below_it",
    ),
    _mr(
        8,
        "a suggestion keeps the cents of its arithmetic instead of whole currency units",
        _MR_RATE,
        "target.quantize(SUGGESTION_QUANTUM, rounding=decimal.ROUND_HALF_UP)",
        "target.quantize(MONEY_QUANTUM, rounding=decimal.ROUND_HALF_UP)",
        _MR_POLICY + "test_suggestions_are_whole_currency_units",
    ),
    _mr(
        9,
        "the pricing engine ignores the calendar and sells every night at the base price",
        _MR_PRICING,
        "        elif calendar_rate is not None:\n            amount = calendar_rate\n",
        "",
        _MR_POLICY + "test_a_night_the_calendar_sets_sells_at_the_calendar_rate",
    ),
    _mr(
        10,
        "the console mailer writes the reset link to a production log",
        _MR_EMAIL,
        'ConsoleMailer(include_body=settings.environment != "production")',
        "ConsoleMailer(include_body=True)",
        _MR_MAIL + "test_in_production_the_console_never_logs_the_body_or_the_address",
    ),
    _mr(
        11,
        "SMTP signs in and sends without upgrading the connection to TLS",
        _MR_EMAIL,
        "            if self._starttls:\n"
        "                # Named, never left to smtplib: its default context verifies nothing.\n"
        "                client.starttls(context=ssl.create_default_context())\n",
        "",
        _MR_MAIL + "test_smtp_upgrades_to_tls_then_logs_in_then_sends",
    ),
    _mr(
        12,
        "a failed send is logged with the exception's text, which can quote the server",
        _MR_EMAIL,
        "mask_address(message.to), type(exc).__name__",
        "mask_address(message.to), exc",
        _MR_MAIL + "test_a_failed_send_is_logged_by_type_and_swallowed",
    ),
    _mr(
        13,
        "the OpenRouter request, key and all, goes through any proxy the environment names",
        _MR_OPENROUTER,
        _MR_OPENER,
        "_RefuseRedirects(), *handlers",
        _MR_ROUTER + "test_the_opener_ignores_every_proxy_setting",
    ),
    _mr(
        14,
        "a redirect from OpenRouter is followed, re-sending the key elsewhere",
        _MR_OPENROUTER,
        _MR_OPENER,
        "urllib.request.ProxyHandler({}), *handlers",
        _MR_ROUTER + "test_a_redirect_is_refused_not_followed",
    ),
    _mr(
        15,
        "an enabled OpenRouter copilot starts without a key and fails on every question",
        "backend/app/core/config.py",
        'and self.llm_provider in ("anthropic", "openrouter")',
        'and self.llm_provider in ("anthropic",)',
        _MR_ROUTER + "test_an_enabled_openrouter_copilot_needs_a_key",
    ),
    _mr(
        16,
        "nights already past are offered rate suggestions",
        _MR_RATE,
        "start = max(date_from, today)",
        "start = date_from",
        _MR_RATES_API + "test_past_nights_get_no_suggestions",
    ),
    _mr(
        17,
        "a new booking is priced at the base price whatever the calendar says",
        _MR_PRICING,
        "daily_rates=calendar.get(room_id, {}),",
        "daily_rates={},",
        _MR_RATES_API + "test_a_new_booking_is_priced_from_the_calendar",
    ),
    _mr(
        18,
        "an availability quote ignores the calendar the booking will be priced from",
        "backend/app/services/availability.py",
        "daily_rates=calendar.get(entry.code, {}),",
        "daily_rates={},",
        _MR_RATES_API + "test_availability_quotes_the_stay_from_the_calendar",
    ),
    _mr(
        19,
        "staff may change the rates",
        "backend/app/api/v1/endpoints/rates.py",
        "require_role(HotelRole.MANAGER)",
        "require_role(HotelRole.STAFF)",
        _MR_RATES_API + "test_staff_may_read_the_calendar_but_not_change_it",
    ),
    _mr(
        20,
        "a reset link works again after it was used",
        _MR_RESET,
        _MR_LINK,
        "if row is None or row.expires_at <= now:",
        _MR_RESET_API + "test_the_link_works_once",
    ),
    _mr(
        21,
        "an expired reset link still sets a password",
        _MR_RESET,
        _MR_LINK,
        "if row is None or row.used_at is not None:",
        _MR_RESET_API + "test_an_expired_link_is_refused",
    ),
    _mr(
        22,
        "a reset leaves the account's browser sessions signed in",
        _MR_RESET,
        "            self._sessions.revoke_all_for_user(user.id, now)\n",
        "",
        _MR_RESET_API + "test_the_reset_revokes_every_cookie_session",
    ),
    _mr(
        23,
        "asking again leaves the earlier link working",
        _MR_RESET,
        "            self._tokens.retire_unused_for_user(user.id, now)\n"
        "            self._tokens.add(\n",
        "            self._tokens.add(\n",
        _MR_RESET_API + "test_asking_again_retires_the_earlier_link",
    ),
    _mr(
        24,
        "the link's secret itself is stored instead of its hash",
        _MR_RESET,
        "token_hash=hash_refresh_secret(secret),",
        "token_hash=secret,",
        _MR_RESET_API + "test_only_the_hash_of_the_link_is_stored",
    ),
    _mr(
        25,
        "asking for an address without an account answers differently, revealing it",
        "backend/app/api/v1/endpoints/auth.py",
        "    return Response(status_code=status.HTTP_202_ACCEPTED)\n",
        "    if message is None:\n"
        "        return Response(status_code=status.HTTP_404_NOT_FOUND)\n"
        "    return Response(status_code=status.HTTP_202_ACCEPTED)\n",
        _MR_RESET_API + "test_an_unknown_address_gets_the_same_answer_and_no_email",
    ),
    _mr(
        26,
        "a disabled account is sent a reset link",
        _MR_RESET,
        "if user is None or not user.is_active:\n            return None",
        "if user is None:\n            return None",
        _MR_RESET_API + "test_a_disabled_account_gets_the_same_answer_and_no_email",
    ),
    _mr(
        27,
        "an address typed with capitals finds no account",
        _MR_RESET,
        "get_by_email(email.strip().lower())",
        "get_by_email(email.strip())",
        _MR_RESET_API + "test_the_address_is_matched_whatever_its_case",
    ),
    _mr(
        28,
        "booking search no longer matches the booking reference",
        _MR_BOOKINGS,
        r'                Booking.reference.ilike(pattern, escape="\\"),' + "\n",
        "",
        _MR_SEARCH_API + "test_text_matches_the_guest_email_reference_and_channel_reference",
    ),
    _mr(
        29,
        "a % or _ typed into a search is a wildcard that matches everything",
        _MR_BOOKINGS,
        r'escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")',
        "escaped = text",
        _MR_SEARCH_API + "test_like_wildcards_in_the_text_are_literal",
    ),
    _mr(
        30,
        "guest search no longer matches the phone number",
        "backend/app/repositories/guest.py",
        r'                Guest.phone.ilike(pattern, escape="\\"),' + "\n",
        "",
        _MR_SEARCH_API + "test_guests_are_searched_by_name_email_and_phone",
    ),
    _mr(
        31,
        "the booking request states a price instead of leaving pricing to the server",
        "frontend/src/features/newBooking/stay.ts",
        "    guest_public_id: guestPublicId,\n",
        "    guest_public_id: guestPublicId,\n    total_amount: '0.00',\n",
        _MR_NEW_BOOKING
        + "builds a request that prices nothing and names every night of every room",
        _MR_NEW_BOOKING + "books an existing guest with one request and opens the booking",
    ),
    _mr(
        32,
        "a retried booking creates its new guest a second time",
        "frontend/src/pages/NewBookingPage.tsx",
        "        guestId = created.public_id\n"
        "        // From here on the guest exists: a retry must not create them twice.\n"
        "        setGuest({\n"
        "          kind: 'existing',\n"
        "          publicId: created.public_id,\n"
        "          name: `${created.first_name} ${created.last_name}`,\n"
        "        })\n",
        "        guestId = created.public_id\n",
        _MR_NEW_BOOKING + "creates a new guest first, and never twice when the booking is retried",
    ),
    _mr(
        33,
        "the front desk offers check-out to a guest staying on, an early departure it cannot price",
        "frontend/src/pages/FrontDeskPage.tsx",
        "booking.status === 'checked_in' && booking.check_out_date <= today",
        "booking.status === 'checked_in'",
        _MR_DESK + "offers the next ordinary step for each stay, and only that",
    ),
    _mr(
        34,
        "pending arrivals are left off the front desk",
        "frontend/src/features/frontDesk/useFrontDesk.ts",
        "statuses: ['pending', 'confirmed', 'checked_in'],",
        "statuses: ['confirmed', 'checked_in'],",
        _MR_DESK + "builds the three queries from one day and nothing else",
        _MR_DESK + f"asks the server for each list, dated by the hotel{_Q}s own today",
    ),
    _mr(
        35,
        "every rate change sends a weekday list, even when every weekday is chosen",
        "frontend/src/features/rates/RateChangeForm.tsx",
        "...(weekdays.length === ALL_WEEKDAYS.length ? {} : { weekdays: [...weekdays] }),",
        "weekdays: [...weekdays],",
        _MR_RATES + "sets a rate for a range on every night, without a weekday list",
    ),
    _mr(
        36,
        "the rate calendar can be moved into the past",
        "frontend/src/pages/RatesPage.tsx",
        "disabled={offset === 0}",
        "disabled={false}",
        _MR_RATES + "moves a fortnight at a time, never into the past",
    ),
    _mr(
        37,
        "asking for a reset link sends the browser's cookies",
        "frontend/src/services/auth/authService.ts",
        "body: { email },\n      anonymous: true,\n      withoutCookies: true,\n",
        "body: { email },\n      anonymous: true,\n",
        "src/session/passwordReset.test.tsx::"
        "sends the address alone, anonymously and without cookies",
    ),
    _mr(
        38,
        "Book is offered for a room type with nothing free",
        "frontend/src/features/availability/AvailabilityResults.tsx",
        "{bookHref !== undefined && type.available_count > 0 ? (",
        "{bookHref !== undefined ? (",
        "src/features/availability/availability.test.tsx::"
        "offers no booking for a room type with nothing free",
    ),
    _mr(
        39,
        "a guest is checked in, or marked a no-show, before the arrival day",
        _MR_BOOKING_SERVICE,
        '            if (booking.status, changes["status"]) in ARRIVAL_DAY_TRANSITIONS:\n'
        '                self._require_arrival_due(hotel, booking, changes["status"])\n',
        "",
        _MR_ARRIVAL_API + "test_a_stay_arriving_tomorrow_cannot_be_moved_today",
        _MR_ARRIVAL_API + "test_a_refused_arrival_records_nothing",
    ),
    _mr(
        40,
        "a guest cannot be checked in on the arrival day itself",
        _MR_BOOKING_SERVICE,
        "        if today < booking.check_in_date:\n",
        "        if today <= booking.check_in_date:\n",
        _MR_ARRIVAL_API + "test_the_arrival_day_is_the_hotels_not_utcs",
        _MR_ARRIVAL_API + "test_bringing_the_stay_forward_makes_it_due",
    ),
    _mr(
        41,
        "the arrival day is read in UTC rather than the hotel's own calendar",
        _MR_BOOKING_SERVICE,
        "        today = self._today(hotel)\n"
        "        # One date against the hotel's today, as in the check-out rule above.\n",
        "        today = self._clock().date()\n"
        "        # One date against the hotel's today, as in the check-out rule above.\n",
        _MR_ARRIVAL_API + "test_the_arrival_day_is_the_hotels_not_utcs",
    ),
    _mr(
        42,
        "a no-show can be recorded before the arrival day",
        _MR_BOOKING_SERVICE,
        "        (BookingStatus.CONFIRMED.value, BookingStatus.NO_SHOW.value),\n",
        "",
        _MR_ARRIVAL_API + "test_a_stay_arriving_tomorrow_cannot_be_moved_today[no_show]",
        _MR_ARRIVAL_API + "test_the_refusal_names_the_move_it_refused",
    ),
    _mr(
        43,
        "the booking page offers check-in before the arrival day",
        "frontend/src/pages/BookingDetailPage.tsx",
        "          runningTarget={runningTarget}\n          notYet={notYet}\n",
        "          runningTarget={runningTarget}\n",
        _MR_BOOKING_PAGE + "keeps check-in and no-show waiting, disabled, until the arrival day, "
        "and says when",
    ),
    _mr(
        44,
        "the booking page holds check-in back on the arrival day itself",
        "frontend/src/pages/BookingDetailPage.tsx",
        "    booking.status === 'confirmed' && booking.check_in_date > today\n",
        "    booking.status === 'confirmed' && booking.check_in_date >= today\n",
        _MR_BOOKING_PAGE + "opens on the hotel\u2019s own arrival day, "
        "not the browser\u2019s UTC date",
    ),
    _mr(
        45,
        "a move waiting for the arrival day can still be pressed",
        _MR_STATUS_ACTIONS,
        "              disabled={busy || waiting}\n",
        "              disabled={busy}\n",
        _MR_BOOKING_PAGE + "keeps check-in and no-show waiting, disabled, until the arrival day, "
        "and says when",
    ),
    _mr(
        46,
        "a waiting move no longer says when it opens",
        _MR_STATUS_ACTIONS,
        "              aria-describedby={waiting ? notYetId : undefined}\n",
        "",
        _MR_BOOKING_PAGE + "keeps check-in and no-show waiting, disabled, until the arrival day, "
        "and says when",
    ),
    _mr(
        47,
        "the New booking guest search shows a guest's address in full",
        "frontend/src/pages/NewBookingPage.tsx",
        "    guest.email === null ? null : maskEmail(guest.email),\n",
        "    guest.email,\n",
        _MR_NEW_BOOKING + "shows each matching guest masked, as every booking screen does, "
        "with the day they were added",
    ),
    _mr(
        48,
        "an applied suggestion no longer says which room type it changed",
        "frontend/src/pages/RatesPage.tsx",
        "`${roomTypeName(rates.calendar?.room_types ?? [], suggestion.room_type_code)}: ` +\n",
        "",
        _MR_RATES + "says which room type and night an applied suggestion changed",
    ),
    _mr(
        49,
        "the reset link carries its token in the query string, where access logs keep it",
        _MR_RESET,
        "/reset-password#token={quote(secret)}",
        "/reset-password?token={quote(secret)}",
        _MR_RESET_API + "test_the_token_travels_in_the_fragment_never_the_query",
    ),
    _mr(
        50,
        "the reset screen takes a token from the query string",
        _MR_RESET_PAGE,
        "useState(() => tokenFromFragment(location.hash))",
        "useState(() => tokenFromFragment(location.hash || location.search))",
        _MR_RESET_SCREEN
        + "does not take a token from the query string, where server logs would keep it",
    ),
    _mr(
        51,
        "the reset token is left in the address bar and the history",
        _MR_RESET_PAGE,
        "    if (location.hash !== '') {\n",
        "    if (false) {\n",
        _MR_RESET_SCREEN
        + "takes the token from the link\u2019s fragment, then clears it from the address",
    ),
    _mr(
        52,
        "the reset screen loses its token once the address is cleared",
        _MR_RESET_PAGE,
        "const [token] = useState(() => tokenFromFragment(location.hash))",
        "const token = tokenFromFragment(location.hash)",
        _MR_RESET_SCREEN
        + "takes the token from the link\u2019s fragment, then clears it from the address",
    ),
    _mr(
        53,
        "the sign-in entrance rises the whole panel, carrying the brand onto the card",
        "frontend/src/pages/LoginPage.module.css",
        ".panel > :not(.brand) {\n  animation: login-in",
        ".panel {\n  animation: login-in",
        "src/session/splitScreen.node.test.ts::"
        "never makes the panel the containing block of the brand",
    ),
    _mr(
        54,
        "the change-password hint says again that no password reset exists",
        "frontend/src/features/administration/ChangePasswordForm.tsx",
        "A forgotten password\n            can be reset from the sign-in screen.",
        "The API has no\n            password-reset endpoint.",
        "src/features/administration/administration.test.tsx::"
        "points a forgotten password to the reset on the sign-in screen",
    ),
    _mr(
        55,
        "the guest count says again that the server counted it",
        "frontend/src/pages/GuestsPage.tsx",
        "{guests.searching ? 'match the search' : 'on file'}.\n",
        "{guests.searching ? 'match the search' : 'on file'}. Counted by the server across"
        " every page.\n",
        _MR_WORDING + "contains no work credited to the server",
    ),
    _mr(
        56,
        "the Rooms screen blames the API for listing rooms by type",
        "frontend/src/pages/RoomsPage.tsx",
        "Rooms are listed by room type.",
        "Rooms are listed per type &mdash; the API has no property-wide room list.",
        _MR_WORDING + "contains no mention of the API",
    ),
    _mr(
        57,
        "a refused guest delete is explained as the database's refusal",
        "frontend/src/pages/GuestDetailPage.tsx",
        "'This guest still has reservations. Remove or reassign them first. Nothing was changed.',",
        "'Existing reservations still refer to this guest, and the database will not remove a"
        " record those depend on. Remove or reassign them first. Nothing was changed.',",
        _MR_WORDING + "contains no mention of the database",
    ),
    _mr(
        58,
        "STARTTLS goes back to smtplib's default context, which verifies nothing",
        _MR_EMAIL,
        "                client.starttls(context=ssl.create_default_context())\n",
        "                client.starttls()\n",
        _MR_MAIL + "test_starttls_verifies_the_servers_certificate_and_host_name",
    ),
    _mr(
        59,
        "an SMTP login is accepted without STARTTLS",
        "backend/app/core/config.py",
        "            and not self.smtp_starttls\n",
        "            and not self.smtp_starttls\n            and False\n",
        _MR_MAIL + "test_a_login_is_never_sent_unencrypted",
    ),
    _mr(
        60,
        "asking again at once sends another reset email",
        _MR_RESET,
        "        if issued is not None and now - issued < cooldown:\n",
        "        if False:\n",
        _MR_RESET_API + "test_asking_again_at_once_sends_nothing_and_the_first_link_still_works",
    ),
    _mr(
        61,
        "an expired link holds back a new one during the cooldown",
        "backend/app/repositories/password_reset.py",
        "                PasswordResetToken.expires_at > now,\n",
        "",
        _MR_RESET_API + "test_an_expired_link_does_not_hold_back_a_new_one",
    ),
    _mr(
        62,
        "a used link holds back a new one during the cooldown",
        "backend/app/repositories/password_reset.py",
        "                PasswordResetToken.used_at.is_(None),\n"
        "                PasswordResetToken.expires_at > now,\n",
        "                PasswordResetToken.expires_at > now,\n",
        _MR_RESET_API + "test_a_used_link_does_not_hold_back_a_new_one",
    ),
    _mr(
        63,
        "the Docker job expects one revision fewer than there are",
        ".github/workflows/ci.yml",
        '            if [ "$revisions" -ne 24 ]; then\n',
        '            if [ "$revisions" -ne 23 ]; then\n',
        "tests/backend/test_migration_integrity.py::test_the_ci_image_check_counts_every_revision",
    ),
]

# --- TH (2026-12-18): the light and dark themes -------------------------------------------------
#
# A light theme beside the dark one, the system's preference deciding until the user chooses in
# the header, and a plainer look in both: solid panels, hovers that change colour, edge and
# shadow but never position or size, and no label set in capitals (docs/ui-redesign.md §8).
# Every mutation below takes back one promise the themes make: every colour token defined in
# both, 4.5:1 for every text colour and 3:1 for every boundary in each, the browser's controls
# and scrollbars drawn in the theme, no colour trailing behind a switch, still hovers and solid
# panels, the theme applied before the first paint by a script the content security policy runs
# and served so a deployment cannot leave an old copy behind, and the rule `lib/theme.ts` keeps
# afterwards. The stage also re-pinned OB's seven and UI-P-M27.

_TH = "frontend/"
_TH_TOKENS = "src/styles/tokens.css"
_TH_BASE = "src/styles/base.css"
_TH_INIT = "public/theme-init.js"
_TH_THEME = "src/lib/theme.ts"
_TH_STYLES = "src/styles/themes.node.test.ts::"
_TH_RULE = "src/lib/theme.test.ts::"
_TH_TOGGLE = "src/components/layout/ThemeToggle.test.tsx::"
_TH_CONTRAST = "keeps every text colour at 4.5:1 and every boundary at 3:1 in the "
_TH_BROWSER = "sets the browser controls and scrollbars to the theme"
_TH_SWITCHING = "turns transitions off for the switch, and only for the switch"
_TH_MEDIA = "  media?.addEventListener('change', resolve)\n"


def _th(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """One promise of the themes is taken back; the Vitest test written for it must fail."""
    return Mutation(
        f"TH-M{number}", "TH", breaks, one(_TH + path, old, new), (killer,), runner=Runner.VITEST
    )


STAGE_THEMES = [
    # The tokens: both themes complete, every pairing measured, the browser told which is shown.
    _th(
        1,
        "the dark theme leaves secondary text at its light value, 2.6:1 on the dark page",
        _TH_TOKENS,
        "  --color-text-muted: #a6aeba; /* 8.3 / 7.6 / 7.0 / 6.3 */\n",
        "",
        _TH_STYLES + "defines every colour token in both themes, and nothing else in the dark one",
    ),
    _th(
        2,
        "secondary text in the light theme pales to 3.1:1 on a panel",
        _TH_TOKENS,
        "  --color-text-muted: #4f5866;",
        "  --color-text-muted: #8a93a0;",
        _TH_STYLES + _TH_CONTRAST + "light theme",
    ),
    _th(
        3,
        "links in the dark theme darken to 3.9:1 on the page",
        _TH_TOKENS,
        "  --color-primary-text: #7ea6ff;",
        "  --color-primary-text: #3b6fd8;",
        _TH_STYLES + _TH_CONTRAST + "dark theme",
    ),
    _th(
        4,
        "the dark theme no longer tells the browser, which draws light date pickers and "
        "scrollbars on it",
        _TH_TOKENS,
        "  color-scheme: dark;\n",
        "",
        _TH_STYLES + _TH_BROWSER,
    ),
    _th(
        5,
        "the scrollbars go back to the platform's own, arrows and all",
        _TH_BASE,
        "html {\n  scrollbar-color: var(--color-border-strong) transparent;\n}\n",
        "html {\n}\n",
        _TH_STYLES + _TH_BROWSER,
    ),
    _th(
        6,
        "the switch's no-transition rule loses to every component rule as specific as it, so "
        "those colours still ease behind the rest",
        _TH_BASE,
        "  transition: none !important;\n",
        "  transition: none;\n",
        _TH_STYLES + "stops every transition for the moment the theme switches",
    ),
    # The surfaces: still hovers, solid panels, readable fills.
    _th(
        7,
        "a ghost button's hover sets white text on the light theme's pale hover fill",
        "src/components/ui/Button.module.css",
        ".ghost:hover:not(:disabled) {\n  background: var(--color-surface-hover);\n"
        "  color: var(--color-text);",
        ".ghost:hover:not(:disabled) {\n  background: var(--color-surface-hover);\n"
        "  color: var(--color-text-inverse);",
        _TH_STYLES + "never sets hovered text in white, which the light theme would lose",
    ),
    _th(
        8,
        "a pressed primary button shrinks again",
        "src/components/ui/Button.module.css",
        ".primary:active:not(:disabled) {\n  background: var(--color-primary-active);\n",
        ".primary:active:not(:disabled) {\n  transform: scale(0.98);\n"
        "  background: var(--color-primary-active);\n",
        _TH_STYLES + "never moves or resizes a thing that is hovered or pressed",
    ),
    _th(
        9,
        "the chosen journal on Financials loses its ring, so the choice reads by fill alone",
        "src/pages/FinancialsPage.module.css",
        ".kindInput:checked + .kindLabel {\n  background: var(--color-control);\n"
        "  color: var(--color-text);\n  box-shadow:\n"
        "    inset 0 0 0 1px var(--color-border-strong),\n",
        ".kindInput:checked + .kindLabel {\n  background: var(--color-control);\n"
        "  color: var(--color-text);\n  box-shadow:\n",
        _TH_STYLES
        + "lifts the chosen option of every switch onto its track, in the text measured on it",
    ),
    _th(
        10,
        "the sign-in screen's brand half gets a coloured glow again",
        "src/pages/LoginPage.module.css",
        "    border-right: 1px solid var(--color-border);\n    background: var(--color-surface);\n",
        "    border-right: 1px solid var(--color-border);\n"
        "    background:\n"
        "      radial-gradient(circle at 30% 25%, var(--color-primary-soft), transparent 60%),\n"
        "      var(--color-surface);\n",
        _TH_STYLES
        + "draws every panel solid: nothing blurred behind it, nothing glowing around it",
    ),
    _th(
        11,
        "a booking card's hover no longer deepens its shadow",
        "src/features/bookings/BookingCards.module.css",
        "    border-color: var(--color-border-hover);\n    box-shadow: var(--shadow-md);\n",
        "    border-color: var(--color-border-hover);\n    box-shadow: none;\n",
        _TH_STYLES
        + "keeps every listing card hover to pointers that can hover, its edge and shadow the "
        "only change",
    ),
    _th(
        12,
        "on a phone the section label returns beside the theme switch, cut to five letters",
        "src/components/layout/Header.module.css",
        "  .breadcrumb {\n    display: none;\n  }\n",
        "",
        _TH_STYLES + "keeps the phone header to the controls once the theme switch joins them",
    ),
    # Before the first paint: the start-up script, its place in the page and how it is served.
    _th(
        13,
        "the first paint ignores a stored choice and follows the system",
        _TH_INIT,
        "    theme = window.localStorage.getItem('hotel-intel.theme')\n",
        "    theme = null\n",
        _TH_STYLES + "applies a stored choice over the system preference",
    ),
    _th(
        14,
        "the first paint shows the opposite of the system's preference",
        _TH_INIT,
        "        ? 'dark'\n        : 'light'\n",
        "        ? 'light'\n        : 'dark'\n",
        _TH_STYLES + "follows the system preference when no choice is stored",
    ),
    _th(
        15,
        "blocked storage stops the start-up script before it sets any theme",
        _TH_INIT,
        "  try {\n    theme = window.localStorage.getItem('hotel-intel.theme')\n"
        "  } catch (error) {\n    theme = null\n  }\n",
        "  theme = window.localStorage.getItem('hotel-intel.theme')\n",
        _TH_STYLES + "follows the system preference when storage is blocked",
    ),
    _th(
        16,
        "where the preference cannot be read, the first paint is dark",
        _TH_INIT,
        "      typeof window.matchMedia === 'function' &&\n",
        "      typeof window.matchMedia !== 'function' ||\n",
        _TH_STYLES + "shows the light theme when nothing says otherwise",
    ),
    _th(
        17,
        "the start-up script waits for the page, so the first frame can show the wrong theme",
        "index.html",
        '<script src="/theme-init.js"></script>',
        '<script src="/theme-init.js" defer></script>',
        "src/index.node.test.ts::sets the colour theme in the head, before the first paint",
    ),
    _th(
        18,
        "the start-up script may be cached without revalidation, so a deployment can leave the "
        "old copy running",
        "nginx.conf",
        '    location = /theme-init.js {\n        add_header Cache-Control "no-cache" always;\n',
        "    location = /theme-init.js {\n",
        _TH_STYLES
        + "is revalidated on every load, so a deployment never leaves an old copy running",
    ),
    _th(
        19,
        "the application stores the choice under a key the start-up script never reads",
        _TH_THEME,
        "export const THEME_STORAGE_KEY = 'hotel-intel.theme'",
        "export const THEME_STORAGE_KEY = 'hotel-intel-theme'",
        _TH_STYLES + "reads the key the application writes",
    ),
    # Afterwards: the rule `lib/theme.ts` keeps.
    _th(
        20,
        "a choice is never remembered, so the next visit follows the system again",
        _TH_THEME,
        "      window.localStorage.setItem(THEME_STORAGE_KEY, choice)\n",
        "      window.localStorage.removeItem(THEME_STORAGE_KEY)\n",
        _TH_RULE + "remembers a choice that differs from the system preference",
    ),
    _th(
        21,
        "choosing the theme the system asks for is remembered, so the application stops "
        "following the system",
        _TH_THEME,
        "  writeChoice(theme === systemTheme() ? null : theme)",
        "  writeChoice(theme)",
        _TH_RULE
        + "forgets a choice that matches the system preference, and follows the system again",
    ),
    _th(
        22,
        "a stored choice gives way whenever the system's preference changes",
        _TH_THEME,
        _TH_MEDIA,
        "  media?.addEventListener('change', () => apply(systemTheme()))\n",
        _TH_RULE + "keeps a stored choice when the system preference changes",
    ),
    _th(
        23,
        "the system's preference is read once, at start-up, and never again",
        _TH_THEME,
        _TH_MEDIA,
        "",
        _TH_RULE + "follows the system preference while no choice stands",
    ),
    _th(
        24,
        "a stored value that is not a theme is applied as it is",
        _TH_THEME,
        "    return isTheme(stored) ? stored : unstoredChoice\n",
        "    return (stored as Theme | null) ?? unstoredChoice\n",
        _TH_RULE + "ignores a stored value that is not a theme",
    ),
    _th(
        25,
        "where storage is blocked, a choice is dropped the moment it is made",
        _TH_THEME,
        "  } catch {\n    unstoredChoice = choice\n  }",
        "  } catch {\n    unstoredChoice = null\n  }",
        _TH_RULE + "keeps a choice for the life of the page when storage is blocked",
    ),
    _th(
        26,
        "transitions run through the switch, so eased colours trail the rest of the page",
        _TH_THEME,
        "  root.setAttribute('data-theme-switching', '')\n",
        "",
        _TH_RULE + _TH_SWITCHING,
    ),
    _th(
        27,
        "transitions stay off after the switch, so no hover eases again",
        _TH_THEME,
        "    root.removeAttribute('data-theme-switching')\n",
        "",
        _TH_RULE + _TH_SWITCHING,
    ),
    _th(
        28,
        "a choice made in another tab is not followed",
        _TH_THEME,
        "  window.addEventListener('storage', onStorage)\n",
        "",
        _TH_RULE + "follows a choice made in another tab",
    ),
    _th(
        29,
        "a browser that cannot report the preference fails at start-up",
        _TH_THEME,
        "  return typeof window.matchMedia === 'function' &&"
        " window.matchMedia(DARK_QUERY).matches\n",
        "  return window.matchMedia(DARK_QUERY).matches\n",
        _TH_RULE + "shows light where the system preference cannot be read, and still switches",
    ),
    # The switch in the header.
    _th(
        30,
        "a theme applied from elsewhere leaves the switch's name behind",
        _TH_THEME,
        "  for (const listener of listeners) {\n    listener()\n  }\n",
        "",
        _TH_TOGGLE + "keeps its name in step with a theme applied from elsewhere",
    ),
    _th(
        31,
        "the switch names the theme already shown, not the one it switches to",
        "src/components/layout/ThemeToggle.tsx",
        "      aria-label={`Switch to ${next} theme`}",
        "      aria-label={`Switch to ${theme} theme`}",
        _TH_TOGGLE + "names the theme it switches to, and switches to it",
    ),
    _th(
        32,
        "the header loses the theme switch",
        "src/components/layout/Header.tsx",
        "        <ThemeToggle />\n",
        "",
        "src/components/layout/AppShell.test.tsx::offers the switch to the other colour theme",
    ),
    # The type.
    _th(
        33,
        "insight metric names are set in capitals again",
        "src/features/intelligence/InsightList.module.css",
        ".metricName {\n  font-size: var(--text-xs);\n",
        ".metricName {\n  text-transform: uppercase;\n  font-size: var(--text-xs);\n",
        _TH_STYLES
        + "sets no label in capitals: only a currency code field shows its value that way",
    ),
]


# --- Stage SF: the scale-free demand models -------------------------------------------------------
#
# Each promise of docs/ml-scale-free-models.md taken back once: the arithmetic of the level-scaled
# estimator, the refusals, the claims the server checks, the rule that chose the served variant,
# the protocol pin, the thinning diagnostic, the image build, and the report's figures.

_SF_MODEL = "ml/models.py"
_SF_PROTOCOL = "ml/scale_free.py"
_SF_DIAGNOSTIC = "ml/scale_diagnostic.py"
_SF_BUILDER = "ml/pipelines/build_production_scale_free_artifact.py"
_SF_SERVING = "backend/app/ml/serving.py"
_SF_DOCKERFILE = "backend/Dockerfile"
_SF_REPORT = "docs/ml-scale-free-models.md"
_SF_UNIT = "tests/ml/test_scale_free_model.py::"
_SF_RECORDS = "tests/ml/test_scale_free_records.py::"
_SF_DIAG = "tests/ml/test_scale_diagnostic.py::"
_SF_FORECAST = (
    "        return numpy.maximum(anchor + level * self.estimator.predict(scaled), 0.0)\n"
)
_SF_RELATIVE = "        relative = (numpy.asarray(targets, dtype=float) - anchor) / level\n"
_SF_WEIGHTS = "        weights = level**2 if self.weighting == WEIGHT_LEVEL_SQUARED else None\n"
_SF_SELECT = "        if mae < best_mae:\n"
_SF_UNCLASSIFIED = (
    "    raise ModelContractError(\n"
    '        f"{name!r} is not classified as calendar or demand-valued; '
    'classify it rather than "\n'
)


def _sf(number: int, breaks: str, path: str, old: str, new: str, killer: str) -> Mutation:
    """One promise of Stage SF is taken back; the test written for it must fail."""
    return Mutation(f"SF-M{number}", "SF", breaks, one(path, old, new), (killer,))


STAGE_SF = [
    # The level-scaled estimator's arithmetic, each step on numbers worked out by hand.
    _sf(
        1,
        "a row's level is its largest demand input rather than their mean",
        _SF_MODEL,
        "        level = demand.mean(axis=1)\n",
        "        level = demand.max(axis=1)\n",
        _SF_UNIT
        + "test_fitting_divides_each_demand_input_by_its_rows_level_and_leaves_the_calendar",
    ),
    _sf(
        2,
        "the calendar fields are divided by the level too",
        _SF_MODEL,
        "        scaled[:, positions] = demand / divisor[:, None]\n",
        "        scaled = matrix / divisor[:, None]\n",
        _SF_UNIT
        + "test_fitting_divides_each_demand_input_by_its_rows_level_and_leaves_the_calendar",
    ),
    _sf(
        3,
        "the target is learned as a ratio of the level, ignoring the anchor",
        _SF_MODEL,
        _SF_RELATIVE,
        "        relative = numpy.asarray(targets, dtype=float) / level\n",
        _SF_UNIT + "test_fitting_learns_the_target_relative_to_the_anchor_in_level_units",
    ),
    _sf(
        4,
        "the target is left in room nights rather than in units of the level",
        _SF_MODEL,
        _SF_RELATIVE,
        "        relative = numpy.asarray(targets, dtype=float) - anchor\n",
        _SF_UNIT + "test_fitting_learns_the_target_relative_to_the_anchor_in_level_units",
    ),
    _sf(
        5,
        "the level-squared weights are dropped, so a quiet day counts as much as a busy one",
        _SF_MODEL,
        _SF_WEIGHTS,
        "        weights = None\n",
        _SF_UNIT + "test_level_squared_weights_make_the_objective_room_night_squared_error",
    ),
    _sf(
        6,
        "rows are weighted by their level rather than its square",
        _SF_MODEL,
        _SF_WEIGHTS,
        "        weights = level if self.weighting == WEIGHT_LEVEL_SQUARED else None\n",
        _SF_UNIT + "test_level_squared_weights_make_the_objective_room_night_squared_error",
    ),
    _sf(
        7,
        "the forecast forgets its anchor",
        _SF_MODEL,
        _SF_FORECAST,
        "        return numpy.maximum(level * self.estimator.predict(scaled), 0.0)\n",
        _SF_UNIT + "test_a_forecast_is_the_anchor_plus_the_level_times_the_learned_value",
    ),
    _sf(
        8,
        "a negative forecast is returned rather than floored at zero",
        _SF_MODEL,
        _SF_FORECAST,
        "        return anchor + level * self.estimator.predict(scaled)\n",
        _SF_UNIT + "test_a_forecast_below_zero_is_floored_at_zero",
    ),
    _sf(
        9,
        "an empty history is divided by its zero level",
        _SF_MODEL,
        "        divisor = numpy.where(level > 0.0, level, 1.0)\n",
        "        divisor = level\n",
        _SF_UNIT + "test_an_empty_history_forecasts_zero_without_a_division_by_zero",
    ),
    # The refusals.
    _sf(
        10,
        "a training row with no scale is fitted rather than refused",
        _SF_MODEL,
        "        if numpy.any(level <= 0.0):\n",
        "        if False:\n",
        _SF_UNIT + "test_a_training_row_with_no_scale_is_refused",
    ),
    _sf(
        11,
        "a negative count of room nights is scored",
        _SF_MODEL,
        "        if numpy.any(demand < 0.0):\n",
        "        if False:\n",
        _SF_UNIT + "test_a_negative_count_is_refused",
    ),
    _sf(
        12,
        "the room nights on the books are no longer read as demand-valued",
        _SF_MODEL,
        "    if _LAG.match(name) or _ROLLING.match(name) or name == ON_BOOKS_FEATURE:\n",
        "    if _LAG.match(name) or _ROLLING.match(name):\n",
        _SF_UNIT + "test_a_count_of_room_nights_scales",
    ),
    _sf(
        13,
        "a column nobody classified is silently treated as a calendar field",
        _SF_MODEL,
        _SF_UNCLASSIFIED,
        "    return False\n" + _SF_UNCLASSIFIED,
        _SF_UNIT + "test_an_unknown_column_is_classified_rather_than_assumed",
    ),
    # The claims: a forecast on a small hotel's own scale is not an accurate one, and says so.
    _sf(
        14,
        "the server stops expecting the small-hotel claim",
        _SF_SERVING,
        '    {**HORIZON_CLAIMS, "small_hotel_accuracy_established": False}\n',
        "    {**HORIZON_CLAIMS}\n",
        _SF_RECORDS + "test_every_claim_is_false_and_the_server_expects_exactly_these",
    ),
    _sf(
        15,
        "the 7-day model is held to the claims of a model that said nothing about small hotels",
        _SF_SERVING,
        "    lag_days=(7, 14, 28),\n    expected_claims=SCALE_FREE_CLAIMS,\n",
        "    lag_days=(7, 14, 28),\n    expected_claims=HORIZON_CLAIMS,\n",
        _SF_RECORDS + "test_the_server_pins_exactly_the_recorded_identity",
    ),
    _sf(
        16,
        "the image builder no longer checks the record's claims",
        _SF_BUILDER,
        '    checks.equal("claims", dict(CLAIMS), dict(claims))\n',
        "",
        "tests/backend/test_multi_horizon_serving.py::"
        "test_the_scale_free_builder_refuses_a_record_it_does_not_reproduce",
    ),
    # The rule that chose the served variant, and the pin on everything the protocol fixes.
    _sf(
        17,
        "the selection rule serves the variant with the highest error",
        _SF_PROTOCOL,
        _SF_SELECT,
        "        if mae > best_mae:\n",
        _SF_RECORDS + "test_the_selection_rule_takes_the_lowest_error_and_ties_go_to_the_earlier",
    ),
    _sf(
        18,
        "a tie goes to the later variant",
        _SF_PROTOCOL,
        _SF_SELECT,
        "        if mae <= best_mae:\n",
        _SF_RECORDS + "test_the_selection_rule_takes_the_lowest_error_and_ties_go_to_the_earlier",
    ),
    _sf(
        19,
        "the 7-day model serves a variant other than the one the rule chose",
        _SF_PROTOCOL,
        '    served=LevelScaledConfig(anchor="demand_lag_7"),\n',
        "    served=LevelScaledConfig(anchor=None),\n",
        _SF_RECORDS + "test_the_recorded_selection_is_the_rule_applied_to_the_recorded_errors",
    ),
    _sf(
        20,
        "the protocol changes and its checksum is not re-pinned",
        _SF_PROTOCOL,
        "PROBE_LEVELS: tuple[int, ...] = (0, 1, 3, 5, 10, 15, 40, 60, 100, 200)\n",
        "PROBE_LEVELS: tuple[int, ...] = (0, 1, 3, 5, 10, 15, 40, 60, 100)\n",
        _SF_RECORDS + "test_the_protocol_hashes_to_its_pinned_checksum",
    ),
    # The thinning diagnostic.
    _sf(
        21,
        "the thinning keeps the bookings it should drop",
        _SF_DIAGNOSTIC,
        "    return tuple(booking for booking in bookings if draws.random() < probability)\n",
        "    return tuple(booking for booking in bookings if draws.random() >= probability)\n",
        _SF_DIAG + "test_keeping_everything_keeps_every_booking_in_order",
    ),
    _sf(
        22,
        "every seed draws the same thinning",
        _SF_DIAGNOSTIC,
        "    draws = random.Random(seed_label(probability, seed))\n",
        "    draws = random.Random(seed_label(probability, 1))\n",
        _SF_DIAG + "test_a_thinning_is_a_function_of_its_probability_and_seed",
    ),
    _sf(
        23,
        "the integrity check ignores the features",
        _SF_DIAGNOSTIC,
        "            other.features.get(name) != row.features.get(name)"
        " for name in dataset.feature_names\n",
        "            False for name in dataset.feature_names\n",
        _SF_DIAG + "test_one_feature_one_room_night_off_is_one_mismatch",
    ),
    Mutation(
        "SF-M24",
        "SF",
        "the integrity check ignores the target",
        (
            Edit(_SF_DIAGNOSTIC, "            other.target_room_nights,\n", ""),
            Edit(_SF_DIAGNOSTIC, "            row.target_room_nights,\n", ""),
        ),
        (_SF_DIAG + "test_one_target_one_room_night_off_is_one_mismatch",),
    ),
    # The image, and the report.
    _sf(
        25,
        "the image builds the 7-day v1 model again",
        _SF_DOCKERFILE,
        "RUN python -m ml.pipelines.build_production_scale_free_artifact --horizon 7"
        " --out /artifact \\\n",
        "RUN python -m ml.pipelines.build_production_artifact --out /artifact \\\n",
        "tests/backend/test_production_packaging.py::test_the_build_runs_the_verifying_builder",
    ),
    _sf(
        26,
        "the report misquotes the 14-day v1 model's backtest error",
        _SF_REPORT,
        "| 14 days | `demand_h14_v2` | 744 | 10.003 | 7.192 | 20.556 |",
        "| 14 days | `demand_h14_v2` | 744 | 10.003 | 7.129 | 20.556 |",
        _SF_RECORDS + "test_the_report_quotes_the_committed_records",
    ),
    _sf(
        27,
        "the report misquotes the thinning diagnostic",
        _SF_REPORT,
        "| 0.5 | 84.53 | 14 days | 7.53 | 24.20 | 14.80 |",
        "| 0.5 | 84.53 | 14 days | 7.53 | 24.02 | 14.80 |",
        _SF_DIAG + "test_the_report_quotes_the_committed_record",
    ),
    _sf(
        28,
        "the README's count of the values the image build verifies goes stale",
        "README.md",
        "unless 20 approved values\n  match for each",
        "unless 21 approved values\n  match for each",
        "tests/backend/test_readme_counts.py::test_approved_values_the_production_build_verifies",
    ),
]


MUTATIONS: tuple[Mutation, ...] = (
    *STAGE_7_6,
    *STAGE_7_7,
    *STAGE_7_8,
    *STAGE_7_9,
    *STAGE_7_10,
    *STAGE_7_11,
    *STAGE_7_12,
    *STAGE_7_13,
    *STAGE_7_14,
    *STAGE_F2,
    *STAGE_F16,
    *STAGE_I4,
    *STAGE_F1,
    *STAGE_F2_ADR,
    *STAGE_M1,
    *STAGE_M2,
    *STAGE_F2_COMP,
    *STAGE_F3,
    *STAGE_F4,
    *STAGE_G1,
    *STAGE_H1,
    *STAGE_H2,
    *STAGE_H3,
    *STAGE_H4,
    *STAGE_H6,
    *STAGE_H7,
    *STAGE_H8,
    *STAGE_R2_2,
    *STAGE_R2_2B,
    *STAGE_R2_8AA,
    *STAGE_R2_8AC,
    *STAGE_R2_8AE,
    *STAGE_R2_8AG,
    *STAGE_R2_8AI,
    *STAGE_R2_8AK,
    *STAGE_R2_9B,
    *STAGE_R2_9K,
    *STAGE_R2_9X,
    *STAGE_R2_10A,
    *STAGE_R2_10B,
    *STAGE_R2_10C,
    *STAGE_R1_4,
    *STAGE_R1_5,
    *STAGE_R6_2,
    *STAGE_R0_4A,
    *STAGE_R4_2,
    *STAGE_R1_3A,
    *STAGE_R3_3,
    *STAGE_R1_1,
    *STAGE_R0_2,
    *STAGE_A6,
    *STAGE_A4,
    *STAGE_A7,
    *STAGE_A2,
    *STAGE_A3,
    *STAGE_A5,
    *STAGE_A9,
    *STAGE_A8,
    *STAGE_R6_1,
    *STAGE_R5,
    *STAGE_R0_1_DOCS,
    *STAGE_A9_FIX,
    *STAGE_WALKTHROUGH,
    *STAGE_POST_MERGE,
    *STAGE_UI_POLISH,
    *STAGE_NGINX_PIN,
    *STAGE_PYTHON_BACKEND_UPDATE,
    *STAGE_SQLALCHEMY_21,
    *STAGE_R24,
    *STAGE_CLOSURE,
    *STAGE_DEPENDABOT_IGNORES,
    *STAGE_OBSIDIAN,
    *STAGE_MR,
    *STAGE_THEMES,
    *STAGE_SF,
)
