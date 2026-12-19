"""/ai/fruit-count 테스트용 고정 분석값.

시연 화면(Figma 08-2)과 같게 앞면 60, 뒷면 45, 바닥 45개 → 낙과 45, 착과 105, 낙과율 30.0%.
demo_data.FRUIT_COUNT_RETAKE_ID 사진은 흔들린 사진으로 본다.
"""

from app.demo_data import FRUIT_COUNT_RETAKE_ID
from app.schemas.common import Quality, SubjectMatch
from app.schemas.fruit_count import CountDraft, CountPhotoInput, CountTarget, Occlusion

COUNTS = {"FRONT": 60, "BACK": 45, "GROUND": 45}


def _cells(total: int) -> list[int]:
    base, rest = divmod(total, 9)
    return [base + (1 if i < rest else 0) for i in range(9)]


def mock_count(p: CountPhotoInput) -> CountDraft:
    key = p.side.value if p.target == CountTarget.TREE and p.side else "GROUND"
    if p.evidence_id == FRUIT_COUNT_RETAKE_ID:
        return CountDraft(
            subject_match=SubjectMatch.MATCH,
            focus=Quality.POOR,
            brightness=Quality.GOOD,
            coverage=Quality.GOOD,
            cell_counts=_cells(30),
            occlusion=Occlusion.UNKNOWN,
            message="흔들리지 않게 휴대폰을 두 손으로 잡고 다시 찍어 주세요.",
        )
    return CountDraft(
        subject_match=SubjectMatch.MATCH,
        focus=Quality.GOOD,
        brightness=Quality.GOOD,
        coverage=Quality.GOOD,
        cell_counts=_cells(COUNTS[key]),
        occlusion=Occlusion.HIGH if key == "FRONT" else Occlusion.LOW,
        message=None,
    )
