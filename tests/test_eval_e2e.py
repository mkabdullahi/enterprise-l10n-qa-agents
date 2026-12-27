"""End-to-end & full orchestrator pipeline eval tests for enterprise-l10n-qa-agents."""

from __future__ import annotations

import json
import os
import pathlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from agents.builder.skills.scripts.validate_report import REQUIRED_SECTIONS, validate_report
from agents.researcher.skills.scripts.validate_l10n import validate_l10n_bundle
from shared.schemas import JudgeFeedback

FIXTURE = pathlib.Path(__file__).parent.parent / "fixtures" / "sample_l10n_bundle.json"
MAX_ITERATIONS = 3
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


def _strip_provider_prefix(raw_model: str) -> str:
    return raw_model.split("/", 1)[1] if "/" in raw_model else raw_model


def _resolve_llm_target(env: dict[str, str] | None = None) -> tuple[str | None, str, str]:
    """Resolve (api_key, chat_completions_url, model) without mismatched provider defaults."""
    source = os.environ if env is None else env
    explicit_base = (
        source.get("LLM_BASE_URL")
        or source.get("OPENAI_API_BASE")
        or source.get("OPENAI_BASE_URL")
    )
    explicit_model = (
        source.get("LLM_MODEL")
        or source.get("MODEL")
        or source.get("OPENAI_MODEL")
    )

    if source.get("LLM_API_KEY"):
        api_key = source["LLM_API_KEY"]
        base_url = explicit_base or DEFAULT_GEMINI_BASE_URL
        raw_model = explicit_model or DEFAULT_GEMINI_MODEL
    elif source.get("GEMINI_API_KEY"):
        api_key = source["GEMINI_API_KEY"]
        base_url = explicit_base or DEFAULT_GEMINI_BASE_URL
        raw_model = explicit_model or DEFAULT_GEMINI_MODEL
    elif source.get("OPENAI_API_KEY"):
        api_key = source["OPENAI_API_KEY"]
        base_url = explicit_base or DEFAULT_OPENAI_BASE_URL
        raw_model = explicit_model or DEFAULT_OPENAI_MODEL
    else:
        api_key = None
        base_url = explicit_base or DEFAULT_GEMINI_BASE_URL
        raw_model = explicit_model or DEFAULT_GEMINI_MODEL

    return api_key, f"{base_url.rstrip('/')}/chat/completions", _strip_provider_prefix(raw_model)


def _live_evals_enabled() -> bool:
    api_key, _, _ = _resolve_llm_target()
    return bool(api_key) and (
        os.environ.get("RUN_LIVE_EVALS") == "1" or bool(os.environ.get("LLM_API_KEY"))
    )


def _chat_completion(
    prompt: str,
    *,
    json_mode: bool = False,
    system: str | None = None,
) -> str:
    api_key, url, model = _resolve_llm_target()
    assert api_key, "API key required for live LLM evals"
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=60.0,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


@dataclass
class PipelineResult:
    state: dict[str, Any]
    events: list[str]
    iterations: int
    artifact: str
    escalated: bool
    history: list[dict[str, Any]] = field(default_factory=list)


def _escalation_check(state: dict[str, Any]) -> bool:
    """Mirror agents/orchestrator/agent.py EscalationChecker logic."""
    feedback = state.get("judge_feedback")
    return (isinstance(feedback, dict) and feedback.get("status") == "pass") or (
        isinstance(feedback, str) and '"status": "pass"' in feedback
    )


def _run_orchestrator_pipeline(
    input_payload: str,
    researcher_fn: Callable[[str, dict[str, Any], int], str],
    judge_fn: Callable[[str, dict[str, Any], int], str],
    builder_fn: Callable[[str, dict[str, Any]], str],
    max_iterations: int = MAX_ITERATIONS,
) -> PipelineResult:
    """Execute SequentialAgent([LoopAgent([researcher, judge, escalation_checker]), builder])."""
    state: dict[str, Any] = {}
    events: list[str] = []
    history: list[dict[str, Any]] = []
    escalated = False
    iterations = 0

    for iteration in range(1, max_iterations + 1):
        iterations = iteration
        research_out = researcher_fn(input_payload, state, iteration)
        state["research_findings"] = research_out
        events.append("researcher")

        judge_raw = judge_fn(input_payload, state, iteration)
        try:
            parsed = json.loads(judge_raw) if judge_raw.strip().startswith("{") else judge_raw
        except json.JSONDecodeError:
            parsed = judge_raw
        state["judge_feedback"] = parsed
        events.append("judge")

        should_escalate = _escalation_check(state)
        events.append("escalation_checker")
        history.append(
            {
                "iteration": iteration,
                "research_findings": research_out,
                "judge_feedback": parsed,
                "escalated": should_escalate,
            }
        )
        if should_escalate:
            escalated = True
            break

    artifact = builder_fn(input_payload, state)
    events.append("builder")
    return PipelineResult(
        state=state,
        events=events,
        iterations=iterations,
        artifact=artifact,
        escalated=escalated,
        history=history,
    )


def _build_valid_report(bundle_id: str, issue_count: int, details: str) -> str:
    return "\n\n".join(
        f"{section}\nBundle {bundle_id} issues={issue_count}\n{details}"
        for section in REQUIRED_SECTIONS
    )


def test_eval_endpoint_resolution_routing() -> None:
    """Ensure OPENAI_API_KEY never silently routes to Gemini's endpoint."""
    key, url, model = _resolve_llm_target({"OPENAI_API_KEY": "sk-test"})
    assert key == "sk-test"
    assert url == "https://api.openai.com/v1/chat/completions"
    assert model == "gpt-4o-mini"

    key, url, model = _resolve_llm_target(
        {
            "OPENAI_API_KEY": "sk-test",
            "OPENAI_BASE_URL": "https://api.cerebras.ai/v1",
            "OPENAI_MODEL": "openai/gpt-oss-120b",
        }
    )
    assert key == "sk-test"
    assert url == "https://api.cerebras.ai/v1/chat/completions"
    assert model == "gpt-oss-120b"

    key, url, model = _resolve_llm_target({"GEMINI_API_KEY": "AIza-test"})
    assert key == "AIza-test"
    assert url == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert model == "gemini-2.5-flash"


def test_eval_pipeline_contract_deterministic() -> None:
    """E2E deterministic eval: bundle fixture -> l10n validator -> report validator."""
    analysis = validate_l10n_bundle(FIXTURE.read_text(encoding="utf-8"))
    assert analysis["success"] is True
    assert analysis["issue_count"] >= 4

    report = _build_valid_report(analysis["bundle_id"], analysis["issue_count"], "l10n ok")
    assert validate_report(report)["success"] is True


def test_eval_full_orch_pipeline_retry_then_pass() -> None:
    """Full orchestrator pipeline eval: fail on iter 1 -> refine on iter 2 -> escalate -> builder."""
    fixture_text = FIXTURE.read_text(encoding="utf-8")
    analysis = validate_l10n_bundle(fixture_text)

    def researcher(payload: str, state: dict[str, Any], iteration: int) -> str:
        prior = state.get("judge_feedback")
        if iteration == 1:
            assert prior is None
            return json.dumps({"bundle_id": analysis["bundle_id"], "issues": ["missing {user_name}"]})
        assert isinstance(prior, dict) and prior["status"] == "fail"
        return json.dumps(
            {
                "bundle_id": analysis["bundle_id"],
                "issues": [
                    "ar-SA placeholder mismatch {user} vs {user_name}",
                    "de-DE glossary violation Workspace -> Arbeitsbereich",
                    "de-DE expansion ratio > 1.35 on privacy.consent",
                    "ar-SA missing Workspace glossary term",
                ],
                "addressed_feedback": prior["feedback"],
            }
        )

    def judge(payload: str, state: dict[str, Any], iteration: int) -> str:
        findings = json.loads(state["research_findings"])
        if iteration == 1:
            return JudgeFeedback(
                status="fail",
                severity="critical",
                feedback="Missing de-DE glossary violation (Workspace) and length expansion check.",
            ).model_dump_json()
        assert len(findings["issues"]) >= 4
        return JudgeFeedback(
            status="pass",
            severity="high",
            feedback="Covers placeholder, glossary, and expansion defects across de-DE and ar-SA.",
        ).model_dump_json()

    def builder(payload: str, state: dict[str, Any]) -> str:
        assert state["judge_feedback"]["status"] == "pass"
        return _build_valid_report(
            analysis["bundle_id"], analysis["issue_count"], state["research_findings"]
        )

    result = _run_orchestrator_pipeline(fixture_text, researcher, judge, builder)
    assert result.escalated is True
    assert result.iterations == 2
    assert result.events == [
        "researcher",
        "judge",
        "escalation_checker",
        "researcher",
        "judge",
        "escalation_checker",
        "builder",
    ]
    parsed_final = JudgeFeedback.model_validate(result.state["judge_feedback"])
    assert parsed_final.status == "pass"
    assert parsed_final.severity in {"high", "critical"}
    assert validate_report(result.artifact)["success"] is True


def test_eval_full_orch_pipeline_max_iterations_cap() -> None:
    """Full orchestrator pipeline eval: stops after max_iterations=3 and still invokes builder."""
    fixture_text = FIXTURE.read_text(encoding="utf-8")
    analysis = validate_l10n_bundle(fixture_text)

    result = _run_orchestrator_pipeline(
        fixture_text,
        researcher_fn=lambda p, s, i: f"attempt-{i}",
        judge_fn=lambda p, s, i: JudgeFeedback(
            status="fail", severity="critical", feedback=f"missing RTL check on attempt {i}"
        ).model_dump_json(),
        builder_fn=lambda p, s: _build_valid_report(
            analysis["bundle_id"], analysis["issue_count"], s["research_findings"]
        ),
    )
    assert result.escalated is False
    assert result.iterations == MAX_ITERATIONS
    assert result.events.count("researcher") == MAX_ITERATIONS
    assert result.events.count("judge") == MAX_ITERATIONS
    assert result.events[-1] == "builder"
    assert validate_report(result.artifact)["success"] is True


@pytest.mark.skipif(
    not _live_evals_enabled(),
    reason="Set RUN_LIVE_EVALS=1 (or LLM_API_KEY) with a valid provider key to run live LLM evals",
)
def test_eval_live_judge_schema_and_quality() -> None:
    """Live LLM eval verifying Localization Judge schema and defect recall."""
    fixture_text = FIXTURE.read_text(encoding="utf-8")
    prompt = (
        "You are a Localization Release Gatekeeper. Evaluate this translation bundle and respond ONLY "
        'with valid JSON matching: {"status": "pass"|"fail", "severity": "low"|"medium"|"high"|"critical", '
        '"feedback": "..."}.\n\n'
        f"{fixture_text}"
    )
    parsed = JudgeFeedback.model_validate(json.loads(_chat_completion(prompt, json_mode=True)))
    assert parsed.status == "fail"
    assert parsed.severity in {"high", "critical"}
    assert any(
        kw in parsed.feedback.lower()
        for kw in ("placeholder", "user_name", "glossary", "workspace", "length")
    )


@pytest.mark.skipif(
    not _live_evals_enabled(),
    reason="Set RUN_LIVE_EVALS=1 (or LLM_API_KEY) with a valid provider key to run live LLM evals",
)
def test_eval_live_full_orch_pipeline() -> None:
    """Live full orchestrator pipeline eval: researcher -> judge loop -> builder -> validator."""
    fixture_text = FIXTURE.read_text(encoding="utf-8")
    tool_output = validate_l10n_bundle(fixture_text)

    def researcher(payload: str, state: dict[str, Any], iteration: int) -> str:
        prior = json.dumps(state.get("judge_feedback")) if "judge_feedback" in state else "None"
        return _chat_completion(
            f"Iteration {iteration}. Bundle:\n{payload}\n\n"
            f"Deterministic validate_l10n_bundle output:\n{json.dumps(tool_output)}\n\n"
            f"Prior judge feedback:\n{prior}\n\n"
            "Analyze every placeholder, glossary, RTL, and length expansion defect across locales.",
            system="You are a Principal Localization QA Engineer.",
        )

    def judge(payload: str, state: dict[str, Any], iteration: int) -> str:
        raw = _chat_completion(
            f"Bundle:\n{payload}\n\nResearcher findings:\n{state['research_findings']}\n\n"
            'Respond ONLY with valid JSON: {"status": "pass"|"fail", '
            '"severity": "low"|"medium"|"high"|"critical", "feedback": "..."}.',
            json_mode=True,
            system="You are a strict Localization Release Gatekeeper.",
        )
        JudgeFeedback.model_validate(json.loads(raw))
        return raw

    def builder(payload: str, state: dict[str, Any]) -> str:
        sections = "\n".join(f"- {s}" for s in REQUIRED_SECTIONS)
        return _chat_completion(
            f"Bundle:\n{payload}\n\nFindings:\n{state['research_findings']}\n\n"
            f"Judge feedback:\n{json.dumps(state['judge_feedback'])}\n\n"
            f"Write a Markdown Localization QA Release Report containing ALL exact headings:\n{sections}",
            system="You are a Localization Release Manager.",
        )

    result = _run_orchestrator_pipeline(fixture_text, researcher, judge, builder)
    assert 1 <= result.iterations <= MAX_ITERATIONS
    assert result.events[-1] == "builder"
    JudgeFeedback.model_validate(result.state["judge_feedback"])
    check = validate_report(result.artifact)
    assert check["success"] is True, check["message"]
