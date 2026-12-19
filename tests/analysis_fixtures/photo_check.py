"""Photo Check 고정 분석값. 모든 항목이 좋은 사진으로 본다."""

from app.schemas.common import PHOTO_SUBJECT_LABELS, Quality
from app.schemas.photo_check import PhotoCheckAnalysis, PhotoCheckRequest, SubjectMatch


def mock_photo_check(req: PhotoCheckRequest) -> PhotoCheckAnalysis:
    return PhotoCheckAnalysis(
        subject_match=SubjectMatch.MATCH,
        crop_identifiable=Quality.GOOD,
        focus=Quality.GOOD,
        brightness=Quality.GOOD,
        coverage=Quality.GOOD,
        message=f"{PHOTO_SUBJECT_LABELS[req.subject]} 모습이 또렷하게 잘 보여요.",
    )
