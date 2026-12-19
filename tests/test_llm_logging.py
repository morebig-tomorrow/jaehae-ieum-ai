"""LLM 호출 로그, JSONL 기록, 예상 비용, 프롬프트 버전."""

import asyncio
import json
import logging
from types import SimpleNamespace

import pytest

from app.agents.base import AgentError, execute
from app.config import Settings
from app.llm.client import LLMClient
from app.llm.pricing import estimate_cost_usd
from app.prompts import prompt_hash
from app.prompts.review import INSTRUCTIONS, VERSION
from app.schemas.common import AIMode, ErrorCode, NextAction
from app.schemas.review import Guidance


def _usage():
    return SimpleNamespace(
        input_tokens=10_000,
        input_tokens_details=SimpleNamespace(cached_tokens=2_000, cache_write_tokens=0),
        output_tokens=1_000,
        output_tokens_details=SimpleNamespace(reasoning_tokens=300),
    )


def _response(parsed, status="completed"):
    return SimpleNamespace(
        model="gpt-6.2-sol",
        status=status,
        incomplete_details=SimpleNamespace(reason="max_output_tokens") if parsed is None else None,
        output=[],
        output_parsed=parsed,
        usage=_usage(),
        id="resp_1",
    )


def _client(tmp_path, response):
    settings = Settings(
        _env_file=None,
        ai_mode="live",
        openai_api_key="test-key",
        openai_model="gpt-6.2-sol",
        llm_log_dir=tmp_path,
    )
    llm = LLMClient(settings)

    async def parse(**kwargs):
        return response

    llm._client = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    return llm


CONTENT = [
    {"type": "input_text", "text": "[evidence_id: EV-0001] 촬영 대상: 근접"},
    {"type": "input_image", "image_url": "data:image/jpeg;base64,AAAA", "detail": "high"},
]


def _call(llm):
    return asyncio.run(
        llm.structured(
            agent="review",
            report_id="JEJU-2026-0001",
            prompt_version="review-v1",
            instructions="지시문",
            content=CONTENT,
            output_model=Guidance,
        )
    )


def _records(tmp_path):
    files = list(tmp_path.glob("*.jsonl"))
    assert len(files) == 1
    return [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]


def test_cost_uses_model_price_and_cached_rate():
    cost = estimate_cost_usd(
        "gpt-6.2-sol", input_tokens=10_000, cached_tokens=2_000, output_tokens=1_000
    )
    assert cost == pytest.approx((8_000 * 2.00 + 2_000 * 0.10 + 1_000 * 10.00) / 1_000_000)
    assert estimate_cost_usd("gpt-6.2-sol-2026-12-01", input_tokens=1, output_tokens=1) is not None
    assert estimate_cost_usd("unknown-model", input_tokens=1, output_tokens=1) is None


def test_successful_call_is_saved_without_image_data(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="app.llm.call")
    parsed = Guidance(target="나무 전체", instruction="물러서서 찍어 주세요.")
    assert _call(_client(tmp_path, _response(parsed))) == parsed

    [entry] = _records(tmp_path)
    assert entry["result"] == "OK" and entry["agent"] == "review"
    assert entry["prompt_version"] == "review-v1" and entry["prompt_hash"] == prompt_hash("지시문")
    assert entry["input_tokens"] == 10_000 and entry["reasoning_tokens"] == 300
    assert entry["cost_usd"] is not None and entry["response_id"] == "resp_1"
    assert entry["output"] == {
        "target": "나무 전체",
        "instruction": "물러서서 찍어 주세요.",
        "damage_item_no": None,
    }
    assert entry["input"][1] == {"type": "input_image", "omitted": True}
    saved = (tmp_path / next(tmp_path.glob("*.jsonl")).name).read_text(encoding="utf-8")
    assert "data:image" not in saved and "test-key" not in saved
    assert "llm_call" in caplog.text and "data:image" not in caplog.text


def test_failed_call_is_saved_with_error_code(tmp_path):
    with pytest.raises(AgentError):
        _call(_client(tmp_path, _response(None, status="incomplete")))
    [entry] = _records(tmp_path)
    assert entry["result"] == "SCHEMA_VALIDATION_FAILED" and entry["output"] is None


def test_agent_run_log_has_agent_and_result(caplog):
    caplog.set_level(logging.INFO, logger="app.agents.run")

    async def fail():
        raise AgentError(ErrorCode.LLM_REFUSAL, "거절")

    async def ok():
        return {}, NextAction.READY_TO_SUBMIT

    asyncio.run(execute("R-1", fail, agent="review", timeout_seconds=1, mode=AIMode.LIVE))
    asyncio.run(execute("R-1", ok, agent="plan", timeout_seconds=1, mode=AIMode.MOCK))
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("agent_run")]
    logged = [json.loads(line.removeprefix("agent_run ")) for line in lines]
    assert [(x["agent"], x["result"]) for x in logged] == [
        ("review", "LLM_REFUSAL"),
        ("plan", "OK"),
    ]
    assert all(isinstance(x["elapsed_ms"], int) for x in logged)


def test_prompt_has_version_and_stable_hash():
    assert VERSION == "review-v5"
    assert (
        prompt_hash(INSTRUCTIONS) == prompt_hash(INSTRUCTIONS)
        and len(prompt_hash(INSTRUCTIONS)) == 8
    )
