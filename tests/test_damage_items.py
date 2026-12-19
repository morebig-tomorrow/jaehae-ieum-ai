"""피해신고서 피해내용 ①~⑩ (damage_items) 과 피해물량 단위."""

from app import demo_data
from app.agents.base import keep_known_item_nos
from app.schemas.common import (
    DamageItemInput,
    DamageQuantity,
    EvidenceInput,
    PhotoSubject,
    ReviewItem,
)
from app.schemas.review import Consistency, ConsistencyStatus, ReviewSummaryAnalysis


def _q(value: float, unit: str) -> DamageQuantity:
    return DamageQuantity(value=value, unit=unit)


def _two_items(report):
    report.damage_items.append(
        DamageItemInput(
            item_no=2,
            facility_name="비가림 하우스",
            total_area_m2=660,
            reported_quantity=_q(1, "동"),
        )
    )
    return report


def test_more_than_ten_items_is_invalid_request(client):
    body = demo_data.review_request().model_dump(mode="json")
    body["report"]["damage_items"] = [
        {"item_no": n % 10 + 1, "facility_name": f"시설 {n}"} for n in range(11)
    ]
    res = client.post("/ai/review", json=body)
    assert res.status_code == 422
    assert res.json()["errors"][0]["code"] == "INVALID_REQUEST"


def test_duplicate_item_no_is_invalid_request(client):
    body = demo_data.review_request().model_dump(mode="json")
    body["report"]["damage_items"].append({"item_no": 1, "facility_name": "중복"})
    res = client.post("/ai/review", json=body)
    assert res.status_code == 422
    assert res.json()["errors"][0]["field"] == "report.damage_items"


def test_review_checks_evidence_per_item(client):
    req = demo_data.review_request(reinforced=True)
    _two_items(req.report)
    req.observation.evidences.append(
        EvidenceInput(
            evidence_id="EV-0010",
            image_url=req.observation.evidences[0].image_url,
            subject=PhotoSubject.CLOSE_UP,
            damage_item_no=2,
        )
    )
    result = client.post("/ai/review", json=req.model_dump(mode="json")).json()["result"]

    missing = {(m["damage_item_no"], m["type"]) for m in result["missing_evidence"]}
    assert missing == {(2, "WHOLE_TREE"), (2, "FIELD_OVERVIEW")}
    item2 = [f for f in result["observed_damage"] if f["damage_item_no"] == 2]
    assert item2 and all(f["evidence_ids"] == ["EV-0010"] for f in item2)
    assert any(m["label"].startswith("② 비가림 하우스") for m in result["missing_evidence"])


def test_plan_measures_each_item(client):
    req = demo_data.plan_request()
    _two_items(req.report)
    checklist = client.post("/ai/plan", json=req.model_dump(mode="json")).json()["result"][
        "checklist"
    ]
    measures = [c for c in checklist if c["item_id"].startswith("C-03")]
    assert [(c["item_id"], c["damage_item_no"]) for c in measures] == [
        ("C-03-01", 1),
        ("C-03-02", 2),
    ]
    assert measures[1]["label"] == "② 비가림 하우스 실제 피해물량 측정"


def test_unknown_item_no_from_llm_becomes_null():
    summary = ReviewSummaryAnalysis(
        consistency=Consistency(status=ConsistencyStatus.UNCLEAR, explanation="근거 부족"),
        farmer_message="안내",
        review_items=[
            ReviewItem(item="a", reason="r", damage_item_no=7),  # 요청에 없는 번호
            ReviewItem(item="b", reason="r", damage_item_no=1),
        ],
    )
    cleaned = keep_known_item_nos(summary, [1])
    assert [i.damage_item_no for i in cleaned.review_items] == [None, 1]
