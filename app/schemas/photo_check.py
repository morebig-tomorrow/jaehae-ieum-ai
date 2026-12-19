"""Photo Check (POST /ai/photo-check) 요청·응답 모델. 계약: docs/api-contract.md

신고서를 만들기 전, 촬영 가이드 화면에서 사진 한 장이 고른 촬영 대상을 또렷하게 담았는지만 본다.
피해 현상 분석, 신고와의 일치, 부족한 증거는 /ai/review 몫이다.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import PhotoSubject, Quality

CheckableSubject = Literal[
    PhotoSubject.CLOSE_UP,
    PhotoSubject.WHOLE_TREE,
    PhotoSubject.FIELD_OVERVIEW,
    PhotoSubject.DAMAGE_ZONE,
]


class PhotoCheckRequest(BaseModel):
    check_id: str | None = Field(
        None, description="Backend가 붙이는 확인 ID (로그 추적용). 응답의 report_id 로 돌려준다"
    )
    disaster_type: str | None = Field(None, description="재해 사건의 유형 코드, 예: HAIL")
    disaster_name: str | None = Field(None, description="재해 사건 이름")
    facility_name: str | None = Field(None, description="피해시설명, 예: 노지감귤")
    subject: CheckableSubject = Field(description="신고인이 고른 촬영 대상")
    image_url: str = Field(description="JPEG/PNG data URL. 서명 URL(http(s))도 허용")


class SubjectMatch(StrEnum):
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    UNKNOWN = "UNKNOWN"


class PhotoCheckStatus(StrEnum):
    SUITABLE = "SUITABLE"  # 이 사진을 써도 됨
    RETAKE = "RETAKE"  # 다시 찍기 권장


class PhotoIssue(StrEnum):
    FOCUS = "FOCUS"
    BRIGHTNESS = "BRIGHTNESS"
    SUBJECT_MISMATCH = "SUBJECT_MISMATCH"
    COVERAGE = "COVERAGE"


class PhotoCheckAnalysis(BaseModel):
    """LLM이 채우는 부분. 판단 항목을 먼저, 안내 문장을 마지막에 둔다."""

    subject_match: SubjectMatch = Field(description="사진이 고른 촬영 대상을 담았는지")
    crop_identifiable: Quality = Field(description="작물·시설을 알아볼 수 있는지")
    focus: Quality
    brightness: Quality
    coverage: Quality = Field(description="촬영 대상의 범위가 화면에 담겼는지")
    message: str = Field(description="신고인 화면에 보여줄 한 문장")


class PhotoCheckResult(PhotoCheckAnalysis):
    """/ai/photo-check 의 result. status 와 issues 는 코드가 정한다."""

    status: PhotoCheckStatus
    issues: list[PhotoIssue] = Field(description="다시 찍어야 하는 이유. SUITABLE 이면 빈 목록")
