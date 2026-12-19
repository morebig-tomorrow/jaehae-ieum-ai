"""Report Review: 사진 관찰 현상, 증거 품질, 부족한 증거, 촬영 가이드."""

from app.agents.base import AgentError, keep_known_evidence_ids
from app.config import Settings
from app.mocks.review import mock_review
from app.schemas.common import AIMode, ErrorCode, NextAction
from app.schemas.review import ReviewAnalysis, ReviewRequest, ReviewResult


async def _analyze_live(req: ReviewRequest, settings: Settings) -> ReviewAnalysis:
    raise AgentError(ErrorCode.NOT_IMPLEMENTED, "실제 AI 분석은 아직 준비 중입니다.")


async def run(req: ReviewRequest, settings: Settings) -> tuple[ReviewResult, NextAction]:
    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_review(req)
    else:
        analysis = await _analyze_live(req, settings)
    analysis = keep_known_evidence_ids(analysis, (e.evidence_id for e in req.observation.evidences))

    result = ReviewResult(**dict(analysis))
    if result.missing_evidence:
        return result, NextAction.REQUEST_MORE_EVIDENCE
    return result, NextAction.READY_TO_SUBMIT
