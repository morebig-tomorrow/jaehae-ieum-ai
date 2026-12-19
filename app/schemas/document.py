"""Document (POST /ai/document) 요청·응답 모델. 계약: docs/api-contract.md

- SUPPLEMENT_REQUEST: 보완 요청서의 의견 초안
- INSPECTION_REGISTER: 조사대장(별지 제4호 참고 축약형)의 의견 초안

AI Service는 의견 문장, 미확인 항목, 근거 ID만 돌려준다.
신고 정보, 면적, 체크리스트 결과 같은 고정 필드는 Backend가 템플릿에 직접 매핑한다.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import (
    DamageItemNo,
    DamageQuantity,
    ObservationInput,
    Opinion,
    ReportInput,
)
from app.schemas.temporal import TemporalResult

SUPPLEMENT_DISCLAIMER = (
    "AI가 작성한 초안입니다. 공식 보완 접수 여부는 담당자가 검토하여 결정합니다."
)
INSPECTION_DISCLAIMER = (
    "AI가 작성한 초안입니다. 법적 절차에 따른 확인·날인과 최종 피해 판정은 별도로 진행합니다."
)

# ---------------------------------------------------------------------------
# 요청
# ---------------------------------------------------------------------------


class SupplementDocumentRequest(BaseModel):
    document_type: Literal["SUPPLEMENT_REQUEST"] = "SUPPLEMENT_REQUEST"
    report: ReportInput
    initial_observation: ObservationInput
    current_observation: ObservationInput
    temporal_result: TemporalResult = Field(description="/ai/temporal 의 result")


class ChecklistValue(StrEnum):
    MATCH = "MATCH"  # 일치
    MISMATCH = "MISMATCH"  # 불일치
    CONFIRMED = "CONFIRMED"  # 확인
    NOT_CONFIRMED = "NOT_CONFIRMED"  # 미확인
    NOT_APPLICABLE = "NOT_APPLICABLE"  # 해당 없음
    UNABLE_TO_CONFIRM = "UNABLE_TO_CONFIRM"  # 확인 불가


class ChecklistResult(BaseModel):
    item_id: str
    label: str
    value: ChecklistValue | None = Field(None, description="null 은 미입력")
    measured_value: float | None = Field(None, description="측정 항목의 값")
    measured_unit: str | None = Field(None, description="측정값 단위, 예: ㎡, 주, 동")
    memo: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: DamageItemNo | None = Field(None, description="해당 피해 항목 번호")


class InspectedItem(BaseModel):
    """피해 항목별 현장 실측 결과. 확정 피해물량(공무원 기재)과는 다른 값이다."""

    damage_item_no: DamageItemNo
    inspected_quantity: DamageQuantity | None = Field(None, description="현장 실측 피해물량")
    evidence_ids: list[str] = Field(default_factory=list)


class InspectionInput(BaseModel):
    inspection_id: str
    inspected_at: datetime | None = None
    checklist_results: list[ChecklistResult]
    item_results: list[InspectedItem] = Field(
        default_factory=list, description="피해 항목별 현장 실측 결과"
    )
    damage_scope_note: str | None = None
    relevance_note: str | None = Field(None, description="재해 관련성 검토 메모")
    notes: str | None = None
    needs_revision_of_previous: bool | None = Field(None, description="기존 조사 수정 필요 여부")
    evidence_ids: list[str] = Field(default_factory=list, description="현장 사진 ID")


class InspectionDocumentRequest(BaseModel):
    document_type: Literal["INSPECTION_REGISTER"] = "INSPECTION_REGISTER"
    report: ReportInput
    observations: list[ObservationInput]
    inspection: InspectionInput


DocumentRequest = Annotated[
    SupplementDocumentRequest | InspectionDocumentRequest,
    Field(discriminator="document_type"),
]


# ---------------------------------------------------------------------------
# LLM(또는 Mock)이 채우는 부분
# ---------------------------------------------------------------------------


class SupplementDraft(BaseModel):
    change_summary: str = Field(description="추가로 확인된 변화 요약")
    opinion: list[Opinion]
    recommendation: str = Field(description="담당자에게 권하는 다음 확인")


class InspectionDraft(BaseModel):
    opinion: list[Opinion]


# ---------------------------------------------------------------------------
# 응답
# ---------------------------------------------------------------------------


class UnconfirmedItem(BaseModel):
    item_id: str | None = Field(None, description="체크리스트 밖 항목이면 null")
    label: str
    reason: str
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class SupplementDocumentResult(SupplementDraft):
    document_type: Literal["SUPPLEMENT_REQUEST"] = "SUPPLEMENT_REQUEST"
    evidence_ids: list[str] = Field(description="근거 사진 ID")
    disclaimer: str = SUPPLEMENT_DISCLAIMER


class InspectionDocumentResult(InspectionDraft):
    document_type: Literal["INSPECTION_REGISTER"] = "INSPECTION_REGISTER"
    unconfirmed_items: list[UnconfirmedItem]
    evidence_ids: list[str] = Field(description="근거 사진 ID")
    disclaimer: str = INSPECTION_DISCLAIMER


DocumentResult = Annotated[
    SupplementDocumentResult | InspectionDocumentResult,
    Field(discriminator="document_type"),
]
