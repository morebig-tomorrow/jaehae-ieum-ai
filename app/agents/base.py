"""Agent 공통 실행기와 evidence_id 필터."""

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Iterable

from pydantic import BaseModel

from app.schemas.common import (
    AIMode,
    AIResponse,
    ErrorCode,
    ErrorDetail,
    NextAction,
    ObservationInput,
)

logger = logging.getLogger(__name__)
run_logger = logging.getLogger("app.agents.run")


class AgentError(Exception):
    """Agent가 결과를 만들지 못한 경우. 공통 응답에서 success=false 로 바뀐다."""

    def __init__(self, code: ErrorCode, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


async def execute[T](
    report_id: str | None,
    run: Callable[[], Awaitable[tuple[T, NextAction]]],
    *,
    agent: str,
    timeout_seconds: float,
    mode: AIMode,
) -> AIResponse[T]:
    """Agent를 실행하고 공통 응답으로 감싼다.

    어떤 실패도 예외로 내보내지 않는다. Backend는 success=false 를 받으면
    next_action=MANUAL_INPUT 에 따라 수동 입력으로 넘어간다.
    """
    started = time.perf_counter()
    response = await _run(report_id, run, timeout_seconds=timeout_seconds, mode=mode)
    run_logger.info(
        "agent_run %s",
        json.dumps(
            {
                "agent": agent,
                "report_id": report_id,
                "mode": mode,
                "elapsed_ms": round((time.perf_counter() - started) * 1000),
                "result": "OK" if response.success else response.errors[0].code,
            },
            ensure_ascii=False,
        ),
    )
    return response


async def _run[T](
    report_id: str | None,
    run: Callable[[], Awaitable[tuple[T, NextAction]]],
    *,
    timeout_seconds: float,
    mode: AIMode,
) -> AIResponse[T]:
    try:
        result, next_action = await asyncio.wait_for(run(), timeout=timeout_seconds)
        return AIResponse[T](
            success=True,
            report_id=report_id,
            result=result,
            next_action=next_action,
            mode=mode,
        )
    except TimeoutError:
        error = ErrorDetail(
            code=ErrorCode.LLM_TIMEOUT,
            message=f"AI 분석이 {timeout_seconds:g}초 안에 끝나지 않았습니다.",
        )
    except AgentError as e:
        error = ErrorDetail(code=e.code, message=e.message)
    except Exception:
        logger.exception("agent failed (report_id=%s)", report_id)
        error = ErrorDetail(
            code=ErrorCode.INTERNAL_ERROR, message="AI 분석 중 오류가 발생했습니다."
        )
    return AIResponse[T](
        success=False,
        report_id=report_id,
        next_action=NextAction.MANUAL_INPUT,
        errors=[error],
        mode=mode,
    )


def evidence_ids_of(observations: Iterable[ObservationInput]) -> list[str]:
    """관찰 목록에 들어 있는 사진 ID를 순서대로 모은다."""
    return [e.evidence_id for obs in observations for e in obs.evidences]


def keep_known_evidence_ids[M: BaseModel](model: M, allowed: Iterable[str]) -> M:
    """모델 안의 모든 evidence_ids 목록에서 요청에 없던 ID를 지운다.

    LLM이 없는 사진 ID를 만들어도 결과가 가짜 근거에 연결되지 않게 한다.
    """
    allowed_set = set(allowed)
    dropped: set[str] = set()

    def clean(value):
        if isinstance(value, BaseModel):
            updates = {}
            for name in type(value).model_fields:
                current = getattr(value, name)
                if name == "evidence_ids" and isinstance(current, list):
                    kept = [i for i in current if i in allowed_set]
                    if len(kept) != len(current):
                        dropped.update(set(current) - allowed_set)
                        updates[name] = kept
                else:
                    cleaned = clean(current)
                    if cleaned is not current:
                        updates[name] = cleaned
            return value.model_copy(update=updates) if updates else value
        if isinstance(value, list):
            cleaned_list = [clean(v) for v in value]
            if any(a is not b for a, b in zip(cleaned_list, value, strict=True)):
                return cleaned_list
        return value

    result = clean(model)
    if dropped:
        logger.warning("dropped unknown evidence ids: %s", sorted(dropped))
    return result


def keep_known_item_nos[M: BaseModel](model: M, allowed: Iterable[int]) -> M:
    """모델 안의 모든 damage_item_no 중 요청에 없던 번호를 null(신고 전체)로 바꾼다."""
    allowed_set = set(allowed)

    def clean(value):
        if isinstance(value, BaseModel):
            updates = {}
            for name in type(value).model_fields:
                current = getattr(value, name)
                if name == "damage_item_no":
                    if current is not None and current not in allowed_set:
                        updates[name] = None
                else:
                    cleaned = clean(current)
                    if cleaned is not current:
                        updates[name] = cleaned
            return value.model_copy(update=updates) if updates else value
        if isinstance(value, list):
            cleaned_list = [clean(v) for v in value]
            if any(a is not b for a, b in zip(cleaned_list, value, strict=True)):
                return cleaned_list
        return value

    result = clean(model)
    if result is not model:
        logger.warning("dropped unknown damage_item_no (allowed: %s)", sorted(allowed_set))
    return result


def keep_known_refs[M: BaseModel](
    model: M, evidence_ids: Iterable[str], item_nos: Iterable[int]
) -> M:
    """요청에 없던 evidence_id 와 피해 항목 번호를 걸러낸다."""
    return keep_known_item_nos(keep_known_evidence_ids(model, evidence_ids), item_nos)
