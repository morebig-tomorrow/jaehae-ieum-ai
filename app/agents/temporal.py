"""Temporal Evidence: 이전·현재 관찰 비교, 비교 가능성, 보완 권장."""

from datetime import datetime

from app.agents.base import evidence_ids_of, keep_known_evidence_ids
from app.agents.formatting import (
    OBSERVATION_TYPE_LABELS,
    area,
    sort_observations,
    symptoms_text,
)
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.mocks.temporal import mock_temporal
from app.prompts.temporal import INSTRUCTIONS, VERSION
from app.schemas.common import DISASTER_LABELS, AIMode, NextAction, ObservationInput
from app.schemas.temporal import AreaChange, TemporalAnalysis, TemporalRequest, TemporalResult


def area_change(req: TemporalRequest) -> AreaChange:
    """신고인 추정 면적 변화. 이전 관찰의 가장 최근 값, 없으면 최초 신고 면적과 비교한다."""
    before = next(
        (
            o.estimated_damage_area_m2
            for o in reversed(sort_observations(req.previous_observations))
            if o.estimated_damage_area_m2 is not None
        ),
        req.report.initial_damage_area_m2,
    )
    return AreaChange(before_m2=before, after_m2=req.current_observation.estimated_damage_area_m2)


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def report_text(req: TemporalRequest) -> str:
    """신고 정보와 코드가 계산한 신고인 추정 면적 변화. 개인정보는 계약에서부터 받지 않는다."""
    r = req.report
    change = area_change(req)
    lines = [
        "## 신고 내용",
        f"- 재해 유형: {DISASTER_LABELS[r.disaster_type] if r.disaster_type else '미상'}",
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 지역: {r.region or '미상'}",
        f"- 작물: {r.crop_type or '미상'}",
        f"- 신고인 추정 피해 면적 변화: {area(change.before_m2) if change.before_m2 else '미상'}"
        f" → {area(change.after_m2) if change.after_m2 else '미상'}"
        " (신고인 추정값, 공식 확인값 아님)",
    ]
    return "\n".join(lines)


def observation_header(obs: ObservationInput, role: str) -> str:
    lines = [
        f"## {role}: {obs.observation_id} ({OBSERVATION_TYPE_LABELS[obs.observation_type]})",
        f"- 관찰일: {_date(obs.observed_at)}",
        f"- 신고인 설명: {obs.description or '없음'}",
        f"- 신고인이 고른 증상: {symptoms_text(obs)}",
        f"- 첨부 사진: {len(obs.evidences)}장",
    ]
    return "\n".join(lines)


async def _analyze_live(req: TemporalRequest, settings: Settings) -> TemporalAnalysis:
    content = [{"type": "input_text", "text": report_text(req)}]
    observations = [(o, "이전 관찰") for o in sort_observations(req.previous_observations)]
    observations.append((req.current_observation, "이번 관찰"))
    for obs, role in observations:
        content.append({"type": "input_text", "text": observation_header(obs, role)})
        content += await evidence_content(
            obs.evidences,
            max_edge_px=settings.image_max_edge_px,
            timeout_seconds=settings.image_fetch_timeout_seconds,
        )
    content.append(
        {"type": "input_text", "text": "이전 관찰과 이번 관찰을 기준에 맞게 비교하세요."}
    )
    return await get_llm_client(settings).structured(
        agent="temporal",
        report_id=req.report.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=TemporalAnalysis,
    )


async def run(req: TemporalRequest, settings: Settings) -> tuple[TemporalResult, NextAction]:
    all_ids = evidence_ids_of([*req.previous_observations, req.current_observation])

    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_temporal(req)
    else:
        analysis = await _analyze_live(req, settings)
    analysis = keep_known_evidence_ids(analysis, all_ids)

    # 신고인 추정 면적이 늘면 AI 판단과 관계없이 보완을 권장한다.
    change = area_change(req)
    area_increased = (
        change.before_m2 is not None
        and change.after_m2 is not None
        and change.after_m2 > change.before_m2
    )
    recommended = analysis.supplement_recommended or area_increased
    reason = analysis.supplement_reason
    if recommended and not reason:
        reason = "신고인 추정 피해 면적이 늘었습니다."

    result = TemporalResult(
        **(dict(analysis) | {"supplement_recommended": recommended, "supplement_reason": reason}),
        current_observation_id=req.current_observation.observation_id,
        compared_observation_ids=[o.observation_id for o in req.previous_observations],
        area_change=change,
        evidence_ids=all_ids,
    )
    next_action = NextAction.CREATE_SUPPLEMENT_DRAFT if recommended else NextAction.RECORD_ONLY
    return result, next_action
