"""Document: 조사대장의 의견 초안, 미확인 항목, 근거 ID.

고정 필드(신고 정보, 면적, 체크리스트 결과)는 Backend가 템플릿에 매핑한다.
"""

from app.agents.base import evidence_ids_of, keep_known_refs
from app.agents.formatting import item_label, item_no_text, quantity, sort_observations
from app.agents.prompt_text import date_text, ids_text, observation_text, report_lines
from app.config import Settings
from app.llm.client import get_llm_client
from app.prompts import document_inspection
from app.schemas.common import NextAction
from app.schemas.document import (
    ChecklistResult,
    ChecklistValue,
    InspectedItem,
    InspectionDocumentRequest,
    InspectionDocumentResult,
    InspectionDraft,
    UnconfirmedItem,
)

CHECKLIST_VALUE_LABELS = {
    ChecklistValue.MATCH: "일치",
    ChecklistValue.MISMATCH: "불일치",
    ChecklistValue.CONFIRMED: "확인",
    ChecklistValue.NOT_CONFIRMED: "미확인",
    ChecklistValue.NOT_APPLICABLE: "해당 없음",
    ChecklistValue.UNABLE_TO_CONFIRM: "확인 불가",
}


def _checklist_line(r: ChecklistResult) -> str:
    parts = []
    if r.value is not None:
        parts.append(CHECKLIST_VALUE_LABELS[r.value])
    if r.measured_value is not None:
        parts.append(f"측정값 {r.measured_value:,g}{r.measured_unit or '(단위 미상)'}")
    if not parts:
        parts.append("미입력")
    memo = f", 메모: {r.memo}" if r.memo else ""
    return f"- {r.item_id} {r.label}: {', '.join(parts)}{memo} (사진: {ids_text(r.evidence_ids)})"


def _inspected_line(req: InspectionDocumentRequest, r: InspectedItem) -> str:
    item = next((d for d in req.report.damage_items if d.item_no == r.damage_item_no), None)
    name = item_label(item) if item else item_no_text(r.damage_item_no)
    return (
        f"- {r.damage_item_no}번 {name}: {quantity(r.inspected_quantity)}"
        f" (사진: {ids_text(r.evidence_ids)})"
    )


def inspection_text(req: InspectionDocumentRequest, unconfirmed: list[UnconfirmedItem]) -> str:
    """현장조사 결과와 코드가 정리한 미확인 항목."""
    ins = req.inspection
    lines = [
        f"## 현장조사 결과: {ins.inspection_id}",
        f"- 조사일: {date_text(ins.inspected_at)}",
        "- 체크리스트:",
        *(f"  {_checklist_line(r)}" for r in ins.checklist_results),
        "- 항목별 현장 실측 피해물량 (현장 실측값, 확정 피해물량 아님):",
        *(f"  {_inspected_line(req, i)}" for i in ins.item_results),
        f"- 피해 범위 메모: {ins.damage_scope_note or '없음'}",
        f"- 재해 관련성 검토 메모(조사자): {ins.relevance_note or '없음'}",
        f"- 기타 메모: {ins.notes or '없음'}",
        f"- 현장 사진: {ids_text(ins.evidence_ids)}",
        "## 미확인 항목",
        *(f"- {u.label}: {u.reason}" for u in unconfirmed),
    ]
    if not unconfirmed:
        lines.append("- 없음")
    return "\n".join(lines)


async def _inspection_live(
    req: InspectionDocumentRequest, settings: Settings, unconfirmed: list[UnconfirmedItem]
) -> InspectionDraft:
    texts = ["\n".join(report_lines(req.report))]
    texts += [observation_text(o, "관찰") for o in sort_observations(req.observations)]
    texts += [
        inspection_text(req, unconfirmed),
        "위 기록과 현장조사 결과만으로 조사대장 의견 초안을 작성하세요.",
    ]
    return await get_llm_client(settings).structured(
        agent="document",
        report_id=req.report.report_id,
        prompt_version=document_inspection.VERSION,
        instructions=document_inspection.INSTRUCTIONS,
        content=[{"type": "input_text", "text": t} for t in texts],
        output_model=InspectionDraft,
    )


def unconfirmed_items(req: InspectionDocumentRequest) -> list[UnconfirmedItem]:
    """미입력·확인 불가 항목을 코드로 정리한다. AI가 채우지 않는다."""
    ins = req.inspection
    items = [
        UnconfirmedItem(
            item_id=r.item_id,
            label=r.label,
            reason=r.memo or "현장에서 확인할 수 없음",
            damage_item_no=r.damage_item_no,
        )
        for r in ins.checklist_results
        if r.value == ChecklistValue.UNABLE_TO_CONFIRM
    ]
    items += [
        UnconfirmedItem(
            item_id=r.item_id, label=r.label, reason="미입력", damage_item_no=r.damage_item_no
        )
        for r in ins.checklist_results
        if r.value is None and r.measured_value is None
    ]
    measured = {
        r.damage_item_no
        for r in ins.item_results
        if r.inspected_quantity is not None and r.inspected_quantity.value is not None
    }
    items += [
        UnconfirmedItem(
            label=f"{item_label(d)} 실제 피해물량", reason="미측정", damage_item_no=d.item_no
        )
        for d in req.report.damage_items
        if d.item_no not in measured
    ]
    if not req.report.damage_items and not measured:
        items.append(UnconfirmedItem(label="실제 피해물량", reason="미측정"))
    return items


async def _inspection(
    req: InspectionDocumentRequest, settings: Settings
) -> InspectionDocumentResult:
    ins = req.inspection
    allowed = evidence_ids_of(req.observations) + ins.evidence_ids
    allowed += [i for r in ins.checklist_results for i in r.evidence_ids]
    allowed += [i for r in ins.item_results for i in r.evidence_ids]
    unconfirmed = unconfirmed_items(req)
    draft = await _inspection_live(req, settings, unconfirmed)
    draft = keep_known_refs(draft, allowed, [i.item_no for i in req.report.damage_items])
    return InspectionDocumentResult(
        **dict(draft),
        unconfirmed_items=unconfirmed,
        evidence_ids=ins.evidence_ids,
    )


async def run(
    req: InspectionDocumentRequest, settings: Settings
) -> tuple[InspectionDocumentResult, NextAction]:
    return await _inspection(req, settings), NextAction.AWAIT_OFFICER_REVIEW
