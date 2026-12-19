"""Inspection/Planning (POST /ai/plan) 요청·응답 모델. 계약: docs/api-contract.md

피해 규모와 조사 복잡도는 구분한다. 심각도 추정만으로 우선순위를 정하지 않는다.
"""

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.common import ObservationInput, ReportInput
from app.schemas.review import ReviewResult
from app.schemas.temporal import TemporalResult


class PlanRequest(BaseModel):
    report: ReportInput
    observations: list[ObservationInput] = Field(description="전체 타임라인 (최초 신고 포함)")
    review_result: ReviewResult | None = None
    temporal_results: list[TemporalResult] = Field(default_factory=list)
    waiting_days: int | None = Field(None, description="접수 후 대기일 (Backend 계산)")
    admin_urgent: bool = Field(False, description="관리자가 인정한 시급성")
    admin_urgency_note: str | None = None


class ChecklistCategory(StrEnum):
    COMMON = "COMMON"  # 공통 조사 항목
    CASE_SPECIFIC = "CASE_SPECIFIC"  # 사례별 추가 확인


class ChecklistInputType(StrEnum):
    MATCH = "MATCH"  # 일치 / 불일치 / 확인 불가
    PHENOMENON = "PHENOMENON"  # 확인 / 미확인 / 해당 없음
    MEASUREMENT = "MEASUREMENT"  # 피해물량 직접 측정 (값 + 단위)
    TEXT = "TEXT"  # 메모
    PHOTO = "PHOTO"  # 현장 사진


class ChecklistItem(BaseModel):
    item_id: str
    category: ChecklistCategory
    label: str
    input_type: ChecklistInputType
    reason: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class Complexity(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PriorityReasonType(StrEnum):
    WAITING_DAYS = "WAITING_DAYS"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    DAMAGE_EXPANSION = "DAMAGE_EXPANSION"
    ADMIN_URGENT = "ADMIN_URGENT"


class PriorityReason(BaseModel):
    type: PriorityReasonType
    description: str
    evidence_ids: list[str] = Field(default_factory=list)


class CaseChecklistItem(BaseModel):
    """LLM이 제안하는 사례별 항목. item_id 는 코드가 붙인다."""

    label: str
    input_type: ChecklistInputType
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class PlanAnalysis(BaseModel):
    """LLM(또는 Mock)이 채우는 부분."""

    history_summary: str
    case_checklist: list[CaseChecklistItem]
    complexity: Complexity
    complexity_reason: str
    priority_reasons: list[PriorityReason] = Field(
        description="확인 필요 사유·피해 확대 등 근거 기반 사유만"
    )


class PlanResult(BaseModel):
    """/ai/plan 의 result."""

    history_summary: str
    checklist: list[ChecklistItem]
    complexity: Complexity
    complexity_reason: str
    estimated_minutes: int = Field(
        description="복잡도별 가정값 (기본 LOW 30 / MEDIUM 60 / HIGH 90분). Backend에서 조정 가능"
    )
    priority_reasons: list[PriorityReason]
