"""사진 분석 (review 1단계): 사진 한 장마다 촬영 상태와 보이는 피해 현상.

이전 결과(photo_analysis)가 있는 사진은 다시 분석하지 않는다. 새 사진은 사진마다 따로, 동시에
LLM을 부른다. 써도 되는지(status)와 이유(issues)는 코드가 정한다.
"""

import asyncio

from app.agents.prompt_text import disaster_lines
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.prompts.photo_analysis import INSTRUCTIONS, VERSION
from app.schemas.common import (
    PHOTO_SUBJECT_LABELS,
    EvidenceInput,
    PhotoAnalysis,
    PhotoAnalysisDraft,
    PhotoIssue,
    PhotoStatus,
    PhotoSubject,
    Quality,
    ReportInput,
    SubjectMatch,
)

UNGUIDED = (PhotoSubject.OTHER, PhotoSubject.UNKNOWN)


def facility_of(report: ReportInput, e: EvidenceInput) -> str:
    items = report.damage_items
    item = next((i for i in items if i.item_no == e.damage_item_no), None)
    if item is None and len(items) == 1:
        item = items[0]
    return (item.facility_name if item else None) or "미상"


def photo_text(report: ReportInput, e: EvidenceInput) -> str:
    return "\n".join(
        [
            "## 확인할 사진",
            f"- 신고인이 고른 촬영 대상: {e.subject} ({PHOTO_SUBJECT_LABELS[e.subject]})",
            *disaster_lines(report),
            f"- 피해시설명: {facility_of(report, e)}",
        ]
    )


async def _analyze_live(
    report: ReportInput, e: EvidenceInput, settings: Settings
) -> PhotoAnalysisDraft:
    content = [{"type": "input_text", "text": photo_text(report, e)}]
    content += await evidence_content(
        [e],
        max_edge_px=settings.image_max_edge_px,
        timeout_seconds=settings.image_fetch_timeout_seconds,
    )
    content.append({"type": "input_text", "text": "위 사진을 기준에 맞게 확인하세요."})
    return await get_llm_client(settings).structured(
        agent="photo-analysis",
        report_id=report.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=PhotoAnalysisDraft,
    )


def issues_of(draft: PhotoAnalysisDraft, subject: PhotoSubject) -> list[PhotoIssue]:
    """다시 찍어야 하는 이유. 순서는 계약대로 초점 → 밝기 → 촬영 대상 → 범위."""
    issues: list[PhotoIssue] = []
    if draft.focus != Quality.GOOD:
        issues.append(PhotoIssue.FOCUS)
    if draft.brightness != Quality.GOOD:
        issues.append(PhotoIssue.BRIGHTNESS)
    if subject not in UNGUIDED and draft.subject_match != SubjectMatch.MATCH:
        issues.append(PhotoIssue.SUBJECT_MISMATCH)
    if draft.coverage == Quality.POOR:
        issues.append(PhotoIssue.COVERAGE)
    return issues


def finalize(e: EvidenceInput, draft: PhotoAnalysisDraft) -> PhotoAnalysis:
    """LLM 결과에 status·issues 를 붙인다. 다시 찍을 사진의 현상은 근거로 쓰지 않으므로 버린다."""
    issues = issues_of(draft, e.subject)
    retake = bool(issues)
    data = draft.model_dump()
    if e.subject in UNGUIDED:
        data["subject_match"] = SubjectMatch.UNKNOWN
    if retake:
        data["findings"] = []
    else:
        data["message"] = None
    return PhotoAnalysis(
        **data,
        evidence_id=e.evidence_id,
        subject=e.subject,
        status=PhotoStatus.RETAKE if retake else PhotoStatus.SUITABLE,
        issues=issues,
        reused=False,
    )


async def analyze_photos(
    report: ReportInput, evidences: list[EvidenceInput], settings: Settings
) -> list[PhotoAnalysis]:
    """요청 순서대로 사진별 결과를 만든다. 이전 결과가 있으면 그대로 쓴다."""
    limit = asyncio.Semaphore(settings.photo_analysis_concurrency)

    async def one(e: EvidenceInput) -> PhotoAnalysis:
        reused = e.reusable_analysis()
        if reused is not None:
            return reused.model_copy(update={"reused": True})
        async with limit:
            return finalize(e, await _analyze_live(report, e, settings))

    return list(await asyncio.gather(*(one(e) for e in evidences)))
