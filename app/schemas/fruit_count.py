"""/ai/fruit-count: 현장조사 표본 나무의 낙과·착과 사진 카운트 (계약 v0.10, P1).

결과는 조사자 확인 전 제안값이다. 조사자가 확인·수정한 값만 실측값이 되며 Backend가 따로 저장한다.
세는 엔진(MVP는 멀티모달 LLM, 이후 학습한 검출 모델)이 바뀌어도 요청·응답 형식은 그대로 둔다.
"""

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import DamageItemNo, PhotoIssue, PhotoStatus, Quality, SubjectMatch


class CountTarget(StrEnum):
    TREE = "TREE"  # 나무에 달린 과실(착과)
    GROUND = "GROUND"  # 나무 아래 떨어진 과실(낙과)


class TreeSide(StrEnum):
    FRONT = "FRONT"
    BACK = "BACK"


class Occlusion(StrEnum):
    LOW = "LOW"
    HIGH = "HIGH"  # 잎 가림·과실 겹침이 많아 실제보다 적게 셌을 수 있음
    UNKNOWN = "UNKNOWN"


class CounterEngine(StrEnum):
    LLM_VISION = "LLM_VISION"  # MVP
    DETECTION_MODEL = "DETECTION_MODEL"  # 실제 서비스(학습한 객체 검출 모델)


class DetectionLabel(StrEnum):
    FALLEN = "FALLEN"
    ATTACHED = "ATTACHED"


# 대표 나무 한 그루에 받는 사진 세 장: (target, side)
REQUIRED_SHOTS: tuple[tuple[CountTarget, TreeSide | None], ...] = (
    (CountTarget.TREE, TreeSide.FRONT),
    (CountTarget.TREE, TreeSide.BACK),
    (CountTarget.GROUND, None),
)


# ---------------------------------------------------------------------------
# 요청
# ---------------------------------------------------------------------------


class Sample(BaseModel):
    zone_no: int = Field(ge=1, description="표본 구역 번호")
    tree_no: int = Field(ge=1, description="대표 나무 번호")


class CountPhotoInput(BaseModel):
    evidence_id: str
    image_url: str = Field(description="JPEG/PNG data URL 또는 서명 URL(http(s))")
    target: CountTarget
    side: TreeSide | None = Field(None, description="TREE 사진의 방향. GROUND 는 null")


class FruitCountRequest(BaseModel):
    count_id: str | None = Field(None, description="Backend가 붙이는 요청 ID(로그 추적용)")
    report_id: str
    damage_item_no: DamageItemNo | None = None
    sample: Sample
    facility_name: str | None = Field(None, description="피해시설명, 예: 노지감귤")
    growth_stage: str | None = Field(None, description="생육단계, 예: 수확기")
    photos: list[CountPhotoInput] = Field(
        description="같은 나무의 사진 정확히 3장: TREE/FRONT, TREE/BACK, GROUND"
    )

    @model_validator(mode="after")
    def three_shots(self) -> "FruitCountRequest":
        shots = sorted((p.target, p.side or "") for p in self.photos)
        expected = sorted((t, s or "") for t, s in REQUIRED_SHOTS)
        if shots != expected:
            raise ValueError(
                "사진은 나무 앞면(TREE/FRONT), 뒷면(TREE/BACK), 바닥(GROUND) "
                "한 장씩 3장이어야 합니다."
            )
        ids = [p.evidence_id for p in self.photos]
        if len(set(ids)) != len(ids):
            raise ValueError("evidence_id 가 중복되었습니다.")
        return self


# ---------------------------------------------------------------------------
# LLM이 사진 한 장마다 채우는 부분 (MVP 엔진 내부)
# ---------------------------------------------------------------------------


class CountDraft(BaseModel):
    """사진 한 장의 촬영 상태와 칸별 개수. 합산·status·issues 는 코드가 정한다."""

    subject_match: SubjectMatch = Field(description="사진이 요청한 장면(나무 또는 바닥)을 담았는지")
    focus: Quality
    brightness: Quality
    coverage: Quality = Field(description="나무 전체 또는 수관 아래 바닥이 화면에 담겼는지")
    cell_counts: list[int] = Field(
        description="화면을 가로·세로 3등분한 9칸의 개수. 왼쪽 위부터 오른쪽으로, 위에서 아래로"
    )
    occlusion: Occlusion = Field(description="잎 가림·과실 겹침 정도")
    message: str | None = Field(
        description="다시 찍어야 할 때만 어떻게 찍을지 한 문장('~요'체). 괜찮으면 null"
    )


# ---------------------------------------------------------------------------
# 결과
# ---------------------------------------------------------------------------


class Detection(BaseModel):
    label: DetectionLabel
    box: list[float] = Field(description="[x, y, w, h], 사진 크기 대비 0~1")


class CountPhotoResult(BaseModel):
    evidence_id: str
    target: CountTarget
    side: TreeSide | None
    status: PhotoStatus
    issues: list[PhotoIssue]
    message: str | None = Field(description="RETAKE 일 때만 다시 찍는 방법 한 문장")
    fallen_count: int | None = Field(description="GROUND 사진에서 센 낙과 수")
    attached_count: int | None = Field(description="TREE 사진에서 센 착과 수")
    occlusion: Occlusion
    detections: list[Detection] = Field(
        default_factory=list, description="검출 모델 엔진에서만 채운다. MVP(LLM)는 빈 목록"
    )


class Counter(BaseModel):
    engine: CounterEngine
    version: str = Field(description="프롬프트 또는 모델 버전")


class FruitCountResult(BaseModel):
    sample: Sample
    photos: list[CountPhotoResult]
    fallen_count: int | None = Field(description="낙과 제안값. 다시 찍을 사진이 있으면 null")
    attached_count: int | None = Field(description="착과 제안값. 다시 찍을 사진이 있으면 null")
    fallen_rate: float | None = Field(description="낙과율 제안값(%), 소수 첫째 자리")
    counter: Counter
    notes: list[str] = Field(description="화면에 보여줄 고정 안내 문구")
