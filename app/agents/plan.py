"""Inspection/Planning: 공통 체크리스트(코드) + 사례별 항목·복잡도(LLM/Mock)."""

from app.agents.base import AgentError, evidence_ids_of, keep_known_evidence_ids
from app.config import Settings
from app.mocks.plan import mock_plan
from app.schemas.common import AIMode, ErrorCode, NextAction
from app.schemas.plan import (
    ChecklistCategory,
    ChecklistInputType,
    ChecklistItem,
    Complexity,
    PlanAnalysis,
    PlanRequest,
    PlanResult,
    PriorityReason,
    PriorityReasonType,
)

COMMON_CHECKLIST: list[tuple[str, str, ChecklistInputType]] = [
    ("C-01", "농지 위치 및 작물 일치", ChecklistInputType.MATCH),
    ("C-02", "최초 재해와의 관련성 검토", ChecklistInputType.TEXT),
    ("C-03", "실제 피해 면적 측정", ChecklistInputType.MEASUREMENT_M2),
    ("C-04", "현장 사진 촬영", ChecklistInputType.PHOTO),
]

# 코드가 직접 정하는 사유. LLM이 같은 유형을 만들면 버린다.
CODE_OWNED_REASONS = {PriorityReasonType.WAITING_DAYS, PriorityReasonType.ADMIN_URGENT}


def _estimated_minutes(complexity: Complexity, settings: Settings) -> int:
    return {
        Complexity.LOW: settings.complexity_minutes_low,
        Complexity.MEDIUM: settings.complexity_minutes_medium,
        Complexity.HIGH: settings.complexity_minutes_high,
    }[complexity]


async def _analyze_live(req: PlanRequest, settings: Settings) -> PlanAnalysis:
    raise AgentError(ErrorCode.NOT_IMPLEMENTED, "실제 AI 분석은 아직 준비 중입니다.")


async def run(req: PlanRequest, settings: Settings) -> tuple[PlanResult, NextAction]:
    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_plan(req)
    else:
        analysis = await _analyze_live(req, settings)
    analysis = keep_known_evidence_ids(analysis, evidence_ids_of(req.observations))

    checklist = [
        ChecklistItem(item_id=item_id, category=ChecklistCategory.COMMON, label=label, input_type=t)
        for item_id, label, t in COMMON_CHECKLIST
    ]
    checklist += [
        ChecklistItem(
            item_id=f"S-{i:02d}",
            category=ChecklistCategory.CASE_SPECIFIC,
            label=item.label,
            input_type=item.input_type,
            reason=item.reason,
            evidence_ids=item.evidence_ids,
        )
        for i, item in enumerate(analysis.case_checklist, start=1)
    ]

    reasons: list[PriorityReason] = []
    if req.admin_urgent:
        reasons.append(
            PriorityReason(
                type=PriorityReasonType.ADMIN_URGENT,
                description=req.admin_urgency_note or "관리자가 시급성을 인정했습니다.",
            )
        )
    if req.waiting_days:
        reasons.append(
            PriorityReason(
                type=PriorityReasonType.WAITING_DAYS,
                description=f"접수 후 {req.waiting_days}일째 대기 중입니다.",
            )
        )
    reasons += [r for r in analysis.priority_reasons if r.type not in CODE_OWNED_REASONS]

    result = PlanResult(
        history_summary=analysis.history_summary,
        checklist=checklist,
        complexity=analysis.complexity,
        complexity_reason=analysis.complexity_reason,
        estimated_minutes=_estimated_minutes(analysis.complexity, settings),
        priority_reasons=reasons,
    )
    return result, NextAction.READY_FOR_ALLOCATION
