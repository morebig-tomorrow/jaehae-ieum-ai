"""시연 사례(가상): 2026-12-06 서귀포시 남원읍 노지감귤 우박 피해, JEJU-2026-0001.

테스트, Swagger 예시, docs/examples JSON 생성에 같이 쓴다.
"""

from datetime import date, datetime, timedelta, timezone

from app.schemas.common import (
    DisasterType,
    EvidenceInput,
    EvidenceSource,
    ObservationInput,
    ObservationType,
    PhotoSubject,
    ReportInput,
)
from app.schemas.review import ReviewRequest

KST = timezone(timedelta(hours=9))
REPORT_ID = "JEJU-2026-0001"
_STORAGE = "https://storage.example.com/reports/JEJU-2026-0001"


def _at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=KST)


def _evidence(
    evidence_id: str,
    subject: PhotoSubject,
    captured: datetime,
    source: EvidenceSource = EvidenceSource.FARMER,
) -> EvidenceInput:
    return EvidenceInput(
        evidence_id=evidence_id,
        image_url=f"{_STORAGE}/{evidence_id.lower()}.jpg",
        captured_at=captured,
        subject=subject,
        source=source,
    )


def report() -> ReportInput:
    return ReportInput(
        report_id=REPORT_ID,
        disaster_event_id="EVT-2026-JEJU-HAIL-1206",
        disaster_type=DisasterType.HAIL,
        disaster_occurred_at=date(2026, 12, 6),
        reported_at=_at(7, 10, 30),
        region="남원읍",
        crop_type="노지감귤",
        cultivation_area_m2=3300,
        initial_damage_area_m2=1000,
    )


def initial_observation(reinforced: bool = False) -> ObservationInput:
    """최초 신고. reinforced=True 는 AI 안내에 따라 나무 전체·농지 전경을 보강한 상태."""
    evidences = [
        _evidence("EV-0001", PhotoSubject.CLOSE_UP, _at(7, 9, 40)),
        _evidence("EV-0002", PhotoSubject.CLOSE_UP, _at(7, 9, 42)),
    ]
    if reinforced:
        evidences += [
            _evidence("EV-0003", PhotoSubject.WHOLE_TREE, _at(7, 10, 5)),
            _evidence("EV-0004", PhotoSubject.FIELD_OVERVIEW, _at(7, 10, 8)),
        ]
    return ObservationInput(
        observation_id="OBS-0001",
        observation_type=ObservationType.INITIAL,
        observed_at=_at(7, 9, 30),
        submitted_at=_at(7, 10, 30),
        description="감귤 표면이 상하고 일부 과실이 파손됨",
        estimated_damage_area_m2=1000,
        evidences=evidences,
    )


# ---------------------------------------------------------------------------
# 엔드포인트별 요청 예시
# ---------------------------------------------------------------------------


def review_request(reinforced: bool = False) -> ReviewRequest:
    return ReviewRequest(report=report(), observation=initial_observation(reinforced))
