"""Report Review: 사진 관찰 현상, 증거 품질, 부족한 증거, 촬영 가이드."""

from datetime import datetime

from app.agents.base import keep_known_evidence_ids
from app.agents.formatting import area, symptoms_text
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.mocks.review import mock_review
from app.prompts.review import INSTRUCTIONS, VERSION
from app.schemas.common import DISASTER_LABELS, AIMode, NextAction, Quality
from app.schemas.review import (
    EvidenceQualityItem,
    ReviewAnalysis,
    ReviewRequest,
    ReviewResult,
)


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def report_text(req: ReviewRequest) -> str:
    """신고 내용을 LLM 입력 문장으로 만든다. 개인정보는 계약에서부터 받지 않는다."""
    r, obs = req.report, req.observation
    lines = [
        "## 신고 내용",
        f"- 재해 유형: {DISASTER_LABELS[r.disaster_type] if r.disaster_type else '미상'}",
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 관찰일(이번 사진을 올린 날): {_date(obs.observed_at)}",
        f"- 지역: {r.region or '미상'}",
        f"- 작물: {r.crop_type or '미상'}",
        f"- 경작 면적: {area(r.cultivation_area_m2) if r.cultivation_area_m2 else '미상'}",
        f"- 신고인 추정 피해 면적: "
        f"{area(obs.estimated_damage_area_m2) if obs.estimated_damage_area_m2 else '미상'}"
        " (신고인 추정값, 공식 확인값 아님)",
        f"- 신고인 설명: {obs.description or '없음'}",
        f"- 신고인이 고른 증상: {symptoms_text(obs)}",
        f"- 첨부 사진: {len(obs.evidences)}장",
    ]
    return "\n".join(lines)


async def _analyze_live(req: ReviewRequest, settings: Settings) -> ReviewAnalysis:
    content = [{"type": "input_text", "text": report_text(req)}]
    content += await evidence_content(
        req.observation.evidences,
        max_edge_px=settings.image_max_edge_px,
        timeout_seconds=settings.image_fetch_timeout_seconds,
    )
    content.append({"type": "input_text", "text": "위 신고와 사진을 기준에 맞게 검토하세요."})
    return await get_llm_client(settings).structured(
        agent="review",
        report_id=req.report.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=ReviewAnalysis,
    )


def align_evidence_quality(analysis: ReviewAnalysis, evidence_ids: list[str]) -> ReviewAnalysis:
    """사진마다 품질 항목이 정확히 하나씩, 요청 순서대로 있게 맞춘다."""
    by_id = {q.evidence_id: q for q in analysis.evidence_quality if q.evidence_id in evidence_ids}
    unknown = Quality.UNKNOWN
    items = [
        by_id.get(i)
        or EvidenceQualityItem(
            evidence_id=i,
            crop_identifiable=unknown,
            focus=unknown,
            brightness=unknown,
            coverage=unknown,
            overall=unknown,
            note="AI가 이 사진의 품질을 평가하지 않았습니다.",
        )
        for i in evidence_ids
    ]
    return analysis.model_copy(update={"evidence_quality": items})


async def run(req: ReviewRequest, settings: Settings) -> tuple[ReviewResult, NextAction]:
    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_review(req)
    else:
        analysis = await _analyze_live(req, settings)
    ids = [e.evidence_id for e in req.observation.evidences]
    analysis = align_evidence_quality(keep_known_evidence_ids(analysis, ids), ids)

    result = ReviewResult(**dict(analysis))
    if result.missing_evidence:
        return result, NextAction.REQUEST_MORE_EVIDENCE
    return result, NextAction.READY_TO_SUBMIT
