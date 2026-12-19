"""Inspection/Planning Mock. 앞선 분석 결과의 현상을 사례별 체크리스트로 옮긴다."""

from app.agents.formatting import (
    item_label,
    quantity,
    same_unit,
    sort_observations,
    timeline_summary,
)
from app.schemas.common import Finding, FindingSource
from app.schemas.plan import (
    CaseChecklistItem,
    ChecklistInputType,
    Complexity,
    PlanAnalysis,
    PlanRequest,
    PriorityReason,
    PriorityReasonType,
)


def _collect_findings(req: PlanRequest) -> list[Finding]:
    findings: list[Finding] = []
    if req.review_result:
        findings += req.review_result.observed_damage
    for t in req.temporal_results:
        findings += t.persistent_observations + t.new_observations
    return findings


def mock_plan(req: PlanRequest) -> PlanAnalysis:
    case_items: dict[str, CaseChecklistItem] = {}
    for f in _collect_findings(req):
        label = f"{f.phenomenon} 확인"
        if label in case_items:
            merged = case_items[label].evidence_ids + f.evidence_ids
            case_items[label].evidence_ids = list(dict.fromkeys(merged))
            continue
        case_items[label] = CaseChecklistItem(
            label=label,
            input_type=ChecklistInputType.PHENOMENON,
            reason="신고인 신고 내용"
            if f.source == FindingSource.FARMER_REPORT
            else "사진 관찰 결과",
            evidence_ids=list(f.evidence_ids),
            damage_item_no=f.damage_item_no,
        )
    for obs in req.observations:
        for symptom in obs.symptoms:
            case_items.setdefault(
                f"{symptom} 확인",
                CaseChecklistItem(
                    label=f"{symptom} 확인",
                    input_type=ChecklistInputType.PHENOMENON,
                    reason="신고인 신고 내용",
                ),
            )

    observations = sort_observations(req.observations)
    for item in req.report.damage_items:
        estimates = [
            e.reported_quantity
            for o in observations
            for e in o.item_estimates
            if e.item_no == item.item_no
        ]
        if len(estimates) < 2:
            continue
        first, last = estimates[0], estimates[-1]
        if same_unit(first, last) and first.value == last.value:
            continue
        label = f"{item_label(item)} 피해 확대 범위 확인"
        case_items[label] = CaseChecklistItem(
            label=label,
            input_type=ChecklistInputType.TEXT,
            reason=f"신고인 추정 피해물량 변화 {quantity(first)} → {quantity(last)}",
            damage_item_no=item.item_no,
        )

    n = len(case_items)
    complexity = Complexity.LOW if n <= 3 else Complexity.MEDIUM if n <= 6 else Complexity.HIGH

    reasons: list[PriorityReason] = []
    for t in req.temporal_results:
        if t.supplement_recommended:
            reasons.append(
                PriorityReason(
                    type=PriorityReasonType.DAMAGE_EXPANSION,
                    description="최초 신고 이후 새로운 피해 현상이 기록되었습니다.",
                    evidence_ids=[i for f in t.new_observations for i in f.evidence_ids],
                )
            )
        if t.uncertainty:
            reasons.append(
                PriorityReason(
                    type=PriorityReasonType.NEEDS_CONFIRMATION,
                    description="사진만으로 확정할 수 없는 현상이 있어 현장 확인이 필요합니다.",
                )
            )

    return PlanAnalysis(
        history_summary=timeline_summary(req.observations),
        case_checklist=list(case_items.values()),
        complexity=complexity,
        complexity_reason=f"사례별 확인 항목 {n}개 기준",
        priority_reasons=reasons,
    )
