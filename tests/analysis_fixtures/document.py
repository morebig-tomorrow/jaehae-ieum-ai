"""Document Mock. 요청에 있는 사실만으로 의견 문장을 조립한다."""

from app.agents.formatting import item_label, item_no_text, quantity
from app.schemas.common import Opinion, OpinionBasis
from app.schemas.document import ChecklistValue, InspectionDocumentRequest, InspectionDraft


def mock_inspection(req: InspectionDocumentRequest) -> InspectionDraft:
    ins = req.inspection
    opinion: list[Opinion] = []

    confirmed = [r for r in ins.checklist_results if r.value == ChecklistValue.CONFIRMED]
    if confirmed:
        labels = ", ".join(r.label.removesuffix(" 확인") for r in confirmed)
        opinion.append(
            Opinion(
                text=f"현장 확인 결과 다음 현상이 확인되었습니다: {labels}.",
                basis=OpinionBasis.FIELD_CONFIRMED,
                evidence_ids=[i for r in confirmed for i in r.evidence_ids],
            )
        )

    for r in ins.item_results:
        if r.inspected_quantity is None or r.inspected_quantity.value is None:
            continue
        item = next((d for d in req.report.damage_items if d.item_no == r.damage_item_no), None)
        reported = item.reported_quantity if item else None
        name = item_label(item) if item else item_no_text(r.damage_item_no)
        opinion.append(
            Opinion(
                text=(
                    f"{name}의 현장 실측 피해물량은 {quantity(r.inspected_quantity)}이며, "
                    f"신고인 추정 피해물량({quantity(reported)})과 구분하여 기재합니다."
                ),
                basis=OpinionBasis.FIELD_CONFIRMED,
                evidence_ids=r.evidence_ids or ins.evidence_ids,
                damage_item_no=r.damage_item_no,
            )
        )

    if ins.relevance_note:
        opinion.append(
            Opinion(
                text=f"재해 관련성 검토: {ins.relevance_note}.",
                basis=OpinionBasis.FIELD_CONFIRMED,
            )
        )
    return InspectionDraft(opinion=opinion)
