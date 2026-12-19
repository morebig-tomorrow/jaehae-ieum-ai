"""Inspection/Planning Mock. 앞선 분석 결과의 현상을 사례별 체크리스트로 옮긴다."""

from app.agents.formatting import timeline_summary
from app.schemas.common import Certainty, Finding, FindingSource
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

    n = len(case_items)
    complexity = Complexity.LOW if n <= 3 else Complexity.MEDIUM if n <= 6 else Complexity.HIGH

    reasons: list[PriorityReason] = []
    suspected = [f for f in _collect_findings(req) if f.certainty == Certainty.SUSPECTED]
    if suspected:
        reasons.append(
            PriorityReason(
                type=PriorityReasonType.NEEDS_CONFIRMATION,
                description="사진만으로 확정할 수 없는 현상이 있어 현장 확인이 필요합니다.",
                evidence_ids=[i for f in suspected for i in f.evidence_ids],
            )
        )

    return PlanAnalysis(
        history_summary=timeline_summary(req.observations),
        case_checklist=list(case_items.values()),
        complexity=complexity,
        complexity_reason=f"사례별 확인 항목 {n}개 기준",
        priority_reasons=reasons,
    )
