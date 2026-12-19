"""시연 사례(가상): 2026-12-06 서귀포시 남원읍 노지감귤 우박 피해, JEJU-2026-0001.

테스트, Swagger 예시, docs/examples JSON 생성에 같이 쓴다.
"""

from datetime import date, datetime, timedelta, timezone

from app.schemas.common import (
    Certainty,
    DamageItemInput,
    DamageQuantity,
    DisasterType,
    EvidenceInput,
    EvidenceSource,
    ObservationInput,
    ObservationType,
    PhotoAnalysis,
    PhotoFinding,
    PhotoStatus,
    PhotoSubject,
    Quality,
    ReportInput,
    SubjectMatch,
)
from app.schemas.document import (
    ChecklistResult,
    ChecklistValue,
    InspectedItem,
    InspectionDocumentRequest,
    InspectionInput,
)
from app.schemas.fruit_count import (
    CountPhotoInput,
    CountTarget,
    FruitCountRequest,
    Sample,
    TreeSide,
)
from app.schemas.plan import PlanRequest
from app.schemas.review import ReviewRequest, ReviewResult

KST = timezone(timedelta(hours=9))
REPORT_ID = "JEJU-2026-0001"
# 시연용 8x8 JPEG 자리 표시 사진. 계약대로 data URL로 보낸다. 실제 사진은 Backend가 담는다.
_PLACEHOLDER_JPEG = (
    "data:image/jpeg;base64,"
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABALDA4MChAODQ4SERATGCgaGBYWGDEjJR0oOjM9PDkzODdASFxOQERXRTc4UG1RV19iZ2hnPk1xeXBkeFxlZ2P/2wBDARESEhgVGC8aGi9jQjhCY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2P/wAARCAAIAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwC1RRRXhnpH/9k="
)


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
        image_url=_PLACEHOLDER_JPEG,
        captured_at=captured,
        subject=subject,
        source=source,
        damage_item_no=1,
    )


def _m2(value: float) -> DamageQuantity:
    return DamageQuantity(value=value, unit="㎡")


def report() -> ReportInput:
    return ReportInput(
        report_id=REPORT_ID,
        disaster_event_id="EVT-2026-JEJU-HAIL-1206",
        disaster_type=DisasterType.HAIL,
        disaster_name="2026-12-06 제주 우박 (가상 시연 사례)",
        disaster_occurred_at=date(2026, 12, 6),
        reported_at=_at(7, 10, 30),
        region="남원읍",
        damage_items=[
            DamageItemInput(
                item_no=1,
                facility_name="노지감귤",
                total_area_m2=3300,
                reported_quantity=_m2(1000),
            )
        ],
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
        evidences=evidences,
    )


def all_observations() -> list[ObservationInput]:
    """최초 신고 관찰. 추가 관찰은 받지 않는다."""
    return [initial_observation(reinforced=True)]


# ---------------------------------------------------------------------------
# 엔드포인트별 요청 예시
# ---------------------------------------------------------------------------


def review_request(reinforced: bool = False) -> ReviewRequest:
    return ReviewRequest(report=report(), observation=initial_observation(reinforced))


def _stored_close_up(evidence_id: str) -> PhotoAnalysis:
    """이전 review에서 받아 Backend가 저장해 둔 근접 사진 분석 결과."""
    return PhotoAnalysis(
        evidence_id=evidence_id,
        subject=PhotoSubject.CLOSE_UP,
        subject_match=SubjectMatch.MATCH,
        crop_identifiable=Quality.GOOD,
        focus=Quality.GOOD,
        brightness=Quality.GOOD,
        coverage=Quality.GOOD,
        findings=[
            PhotoFinding(
                phenomenon="과피 상처",
                description="과실 표면에 우박 충격으로 보이는 상처가 보입니다.",
                certainty=Certainty.OBSERVED,
            )
        ],
        message=None,
        status=PhotoStatus.SUITABLE,
        issues=[],
    )


def review_retake_request() -> ReviewRequest:
    """근접 사진 2장은 이미 분석했고(결과만 보냄), 나무 전체·농지 전경을 새로 올린 상태.

    나무 전체 사진은 흔들려서 다시 찍어야 한다(테스트용 고정 분석값은 note 로 알아본다).
    """
    req = review_request(reinforced=True)
    for e in req.observation.evidences[:2]:
        e.photo_analysis = _stored_close_up(e.evidence_id)
        e.image_url = None
    req.observation.evidences[2].note = "흔들린 사진"
    return req


def plan_request(review_result: ReviewResult | None = None) -> PlanRequest:
    return PlanRequest(
        report=report(),
        observations=all_observations(),
        review_result=review_result,
        waiting_days=6,
    )


def inspection_request() -> InspectionDocumentRequest:
    """12/13 현장조사 결과. 실측 1,650㎡, 낙과 범위는 확인 불가."""
    return InspectionDocumentRequest(
        report=report(),
        observations=all_observations(),
        inspection=InspectionInput(
            inspection_id="INS-0001",
            inspected_at=_at(13, 10, 0),
            checklist_results=[
                ChecklistResult(
                    item_id="C-01", label="농지 위치 및 작물 일치", value=ChecklistValue.MATCH
                ),
                ChecklistResult(
                    item_id="C-03-01",
                    label="① 노지감귤 실제 피해물량 측정",
                    measured_value=1650,
                    measured_unit="㎡",
                    evidence_ids=["EV-1003"],
                    damage_item_no=1,
                ),
                ChecklistResult(
                    item_id="S-01",
                    label="과피 상처 확인",
                    value=ChecklistValue.CONFIRMED,
                    evidence_ids=["EV-1001"],
                ),
                ChecklistResult(
                    item_id="S-02",
                    label="과실 파손 확인",
                    value=ChecklistValue.CONFIRMED,
                    evidence_ids=["EV-1002"],
                ),
                ChecklistResult(
                    item_id="S-03",
                    label="낙과 확인",
                    value=ChecklistValue.UNABLE_TO_CONFIRM,
                    memo="낙과 일부가 수거되어 범위 확인 불가",
                ),
            ],
            item_results=[
                InspectedItem(
                    damage_item_no=1, inspected_quantity=_m2(1650), evidence_ids=["EV-1003"]
                )
            ],
            relevance_note="과피 상처와 과실 파손 모양이 12/6 우박 피해와 관련성이 있음",
            needs_revision_of_previous=False,
            evidence_ids=["EV-1001", "EV-1002", "EV-1003"],
        ),
    )


# 현장조사 08-2: 3구역 대표 3주의 앞면·뒷면·바닥 사진
FRUIT_COUNT_PHOTOS = (
    ("EV-0201", CountTarget.TREE, TreeSide.FRONT),
    ("EV-0202", CountTarget.TREE, TreeSide.BACK),
    ("EV-0203", CountTarget.GROUND, None),
)
FRUIT_COUNT_RETAKE_ID = "EV-0212"  # 흔들려 다시 찍어야 하는 뒷면 사진(테스트 고정값이 POOR로 본다)


def fruit_count_request(retake: bool = False) -> FruitCountRequest:
    photos = [
        CountPhotoInput(evidence_id=i, image_url=_PLACEHOLDER_JPEG, target=t, side=s)
        for i, t, s in FRUIT_COUNT_PHOTOS
    ]
    if retake:
        photos[1].evidence_id = FRUIT_COUNT_RETAKE_ID
    return FruitCountRequest(
        count_id="CNT-0001",
        report_id=REPORT_ID,
        damage_item_no=1,
        sample=Sample(zone_no=3, tree_no=3),
        facility_name="노지감귤",
        growth_stage="수확기",
        photos=photos,
    )
