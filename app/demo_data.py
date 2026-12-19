"""시연 사례(가상): 2026-12-06 서귀포시 남원읍 노지감귤 우박 피해, JEJU-2026-0001.

테스트, Swagger 예시, docs/examples JSON 생성에 같이 쓴다.
"""

from datetime import date, datetime, timedelta, timezone

from app.schemas.common import (
    DamageItemInput,
    DamageQuantity,
    DisasterType,
    EvidenceInput,
    EvidenceSource,
    ItemEstimate,
    ObservationInput,
    ObservationType,
    PhotoSubject,
    ReportInput,
)
from app.schemas.document import (
    ChecklistResult,
    ChecklistValue,
    InspectedItem,
    InspectionDocumentRequest,
    InspectionInput,
    SupplementDocumentRequest,
)
from app.schemas.plan import PlanRequest
from app.schemas.review import ReviewRequest, ReviewResult
from app.schemas.temporal import TemporalRequest, TemporalResult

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
        item_estimates=[ItemEstimate(item_no=1, reported_quantity=_m2(1000))],
        evidences=evidences,
    )


def day3_observation() -> ObservationInput:
    """3일 차(12/09) 재관찰. 기존 상처 재확인."""
    return ObservationInput(
        observation_id="OBS-0002",
        observation_type=ObservationType.FOLLOW_UP,
        observed_at=_at(9, 14, 0),
        submitted_at=_at(9, 14, 20),
        description="기존 상처 부위 재확인",
        evidences=[
            _evidence("EV-0005", PhotoSubject.CLOSE_UP, _at(9, 13, 50)),
            _evidence("EV-0006", PhotoSubject.WHOLE_TREE, _at(9, 13, 55)),
        ],
    )


def day5_observation() -> ObservationInput:
    """5일 차(12/11) 추가 피해. 변색·부패 의심·낙과, 신고인 추정 1,800㎡."""
    return ObservationInput(
        observation_id="OBS-0003",
        observation_type=ObservationType.FOLLOW_UP,
        observed_at=_at(11, 15, 0),
        submitted_at=_at(11, 15, 30),
        description="상처 부위가 변색되고 일부 과실에서 부패가 의심됨. 낙과가 생김",
        symptoms=["변색", "부패 의심", "낙과"],
        item_estimates=[ItemEstimate(item_no=1, reported_quantity=_m2(1800))],
        evidences=[
            _evidence("EV-0007", PhotoSubject.CLOSE_UP, _at(11, 14, 40)),
            _evidence("EV-0008", PhotoSubject.DAMAGE_ZONE, _at(11, 14, 45)),
            _evidence("EV-0009", PhotoSubject.FIELD_OVERVIEW, _at(11, 14, 50)),
        ],
    )


def all_observations() -> list[ObservationInput]:
    return [initial_observation(reinforced=True), day3_observation(), day5_observation()]


# ---------------------------------------------------------------------------
# 엔드포인트별 요청 예시
# ---------------------------------------------------------------------------


def review_request(reinforced: bool = False) -> ReviewRequest:
    return ReviewRequest(report=report(), observation=initial_observation(reinforced))


def temporal_request() -> TemporalRequest:
    return TemporalRequest(
        report=report(),
        previous_observations=[initial_observation(reinforced=True), day3_observation()],
        current_observation=day5_observation(),
    )


def plan_request(
    review_result: ReviewResult | None = None,
    temporal_result: TemporalResult | None = None,
) -> PlanRequest:
    return PlanRequest(
        report=report(),
        observations=all_observations(),
        review_result=review_result,
        temporal_results=[temporal_result] if temporal_result else [],
        waiting_days=6,
    )


def supplement_request(temporal_result: TemporalResult) -> SupplementDocumentRequest:
    return SupplementDocumentRequest(
        report=report(),
        initial_observation=initial_observation(reinforced=True),
        current_observation=day5_observation(),
        temporal_result=temporal_result,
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
                    item_id="S-04",
                    label="부패 의심 확인",
                    value=ChecklistValue.CONFIRMED,
                    evidence_ids=["EV-1002"],
                ),
                ChecklistResult(
                    item_id="S-05",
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
            relevance_note="과피 상처 위치와 부패 부위가 일치하여 12/6 우박 피해와 관련성이 있음",
            needs_revision_of_previous=False,
            evidence_ids=["EV-1001", "EV-1002", "EV-1003"],
        ),
    )
