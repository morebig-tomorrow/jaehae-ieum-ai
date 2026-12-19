"""/ai/* 라우터. 각 엔드포인트는 Agent의 run() 을 공통 실행기로 감싸 호출한다."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel

from app import demo_data
from app.agents import document, fruit_count, plan, review
from app.agents.base import execute
from app.config import Settings, get_settings
from app.schemas.common import AIResponse
from app.schemas.document import DocumentRequest, DocumentResult
from app.schemas.fruit_count import FruitCountRequest, FruitCountResult
from app.schemas.plan import PlanRequest, PlanResult
from app.schemas.review import ReviewRequest, ReviewResult

router = APIRouter(prefix="/ai", tags=["ai"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _examples(**models: BaseModel) -> dict:
    return {
        name: {"summary": f"시연 사례 {name}", "value": model.model_dump(mode="json")}
        for name, model in models.items()
    }


@router.post("/review", response_model=AIResponse[ReviewResult], summary="신고서·사진 AI 사전검토")
async def review_report(
    req: Annotated[
        ReviewRequest,
        Body(
            openapi_examples=_examples(
                initial=demo_data.review_request(),
                reinforced=demo_data.review_request(reinforced=True),
                retake=demo_data.review_retake_request(),
            )
        ),
    ],
    settings: SettingsDep,
):
    return await execute(
        req.report.report_id,
        lambda: review.run(req, settings),
        agent="review",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )


@router.post("/plan", response_model=AIResponse[PlanResult], summary="현장조사 체크리스트·복잡도")
async def plan_inspection(
    req: Annotated[
        PlanRequest,
        Body(openapi_examples=_examples(timeline=demo_data.plan_request())),
    ],
    settings: SettingsDep,
):
    return await execute(
        req.report.report_id,
        lambda: plan.run(req, settings),
        agent="plan",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )


@router.post(
    "/document",
    response_model=AIResponse[DocumentResult],
    summary="조사대장 의견 초안",
)
async def draft_document(
    req: Annotated[
        DocumentRequest,
        Body(openapi_examples=_examples(inspection=demo_data.inspection_request())),
    ],
    settings: SettingsDep,
):
    return await execute(
        req.report.report_id,
        lambda: document.run(req, settings),
        agent="document",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )


@router.post(
    "/fruit-count",
    response_model=AIResponse[FruitCountResult],
    summary="표본 나무 낙과·착과 사진 카운트 (제안값)",
)
async def count_fruits(
    req: Annotated[
        FruitCountRequest,
        Body(
            openapi_examples=_examples(
                sample=demo_data.fruit_count_request(),
                retake=demo_data.fruit_count_request(retake=True),
            )
        ),
    ],
    settings: SettingsDep,
):
    return await execute(
        req.report_id,
        lambda: fruit_count.run(req, settings),
        agent="fruit-count",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
