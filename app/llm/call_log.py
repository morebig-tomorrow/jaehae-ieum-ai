"""LLM 호출 로그(llm_call)와 JSONL 호출 기록. 규칙: TECH.md "로그와 프롬프트 버전".

API 키, 사진 데이터(data URL), 개인정보는 남기지 않는다.
"""

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.llm.pricing import estimate_cost_usd

logger = logging.getLogger("app.llm.call")

DATE_FORMAT = "%Y-%m-%d"


@dataclass
class LLMCallRecord:
    agent: str
    report_id: str | None
    prompt_version: str
    prompt_hash: str
    model: str | None
    reasoning_effort: str | None
    latency_ms: int = 0
    input_tokens: int | None = None
    cached_tokens: int | None = None
    output_tokens: int | None = None
    reasoning_tokens: int | None = None
    cost_usd: float | None = None
    result: str = "OK"  # 성공이면 OK, 실패면 오류 코드
    response_id: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now().astimezone().isoformat())

    def set_usage(self, model: str | None, usage: Any) -> None:
        """OpenAI ResponseUsage 에서 토큰 수와 예상 비용을 채운다."""
        if usage is None:
            return
        in_details = getattr(usage, "input_tokens_details", None)
        out_details = getattr(usage, "output_tokens_details", None)
        self.input_tokens = usage.input_tokens
        self.output_tokens = usage.output_tokens
        self.cached_tokens = getattr(in_details, "cached_tokens", 0) or 0
        self.reasoning_tokens = getattr(out_details, "reasoning_tokens", 0) or 0
        self.cost_usd = estimate_cost_usd(
            model,
            input_tokens=self.input_tokens,
            cached_tokens=self.cached_tokens,
            cache_write_tokens=getattr(in_details, "cache_write_tokens", 0) or 0,
            output_tokens=self.output_tokens,
        )


def input_summary(content: list[dict]) -> list[dict]:
    """입력에서 사진 데이터를 빼고 텍스트만 남긴다. 사진은 앞의 evidence_id 설명으로 알 수 있다."""
    return [
        {"type": "input_text", "text": c["text"]}
        if c.get("type") == "input_text"
        else {"type": c.get("type"), "omitted": True}
        for c in content
    ]


def write(
    record: LLMCallRecord,
    *,
    log_dir: Path | None,
    content: list[dict],
    output: dict | None,
) -> None:
    """llm_call 로그 한 줄을 남기고, log_dir 이 있으면 JSONL에 입력·응답과 함께 저장한다."""
    data = asdict(record)
    logger.info("llm_call %s", json.dumps(data, ensure_ascii=False))
    if log_dir is None:
        return
    entry = {**data, "input": input_summary(content), "output": output}
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        path = log_dir / f"{datetime.now().astimezone().strftime(DATE_FORMAT)}.jsonl"
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        # 기록 저장 실패가 분석 결과를 막지 않게 한다.
        logger.exception("LLM 호출 기록을 저장하지 못했습니다: %s", log_dir)
