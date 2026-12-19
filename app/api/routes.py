"""/ai/* 라우터. 각 엔드포인트는 Agent의 run() 을 공통 실행기로 감싸 호출한다."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel

from app import demo_data
from app.agents import document, photo_check, plan, review
from app.agents.base import execute
from app.config import Settings, get_settings
from app.schemas.common import AIResponse
from app.schemas.document import DocumentRequest, DocumentResult
from app.schemas.photo_check import PhotoCheckRequest, PhotoCheckResult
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


@router.post(
    "/photo-check",
    response_model=AIResponse[PhotoCheckResult],
    summary="사진 한 장 촬영 적합성 확인",
)
async def check_photo(
    req: Annotated[
        PhotoCheckRequest,
        Body(openapi_examples=_examples(whole_tree=demo_data.photo_check_request())),
    ],
    settings: SettingsDep,
):
    return await execute(
        req.check_id,
        lambda: photo_check.run(req, settings),
        agent="photo-check",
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
