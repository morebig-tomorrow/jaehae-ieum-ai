"""LLM 입력 글을 만드는 헬퍼. 사진 없이 글로 보내는 Agent(Planning, Document)가 같이 쓴다."""

from datetime import datetime

from app.agents.formatting import (
    OBSERVATION_TYPE_LABELS,
    area,
    item_label,
    quantity,
    symptoms_text,
)
from app.llm.images import evidence_caption
from app.schemas.common import Finding, ObservationInput, ReportInput, disaster_label


def date_text(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def ids_text(ids: list[str]) -> str:
    return ", ".join(ids) if ids else "없음"


def disaster_lines(r: ReportInput) -> list[str]:
    """신고 때 고른 재해 사건. AI가 바꾸거나 판정하지 않는 값이다."""
    return [
        f"- 재해 사건: {r.disaster_name or '미상'}",
        f"- 재해 유형: {disaster_label(r.disaster_type)} (신고 때 정해진 값)",
    ]


def damage_item_lines(r: ReportInput) -> list[str]:
    """신고서 피해내용 ①~⑩. 번호(item_no)를 damage_item_no 로 인용하게 한다."""
    if not r.damage_items:
        return ["- 피해 항목: 미입력"]
    lines = ["- 피해 항목 (신고서 피해내용, 번호를 damage_item_no 로 쓴다):"]
    for item in r.damage_items:
        total = area(item.total_area_m2) if item.total_area_m2 is not None else "미상"
        lines.append(
            f"  - {item.item_no}번 {item_label(item)}: 총면적 {total}, "
            f"신고 피해물량 {quantity(item.reported_quantity)} (신고인 추정값)"
        )
    return lines


def report_lines(r: ReportInput) -> list[str]:
    """신고 기본 정보. 개인정보는 계약에서부터 받지 않는다."""
    return [
        "## 신고 내용",
        f"- 신고 번호: {r.report_id}",
        *disaster_lines(r),
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {date_text(r.reported_at)}",
        f"- 지역: {r.region or '미상'}",
        *damage_item_lines(r),
    ]


def observation_text(obs: ObservationInput, role: str) -> str:
    """관찰 기록을 글로 옮긴다. 사진은 보내지 않고 evidence_id 와 촬영 정보만 적는다."""
    lines = [
        f"## {role}: {obs.observation_id} ({OBSERVATION_TYPE_LABELS[obs.observation_type]})",
        f"- 관찰일: {date_text(obs.observed_at)}",
        f"- 신고인 설명: {obs.description or '없음'}",
        f"- 신고인이 고른 증상: {symptoms_text(obs)}",
    ]
    lines.append(f"- 사진 {len(obs.evidences)}장:")
    lines += [f"  - {evidence_caption(e)}" for e in obs.evidences]
    return "\n".join(lines)


def finding_line(f: Finding) -> str:
    return (
        f"- {f.phenomenon} [출처 {f.source}, 확실성 {f.certainty}]: {f.description}"
        f" (근거: {ids_text(f.evidence_ids)})"
    )
