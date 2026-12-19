"""Inspection/Planning: 공통 체크리스트(코드) + 사례별 항목·복잡도(LLM/Mock)."""

from app.agents.base import evidence_ids_of, keep_known_refs
from app.agents.formatting import item_label, sort_observations
from app.agents.prompt_text import (
    finding_line,
    ids_text,
    observation_text,
    report_lines,
    temporal_result_text,
)
from app.config import Settings
from app.llm.client import get_llm_client
from app.mocks.plan import mock_plan
from app.prompts.plan import INSTRUCTIONS, VERSION
from app.schemas.common import AIMode, NextAction, ReportInput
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
from app.schemas.review import ReviewResult

MEASURE_ITEM_ID = "C-03"
MEASURE_LABEL = "실제 피해물량 측정"
COMMON_CHECKLIST: list[tuple[str, str, ChecklistInputType]] = [
    ("C-01", "농지 위치 및 작물 일치", ChecklistInputType.MATCH),
    ("C-02", "최초 재해와의 관련성 검토", ChecklistInputType.TEXT),
    (MEASURE_ITEM_ID, MEASURE_LABEL, ChecklistInputType.MEASUREMENT),
    ("C-04", "현장 사진 촬영", ChecklistInputType.PHOTO),
]


def common_checklist(report: ReportInput) -> list[ChecklistItem]:
    """공통 항목. 피해물량 측정(C-03)은 피해 항목마다 C-03-01, C-03-02 … 로 만든다."""
    items: list[ChecklistItem] = []
    for item_id, label, input_type in COMMON_CHECKLIST:
        if item_id == MEASURE_ITEM_ID and report.damage_items:
            items += [
                ChecklistItem(
                    item_id=f"{MEASURE_ITEM_ID}-{d.item_no:02d}",
                    category=ChecklistCategory.COMMON,
                    label=f"{item_label(d)} {MEASURE_LABEL}",
                    input_type=input_type,
                    damage_item_no=d.item_no,
                )
                for d in report.damage_items
            ]
            continue
        items.append(
            ChecklistItem(
                item_id=item_id,
                category=ChecklistCategory.COMMON,
                label=label,
                input_type=input_type,
            )
        )
    return items


# 코드가 직접 정하는 사유. LLM이 같은 유형을 만들면 버린다.
CODE_OWNED_REASONS = {PriorityReasonType.WAITING_DAYS, PriorityReasonType.ADMIN_URGENT}


def _estimated_minutes(complexity: Complexity, settings: Settings) -> int:
    return {
        Complexity.LOW: settings.complexity_minutes_low,
        Complexity.MEDIUM: settings.complexity_minutes_medium,
        Complexity.HIGH: settings.complexity_minutes_high,
    }[complexity]


def review_result_text(r: ReviewResult) -> str:
    """/ai/review 결과 중 조사 계획에 필요한 부분."""
    lines = [
        "## 신고 검토 결과",
        "- 사진에서 찾은 피해 현상:",
        *(f"  {finding_line(f)}" for f in r.observed_damage),
        f"- 신고 내용과 사진의 일치: {r.consistency.status} ({r.consistency.explanation})",
        "- 부족한 증거:",
        *(f"  - {m.label}: {m.reason}" for m in r.missing_evidence),
        "- 확인할 사항:",
        *(f"  - {i.item}: {i.reason} (근거: {ids_text(i.evidence_ids)})" for i in r.review_items),
    ]
    return "\n".join(lines)


async def _analyze_live(req: PlanRequest, settings: Settings) -> PlanAnalysis:
    texts = ["\n".join(report_lines(req.report))]
    texts += [observation_text(o, "관찰") for o in sort_observations(req.observations)]
    if req.review_result:
        texts.append(review_result_text(req.review_result))
    texts += [temporal_result_text(t) for t in req.temporal_results]
    texts.append("위 피해 이력과 분석 결과만으로 현장조사 계획을 제안하세요.")
    return await get_llm_client(settings).structured(
        agent="plan",
        report_id=req.report.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=[{"type": "input_text", "text": t} for t in texts],
        output_model=PlanAnalysis,
    )


async def run(req: PlanRequest, settings: Settings) -> tuple[PlanResult, NextAction]:
    if settings.ai_mode == AIMode.MOCK:
        analysis = mock_plan(req)
    else:
        analysis = await _analyze_live(req, settings)
    item_nos = [i.item_no for i in req.report.damage_items]
    analysis = keep_known_refs(analysis, evidence_ids_of(req.observations), item_nos)

    checklist = common_checklist(req.report)
    checklist += [
        ChecklistItem(
            item_id=f"S-{i:02d}",
            category=ChecklistCategory.CASE_SPECIFIC,
            label=item.label,
            input_type=item.input_type,
            reason=item.reason,
            evidence_ids=item.evidence_ids,
            damage_item_no=item.damage_item_no,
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
