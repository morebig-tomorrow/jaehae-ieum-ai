import asyncio

from pydantic import BaseModel

from app.agents.base import AgentError, execute, keep_known_evidence_ids
from app.schemas.common import AIMode, ErrorCode, Finding, NextAction


def run(coro):
    return asyncio.run(coro)


def test_execute_success():
    async def ok():
        return {"value": 1}, NextAction.READY_TO_SUBMIT

    res = run(execute("R-1", ok, agent="test", timeout_seconds=1, mode=AIMode.LIVE))
    assert res.success and res.next_action == NextAction.READY_TO_SUBMIT
    assert res.mode == AIMode.LIVE and res.errors == []


def test_execute_timeout_returns_manual_input():
    async def slow():
        await asyncio.sleep(1)
        return None, NextAction.READY_TO_SUBMIT

    res = run(execute("R-1", slow, agent="test", timeout_seconds=0.01, mode=AIMode.LIVE))
    assert not res.success and res.result is None
    assert res.next_action == NextAction.MANUAL_INPUT
    assert res.errors[0].code == ErrorCode.LLM_TIMEOUT


def test_execute_agent_error_and_unexpected_error():
    async def agent_fail():
        raise AgentError(ErrorCode.LLM_REFUSAL, "거절")

    async def crash():
        raise RuntimeError("secret detail")

    res = run(execute("R-1", agent_fail, agent="test", timeout_seconds=1, mode=AIMode.LIVE))
    assert res.errors[0].code == ErrorCode.LLM_REFUSAL
    res = run(execute("R-1", crash, agent="test", timeout_seconds=1, mode=AIMode.LIVE))
    assert res.errors[0].code == ErrorCode.INTERNAL_ERROR
    assert "secret" not in res.errors[0].message


class Wrapper(BaseModel):
    findings: list[Finding]
    evidence_ids: list[str]


def test_keep_known_evidence_ids_drops_unknown_ids_everywhere():
    model = Wrapper(
        findings=[
            Finding(
                phenomenon="과피 상처",
                description="",
                certainty="OBSERVED",
                source="AI_PHOTO",
                evidence_ids=["EV-1", "EV-FAKE"],
            )
        ],
        evidence_ids=["EV-2", "EV-X"],
    )
    cleaned = keep_known_evidence_ids(model, ["EV-1", "EV-2"])
    assert cleaned.findings[0].evidence_ids == ["EV-1"]
    assert cleaned.evidence_ids == ["EV-2"]
