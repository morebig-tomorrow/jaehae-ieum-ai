"""Report Review: 사진 관찰 현상, 증거 품질, 부족한 증거, 촬영 가이드."""

from datetime import datetime

from app.agents.base import keep_known_refs
from app.agents.formatting import symptoms_text
from app.agents.prompt_text import damage_item_lines, disaster_lines
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.prompts.review import INSTRUCTIONS, VERSION
from app.schemas.common import NextAction, Quality
from app.schemas.review import (
    EvidenceQualityAnalysis,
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
        *disaster_lines(r),
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 관찰일(이번 사진을 올린 날): {_date(obs.observed_at)}",
        f"- 지역: {r.region or '미상'}",
        *damage_item_lines(r),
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


def overall_quality(q: EvidenceQualityAnalysis) -> Quality:
    """작물 식별·초점·밝기로 종합 품질을 정한다. 범위는 촬영 대상마다 달라 넣지 않는다."""
    values = (q.crop_identifiable, q.focus, q.brightness)
    if Quality.POOR in values:
        return Quality.POOR
    if all(v == Quality.GOOD for v in values):
        return Quality.GOOD
    return Quality.UNKNOWN


def align_evidence_quality(
    analysis: ReviewAnalysis, evidence_ids: list[str]
) -> list[EvidenceQualityItem]:
    """사진마다 품질 항목이 정확히 하나씩, 요청 순서대로 있게 맞추고 overall 을 붙인다."""
    by_id = {q.evidence_id: q for q in analysis.evidence_quality if q.evidence_id in evidence_ids}
    unknown = Quality.UNKNOWN
    missing = EvidenceQualityAnalysis(
        evidence_id="",
        crop_identifiable=unknown,
        focus=unknown,
        brightness=unknown,
        coverage=unknown,
        note="AI가 이 사진의 품질을 평가하지 않았습니다.",
    )
    items = []
    for i in evidence_ids:
        q = by_id.get(i) or missing.model_copy(update={"evidence_id": i})
        items.append(EvidenceQualityItem(**dict(q), overall=overall_quality(q)))
    return items


def build_result(req: ReviewRequest, analysis: ReviewAnalysis) -> ReviewResult:
    """LLM 결과에서 모르는 참조를 걸러내고, 사진별 품질에 overall 을 붙인다."""
    ids = [e.evidence_id for e in req.observation.evidences]
    item_nos = [i.item_no for i in req.report.damage_items]
    analysis = keep_known_refs(analysis, ids, item_nos)
    quality = align_evidence_quality(analysis, ids)
    return ReviewResult(**{**dict(analysis), "evidence_quality": quality})


async def run(req: ReviewRequest, settings: Settings) -> tuple[ReviewResult, NextAction]:
    result = build_result(req, await _analyze_live(req, settings))
    if result.missing_evidence:
        return result, NextAction.REQUEST_MORE_EVIDENCE
    return result, NextAction.READY_TO_SUBMIT
