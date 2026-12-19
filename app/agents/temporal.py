"""Temporal Evidence: 이전·현재 관찰 비교, 비교 가능성, 보완 권장."""

from datetime import datetime

from app.agents.base import evidence_ids_of, keep_known_refs
from app.agents.formatting import (
    OBSERVATION_TYPE_LABELS,
    item_label,
    quantity,
    same_unit,
    sort_observations,
    symptoms_text,
)
from app.agents.prompt_text import damage_item_lines, disaster_lines
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_content
from app.mocks.temporal import mock_temporal
from app.prompts.temporal import INSTRUCTIONS, VERSION
from app.schemas.common import AIMode, DamageQuantity, NextAction, ObservationInput
from app.schemas.temporal import AreaChange, TemporalAnalysis, TemporalRequest, TemporalResult


def _estimate(obs: ObservationInput, item_no: int) -> DamageQuantity | None:
    return next((e.reported_quantity for e in obs.item_estimates if e.item_no == item_no), None)


def area_changes(req: TemporalRequest) -> list[AreaChange]:
    """피해 항목별 신고인 추정 피해물량 변화.

    이전 관찰의 가장 최근 값, 없으면 최초 신고값과 비교한다.
    단위가 같을 때만 늘었는지 판단하고, 단위를 환산하지 않는다.
    """
    previous = list(reversed(sort_observations(req.previous_observations)))
    changes = []
    for item in req.report.damage_items:
        before = next(
            (q for o in previous if (q := _estimate(o, item.item_no)) is not None),
            item.reported_quantity,
        )
        after = _estimate(req.current_observation, item.item_no)
        increased = after.value > before.value if same_unit(before, after) else None
        changes.append(
            AreaChange(
                damage_item_no=item.item_no,
                facility_name=item.facility_name,
                before=before,
                after=after,
                increased=increased,
            )
        )
    return changes


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def report_text(req: TemporalRequest) -> str:
    """신고 정보와 코드가 계산한 신고인 추정 면적 변화. 개인정보는 계약에서부터 받지 않는다."""
    r = req.report
    lines = [
        "## 신고 내용",
        *disaster_lines(r),
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 지역: {r.region or '미상'}",
        *damage_item_lines(r),
        "- 항목별 신고인 추정 피해물량 변화 (신고인 추정값, 공식 확인값 아님):",
    ]
    lines += [
        f"  - {c.damage_item_no}번 {item_label(i)}: {quantity(c.before)} → {quantity(c.after)}"
        for c, i in zip(area_changes(req), r.damage_items, strict=True)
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
    analysis = keep_known_refs(analysis, all_ids, [i.item_no for i in req.report.damage_items])

    # 어느 항목이든 신고인 추정 피해물량이 늘면 AI 판단과 관계없이 보완을 권장한다.
    changes = area_changes(req)
    increased = [c for c in changes if c.increased]
    recommended = analysis.supplement_recommended or bool(increased)
    reason = analysis.supplement_reason
    if recommended and not reason:
        names = ", ".join(f"{c.damage_item_no}번" for c in increased)
        reason = f"신고인 추정 피해물량이 늘었습니다({names})."

    result = TemporalResult(
        **(dict(analysis) | {"supplement_recommended": recommended, "supplement_reason": reason}),
        current_observation_id=req.current_observation.observation_id,
        compared_observation_ids=[o.observation_id for o in req.previous_observations],
        area_changes=changes,
        evidence_ids=all_ids,
    )
    next_action = NextAction.CREATE_SUPPLEMENT_DRAFT if recommended else NextAction.RECORD_ONLY
    return result, next_action
