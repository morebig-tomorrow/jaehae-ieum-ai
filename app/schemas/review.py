"""Report Review (POST /ai/review) 요청·응답 모델. 계약: docs/api-contract.md"""

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.common import (
    Finding,
    ObservationInput,
    Quality,
    ReportInput,
    ReviewItem,
)


class ReviewRequest(BaseModel):
    report: ReportInput
    observation: ObservationInput = Field(description="최초 신고 관찰 (첨부 사진 포함)")


class EvidenceQualityAnalysis(BaseModel):
    """LLM이 사진마다 채우는 품질 값. overall 은 코드가 계산한다."""

    evidence_id: str
    crop_identifiable: Quality = Field(description="작물 식별 가능 여부")
    focus: Quality
    brightness: Quality
    coverage: Quality = Field(description="피해 범위가 담겼는지")
    note: str | None = Field(None, description="문제가 있을 때만 한 문장. 없으면 null")


class EvidenceQualityItem(EvidenceQualityAnalysis):
    overall: Quality = Field(
        description="작물 식별·초점·밝기 중 POOR 가 있으면 POOR, 모두 GOOD 이면 GOOD, 그 밖은 "
        "UNKNOWN. 범위(coverage)는 촬영 대상에 따라 달라 넣지 않는다"
    )


class ConsistencyStatus(StrEnum):
    CONSISTENT = "CONSISTENT"
    PARTIAL = "PARTIAL"
    INCONSISTENT = "INCONSISTENT"
    UNCLEAR = "UNCLEAR"  # 판단 불가, 추가 확인 필요


class Consistency(BaseModel):
    status: ConsistencyStatus
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)


class EvidenceType(StrEnum):
    CLOSE_UP = "CLOSE_UP"  # 피해 부위 근접
    WHOLE_TREE = "WHOLE_TREE"  # 나무 전체
    FIELD_OVERVIEW = "FIELD_OVERVIEW"  # 농지 전경
    MULTIPLE_ZONES = "MULTIPLE_ZONES"  # 여러 구역
    OTHER = "OTHER"


class SatisfiedEvidence(BaseModel):
    type: EvidenceType
    label: str
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class MissingEvidence(BaseModel):
    type: EvidenceType
    label: str
    reason: str
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class Guidance(BaseModel):
    target: EvidenceType = Field(description="찍을 사진 종류. missing_evidence.type 과 같은 값")
    instruction: str = Field(description="촬영 방법")
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class ReviewAnalysis(BaseModel):
    """LLM(또는 Mock)이 채우는 부분."""

    observed_damage: list[Finding]
    evidence_quality: list[EvidenceQualityAnalysis]
    consistency: Consistency
    satisfied_evidence: list[SatisfiedEvidence]
    missing_evidence: list[MissingEvidence]
    guidance: list[Guidance]
    farmer_message: str = Field(description="신고인 화면에 보여줄 안내 문장")
    review_items: list[ReviewItem]


class ReviewResult(ReviewAnalysis):
    """/ai/review 의 result. 필수 입력 누락은 Backend가 검증하므로 담지 않는다."""

    evidence_quality: list[EvidenceQualityItem]
