"""Temporal Evidence (POST /ai/temporal) 요청·응답 모델. 계약: docs/api-contract.md

같은 report_id 의 이전·현재 관찰을 비교한다.
서로 다른 과실이나 촬영 구역의 사진으로 피해 증가율·재해 원인을 확정하지 않는다.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import (
    DamageQuantity,
    Finding,
    ObservationInput,
    ReportInput,
    ReviewItem,
)


class TemporalRequest(BaseModel):
    report: ReportInput
    previous_observations: list[ObservationInput] = Field(
        description="최초 신고를 포함한 이전 관찰 (시간순)"
    )
    current_observation: ObservationInput


class Comparability(StrEnum):
    SAME = "SAME"  # 동일 대상·구역으로 비교 가능
    DIFFERENT = "DIFFERENT"  # 다른 대상·구역
    UNKNOWN = "UNKNOWN"


class ChangeType(StrEnum):
    NEW = "NEW"  # 새롭게 관찰됨
    PERSISTENT = "PERSISTENT"  # 계속 관찰됨
    FARMER_REPORTED = "FARMER_REPORTED"  # 신고인이 추가 신고 (사진 확인 안 됨)
    NOT_OBSERVED = "NOT_OBSERVED"
    NOT_COMPARABLE = "NOT_COMPARABLE"


class ComparisonRow(BaseModel):
    item: str = Field(description="비교 항목, 예: 부패 의심 증상")
    before: str
    after: str
    change: ChangeType
    evidence_ids: list[str] = Field(default_factory=list)


class TemporalAnalysis(BaseModel):
    """LLM(또는 Mock)이 채우는 부분."""

    new_observations: list[Finding]
    persistent_observations: list[Finding]
    comparison: list[ComparisonRow]
    comparability: Comparability
    comparability_reason: str
    uncertainty: list[str]
    review_items: list[ReviewItem]
    supplement_recommended: bool
    supplement_reason: str | None


class AreaChange(BaseModel):
    """피해 항목 하나의 신고인 추정 피해물량 변화. 공식 확인값이 아니다.

    단위가 서로 다르면 increased 는 null 이다. AI가 단위를 환산하지 않는다.
    """

    damage_item_no: int
    facility_name: str | None = None
    before: DamageQuantity | None = Field(
        description="이전 관찰의 가장 최근 값, 없으면 최초 신고값"
    )
    after: DamageQuantity | None = Field(description="이번 관찰 값. 이번에 적지 않았으면 null")
    increased: bool | None = Field(description="늘었는지. 비교할 수 없으면 null")
    source: Literal["FARMER_ESTIMATE"] = "FARMER_ESTIMATE"
    is_official: Literal[False] = False


class TemporalResult(TemporalAnalysis):
    """/ai/temporal 의 result."""

    current_observation_id: str = Field(description="이번에 분석한 관찰 ID")
    compared_observation_ids: list[str] = Field(description="비교에 쓴 이전 관찰 ID")
    area_changes: list[AreaChange] = Field(description="피해 항목별 신고인 추정 피해물량 변화")
    evidence_ids: list[str] = Field(description="비교에 쓴 모든 사진 ID")
