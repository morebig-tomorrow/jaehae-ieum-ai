"""Temporal Evidence: 이전·현재 관찰 비교, 비교 가능성, 보완 권장."""

from app.agents.base import AgentError, evidence_ids_of, keep_known_evidence_ids
from app.agents.formatting import sort_observations
from app.config import Settings
from app.mocks.temporal import mock_temporal
from app.schemas.common import AIMode, ErrorCode, NextAction
from app.schemas.temporal import AreaChange, TemporalAnalysis, TemporalRequest, TemporalResult


def area_change(req: TemporalRequest) -> AreaChange:
    """농민 추정 면적 변화. 이전 관찰의 가장 최근 값, 없으면 최초 신고 면적과 비교한다."""
    before = next(
        (
            o.estimated_damage_area_m2
            for o in reversed(sort_observations(req.previous_observations))
            if o.estimated_damage_area_m2 is not None
        ),
        req.report.initial_damage_area_m2,
    )
    return AreaChange(before_m2=before, after_m2=req.current_observation.estimated_damage_area_m2)


async def _analyze_live(req: TemporalRequest, settings: Settings) -> TemporalAnalysis:
    raise AgentError(ErrorCode.NOT_IMPLEMENTED, "실제 AI 분석은 아직 준비 중입니다.")


async def run(req: TemporalRequest, settings: Settings) -> tuple[TemporalResult, NextAction]:
    all_ids = evidence_ids_of([*req.previous_observations, req.current_observation])

    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_temporal(req)
    else:
        analysis = await _analyze_live(req, settings)
    analysis = keep_known_evidence_ids(analysis, all_ids)

    # 농민 추정 면적이 늘면 AI 판단과 관계없이 보완을 권장한다.
    change = area_change(req)
    area_increased = (
        change.before_m2 is not None
        and change.after_m2 is not None
        and change.after_m2 > change.before_m2
    )
    recommended = analysis.supplement_recommended or area_increased
    reason = analysis.supplement_reason
    if recommended and not reason:
        reason = "농민 추정 피해 면적이 늘었습니다."

    result = TemporalResult(
        **(dict(analysis) | {"supplement_recommended": recommended, "supplement_reason": reason}),
        current_observation_id=req.current_observation.observation_id,
        compared_observation_ids=[o.observation_id for o in req.previous_observations],
        area_change=change,
        evidence_ids=all_ids,
    )
    next_action = NextAction.CREATE_SUPPLEMENT_DRAFT if recommended else NextAction.RECORD_ONLY
    return result, next_action
