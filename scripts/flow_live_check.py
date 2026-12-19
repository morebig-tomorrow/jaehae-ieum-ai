"""시연 사례를 review → plan → 조사대장 순서로 실제 OpenAI에 이어서 요청한다. (과금)

앞 단계의 실제 결과를 다음 단계 입력으로 넘긴다. 추가 피해 기록(temporal, 보완 요청서)은
빼고 최초 신고(보강 사진 포함)만 쓴다. 현장조사 결과는 시연 사례의 12/13 입력을 쓴다.
LLM_LOG_DIR 을 지정하면 호출 기록이 JSONL로 남는다.

    uv run python -m scripts.flow_live_check
"""

import asyncio
import json
import logging
import time

from app import demo_data
from app.agents import document, plan, review
from app.agents.base import execute
from app.config import Settings
from app.schemas.common import AIResponse
from app.schemas.plan import PlanRequest
from app.schemas.review import ReviewResult


async def _step(name: str, report_id: str, run, settings: Settings) -> AIResponse:
    started = time.perf_counter()
    response = await execute(
        report_id,
        run,
        agent=name,
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    print(
        f"\n===== {name}: success={response.success} next_action={response.next_action} "
        f"elapsed={time.perf_counter() - started:.1f}s"
    )
    print(json.dumps(response.model_dump(mode="json")["result"], ensure_ascii=False, indent=2))
    for error in response.errors:
        print(f"error: {error.code} {error.message}")
    return response


async def main() -> None:
    settings = Settings(ai_mode="live")
    report = demo_data.report()
    observation = demo_data.initial_observation(reinforced=True)
    print(f"model={settings.openai_model} effort={settings.openai_reasoning_effort}")

    review_req = demo_data.review_request(reinforced=True)
    res = await _step(
        "review", report.report_id, lambda: review.run(review_req, settings), settings
    )
    if not res.success:
        return

    plan_req = PlanRequest(
        report=report,
        observations=[observation],
        review_result=ReviewResult.model_validate(res.result.model_dump()),
        waiting_days=6,
    )
    res = await _step("plan", report.report_id, lambda: plan.run(plan_req, settings), settings)
    if not res.success:
        return

    inspection_req = demo_data.inspection_request()
    inspection_req.observations = [observation]
    await _step(
        "document", report.report_id, lambda: document.run(inspection_req, settings), settings
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
