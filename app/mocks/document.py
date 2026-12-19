"""Document Mock. 요청에 있는 사실만으로 의견 문장을 조립한다."""

from app.agents.formatting import area, josa, sort_observations
from app.schemas.common import FindingSource, Opinion, OpinionBasis
from app.schemas.document import (
    ChecklistValue,
    InspectionDocumentRequest,
    InspectionDraft,
    SupplementDocumentRequest,
    SupplementDraft,
)
from app.schemas.temporal import Comparability


def mock_supplement(req: SupplementDocumentRequest) -> SupplementDraft:
    t = req.temporal_result
    opinion: list[Opinion] = []
    for f in t.new_observations:
        if f.source == FindingSource.AI_PHOTO:
            opinion.append(
                Opinion(
                    text=(
                        f"추가 사진에서 '{f.phenomenon}' 현상이 새롭게 관찰되어 "
                        "피해 확대 가능성이 있습니다."
                    ),
                    basis=OpinionBasis.PHOTO_OBSERVED,
                    evidence_ids=f.evidence_ids,
                )
            )
        else:
            opinion.append(
                Opinion(
                    text=(
                        f"{josa(f.phenomenon, '은/는')} 신고인이 추가로 신고한 내용으로 "
                        "사진만으로는 범위를 확인할 수 없습니다."
                    ),
                    basis=OpinionBasis.FARMER_REPORTED,
                    evidence_ids=f.evidence_ids,
                )
            )
    before, after = t.area_change.before_m2, t.area_change.after_m2
    if before is not None and after is not None and after != before:
        opinion.append(
            Opinion(
                text=(
                    f"신고인 추정 피해 면적이 {area(before)}에서 {area(after)}로 바뀌었으나 "
                    "공식 확인값이 아니므로 현장 확인이 필요합니다."
                ),
                basis=OpinionBasis.FARMER_REPORTED,
            )
        )
    if t.comparability != Comparability.SAME:
        opinion.append(
            Opinion(
                text="이전 사진과 같은 대상인지 확인되지 않아 변화 정도를 확정할 수 없습니다.",
                basis=OpinionBasis.PHOTO_OBSERVED,
            )
        )

    phenomena = [f.phenomenon for f in t.new_observations]
    summary = (
        f"최초 신고 이후 {', '.join(phenomena)} 현상이 추가로 기록되었습니다."
        if phenomena
        else "최초 신고 이후 새로운 피해 현상은 기록되지 않았습니다."
    )
    return SupplementDraft(
        change_summary=summary,
        opinion=opinion,
        recommendation=(
            "추가 피해 현상과 피해 범위를 현장에서 확인할 것을 권장합니다."
            if t.supplement_recommended
            else "기록을 유지하고 다음 관찰 결과를 확인합니다."
        ),
    )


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

    if ins.inspected_damage_area_m2 is not None:
        latest = next(
            (
                o.estimated_damage_area_m2
                for o in reversed(sort_observations(req.observations))
                if o.estimated_damage_area_m2 is not None
            ),
            req.report.initial_damage_area_m2,
        )
        opinion.append(
            Opinion(
                text=(
                    f"현장 실측 피해 면적은 {area(ins.inspected_damage_area_m2)}이며, "
                    f"신고인 추정 면적({area(latest)})과 구분하여 기재합니다."
                ),
                basis=OpinionBasis.FIELD_CONFIRMED,
                evidence_ids=ins.evidence_ids,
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
