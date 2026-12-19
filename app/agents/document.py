"""Document: 보완 요청서·조사대장의 의견 초안, 미확인 항목, 근거 ID.

고정 필드(신고 정보, 면적, 체크리스트 결과)는 Backend가 템플릿에 매핑한다.
"""

from datetime import datetime

from app.agents.base import AgentError, evidence_ids_of, keep_known_evidence_ids
from app.agents.formatting import OBSERVATION_TYPE_LABELS, area
from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import evidence_caption
from app.mocks.document import mock_inspection, mock_supplement
from app.prompts import document_supplement
from app.schemas.common import (
    DISASTER_LABELS,
    AIMode,
    ErrorCode,
    Finding,
    NextAction,
    ObservationInput,
)
from app.schemas.document import (
    ChecklistValue,
    InspectionDocumentRequest,
    InspectionDocumentResult,
    InspectionDraft,
    SupplementDocumentRequest,
    SupplementDocumentResult,
    SupplementDraft,
    UnconfirmedItem,
)


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def _ids(ids: list[str]) -> str:
    return ", ".join(ids) if ids else "없음"


def supplement_report_text(req: SupplementDocumentRequest) -> str:
    """신고 내용과 농민 추정 면적 변화(temporal 결과의 코드 계산값). 개인정보는 받지 않는다."""
    r = req.report
    change = req.temporal_result.area_change
    lines = [
        "## 신고 내용",
        f"- 신고 번호: {r.report_id}",
        f"- 재해 유형: {DISASTER_LABELS[r.disaster_type] if r.disaster_type else '미상'}",
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 지역: {r.region or '미상'}",
        f"- 작물: {r.crop_type or '미상'}",
        f"- 농민 추정 피해 면적 변화: {area(change.before_m2)} → {area(change.after_m2)}"
        " (농민 추정값, 공식 확인값 아님)",
    ]
    return "\n".join(lines)


def observation_text(obs: ObservationInput, role: str) -> str:
    """관찰 기록을 글로 옮긴다. 사진은 보내지 않고 evidence_id 와 촬영 정보만 적는다."""
    lines = [
        f"## {role}: {obs.observation_id} ({OBSERVATION_TYPE_LABELS[obs.observation_type]})",
        f"- 관찰일: {_date(obs.observed_at)}",
        f"- 농민 설명: {obs.description or '없음'}",
        f"- 농민이 고른 증상: {', '.join(obs.symptoms) or '없음'}",
        f"- 사진 {len(obs.evidences)}장:",
        *(f"  - {evidence_caption(e)}" for e in obs.evidences),
    ]
    return "\n".join(lines)


def _finding_line(f: Finding) -> str:
    return (
        f"- {f.phenomenon} [출처 {f.source}, 확실성 {f.certainty}]: {f.description}"
        f" (근거: {_ids(f.evidence_ids)})"
    )


def temporal_text(req: SupplementDocumentRequest) -> str:
    """/ai/temporal 결과. 사진 관찰 내용은 여기에 적힌 것만 의견에 쓴다."""
    t = req.temporal_result
    lines = [
        "## 시점 비교 결과",
        f"- 비교 가능성: {t.comparability} ({t.comparability_reason})",
        "- 새로 기록된 현상:",
        *(f"  {_finding_line(f)}" for f in t.new_observations),
        "- 계속 보이는 현상:",
        *(f"  {_finding_line(f)}" for f in t.persistent_observations),
        "- 항목별 비교:",
        *(
            f"  - {row.item}: {row.before} → {row.after} [{row.change}]"
            f" (근거: {_ids(row.evidence_ids)})"
            for row in t.comparison
        ),
        "- 불확실성:",
        *(f"  - {u}" for u in t.uncertainty),
        "- 확인할 사항:",
        *(f"  - {i.item}: {i.reason}" for i in t.review_items),
        f"- 보완 권장 사유: {t.supplement_reason or '없음'}",
    ]
    return "\n".join(lines)


async def _supplement_live(req: SupplementDocumentRequest, settings: Settings) -> SupplementDraft:
    texts = [
        supplement_report_text(req),
        observation_text(req.initial_observation, "최초 관찰"),
        observation_text(req.current_observation, "이번 관찰"),
        temporal_text(req),
        "위 기록과 시점 비교 결과만으로 보완 요청서 의견 초안을 작성하세요.",
    ]
    return await get_llm_client(settings).structured(
        agent="document",
        report_id=req.report.report_id,
        prompt_version=document_supplement.VERSION,
        instructions=document_supplement.INSTRUCTIONS,
        content=[{"type": "input_text", "text": t} for t in texts],
        output_model=SupplementDraft,
    )


async def _inspection_live(req: InspectionDocumentRequest, settings: Settings) -> InspectionDraft:
    raise AgentError(ErrorCode.NOT_IMPLEMENTED, "실제 AI 분석은 아직 준비 중입니다.")


def unconfirmed_items(req: InspectionDocumentRequest) -> list[UnconfirmedItem]:
    """미입력·확인 불가 항목을 코드로 정리한다. AI가 채우지 않는다."""
    ins = req.inspection
    items = [
        UnconfirmedItem(
            item_id=r.item_id,
            label=r.label,
            reason=r.memo or "현장에서 확인할 수 없음",
        )
        for r in ins.checklist_results
        if r.value == ChecklistValue.UNABLE_TO_CONFIRM
    ]
    items += [
        UnconfirmedItem(item_id=r.item_id, label=r.label, reason="미입력")
        for r in ins.checklist_results
        if r.value is None and r.measured_value is None
    ]
    if ins.inspected_damage_area_m2 is None:
        items.append(UnconfirmedItem(label="실제 피해 면적", reason="미측정"))
    return items


async def _supplement(
    req: SupplementDocumentRequest, settings: Settings
) -> SupplementDocumentResult:
    allowed = evidence_ids_of([req.initial_observation, req.current_observation])
    if settings.ai_mode == AIMode.MOCK:
        draft = mock_supplement(req)
    else:
        draft = await _supplement_live(req, settings)
    draft = keep_known_evidence_ids(draft, allowed)
    return SupplementDocumentResult(
        **dict(draft),
        evidence_ids=[e.evidence_id for e in req.current_observation.evidences],
    )


async def _inspection(
    req: InspectionDocumentRequest, settings: Settings
) -> InspectionDocumentResult:
    ins = req.inspection
    allowed = evidence_ids_of(req.observations) + ins.evidence_ids
    allowed += [i for r in ins.checklist_results for i in r.evidence_ids]
    if settings.ai_mode == AIMode.MOCK:
        draft = mock_inspection(req)
    else:
        draft = await _inspection_live(req, settings)
    draft = keep_known_evidence_ids(draft, allowed)
    return InspectionDocumentResult(
        **dict(draft),
        unconfirmed_items=unconfirmed_items(req),
        evidence_ids=ins.evidence_ids,
    )


async def run(
    req: SupplementDocumentRequest | InspectionDocumentRequest, settings: Settings
) -> tuple[SupplementDocumentResult | InspectionDocumentResult, NextAction]:
    if isinstance(req, SupplementDocumentRequest):
        result = await _supplement(req, settings)
    else:
        result = await _inspection(req, settings)
    return result, NextAction.AWAIT_OFFICER_REVIEW
