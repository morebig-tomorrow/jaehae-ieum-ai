"""Photo Check: 사진 한 장이 고른 촬영 대상을 또렷하게 담았는지.

LLM은 품질 값과 안내 문장만 채우고, 써도 되는지(status)와 이유(issues)는 코드가 정한다.
"""

from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.prompts.photo_check import INSTRUCTIONS, VERSION
from app.schemas.common import (
    PHOTO_SUBJECT_LABELS,
    EvidenceInput,
    NextAction,
    Quality,
    disaster_label,
)
from app.schemas.photo_check import (
    PhotoCheckAnalysis,
    PhotoCheckRequest,
    PhotoCheckResult,
    PhotoCheckStatus,
    PhotoIssue,
    SubjectMatch,
)

PHOTO_ID = "PHOTO"


def request_text(req: PhotoCheckRequest) -> str:
    return "\n".join(
        [
            "## 확인할 사진",
            f"- 신고인이 고른 촬영 대상: {req.subject} ({PHOTO_SUBJECT_LABELS[req.subject]})",
            f"- 재해 사건: {req.disaster_name or '미상'}",
            f"- 재해 유형: {disaster_label(req.disaster_type)}",
            f"- 피해시설명: {req.facility_name or '미상'}",
        ]
    )


async def _analyze_live(req: PhotoCheckRequest, settings: Settings) -> PhotoCheckAnalysis:
    photo = EvidenceInput(evidence_id=PHOTO_ID, image_url=req.image_url, subject=req.subject)
    content = [{"type": "input_text", "text": request_text(req)}]
    content += await evidence_content(
        [photo],
        max_edge_px=settings.image_max_edge_px,
        timeout_seconds=settings.image_fetch_timeout_seconds,
    )
    content.append({"type": "input_text", "text": "위 사진의 촬영 상태를 기준에 맞게 확인하세요."})
    return await get_llm_client(settings).structured(
        agent="photo-check",
        report_id=req.check_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=PhotoCheckAnalysis,
    )


def issues_of(analysis: PhotoCheckAnalysis) -> list[PhotoIssue]:
    """다시 찍어야 하는 이유. 순서는 계약대로 초점 → 밝기 → 촬영 대상 → 범위."""
    issues: list[PhotoIssue] = []
    if analysis.focus != Quality.GOOD:
        issues.append(PhotoIssue.FOCUS)
    if analysis.brightness != Quality.GOOD:
        issues.append(PhotoIssue.BRIGHTNESS)
    if analysis.subject_match != SubjectMatch.MATCH:
        issues.append(PhotoIssue.SUBJECT_MISMATCH)
    if analysis.coverage == Quality.POOR:
        issues.append(PhotoIssue.COVERAGE)
    return issues


async def run(req: PhotoCheckRequest, settings: Settings) -> tuple[PhotoCheckResult, NextAction]:
    analysis = await _analyze_live(req, settings)
    issues = issues_of(analysis)
    status = PhotoCheckStatus.RETAKE if issues else PhotoCheckStatus.SUITABLE
    result = PhotoCheckResult(**dict(analysis), status=status, issues=issues)
    if issues:
        return result, NextAction.REQUEST_MORE_EVIDENCE
    return result, NextAction.READY_TO_SUBMIT
