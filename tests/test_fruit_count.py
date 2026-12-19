"""/ai/fruit-count: 고정 분석값으로 계약 동작을 확인한다."""

import pytest

from app import demo_data
from app.agents.fruit_count import fallen_rate_of


def _post(client, req):
    return client.post("/ai/fruit-count", json=req.model_dump(mode="json"))


def test_counts_three_photos_and_suggests_rate(client):
    body = _post(client, demo_data.fruit_count_request()).json()

    assert body["success"] is True and body["mode"] == "live"
    assert body["report_id"] == "JEJU-2026-0001"
    assert body["next_action"] == "CONFIRM_MEASUREMENT"
    result = body["result"]
    assert result["sample"] == {"zone_no": 3, "tree_no": 3}
    assert (result["fallen_count"], result["attached_count"]) == (45, 105)
    assert result["fallen_rate"] == 30.0
    assert result["counter"] == {"engine": "LLM_VISION", "version": "fruit-count-v1"}

    photos = result["photos"]
    assert [p["evidence_id"] for p in photos] == ["EV-0201", "EV-0202", "EV-0203"]
    assert [(p["attached_count"], p["fallen_count"]) for p in photos] == [
        (60, None),
        (45, None),
        (None, 45),
    ]
    assert all(p["status"] == "SUITABLE" and p["message"] is None for p in photos)
    assert all(p["detections"] == [] for p in photos)
    assert any("적게 셌을 수" in n for n in result["notes"])  # 앞면 occlusion=HIGH


def test_retake_photo_withholds_totals(client):
    body = _post(client, demo_data.fruit_count_request(retake=True)).json()

    assert body["next_action"] == "RETAKE_PHOTOS"
    result = body["result"]
    assert result["fallen_count"] is None and result["attached_count"] is None
    assert result["fallen_rate"] is None
    back = result["photos"][1]
    assert back["status"] == "RETAKE" and back["issues"] == ["FOCUS"]
    assert back["message"] and back["attached_count"] is None
    assert result["photos"][0]["attached_count"] == 60  # 다른 사진의 개수는 그대로 보여준다


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r["photos"].pop(),  # 2장
        lambda r: r["photos"][1].update(side="FRONT"),  # 앞면 두 장
        lambda r: r["photos"][2].update(side="FRONT"),  # 바닥 사진에 방향
        lambda r: r["photos"].append(dict(r["photos"][0], evidence_id="EV-0299")),  # 4장
        lambda r: r["photos"][1].update(evidence_id="EV-0201"),  # ID 중복
    ],
)
def test_invalid_photo_set_returns_422(client, change):
    req = demo_data.fruit_count_request().model_dump(mode="json")
    change(req)
    res = client.post("/ai/fruit-count", json=req)
    body = res.json()
    assert res.status_code == 422
    assert body["success"] is False and body["next_action"] == "MANUAL_INPUT"
    assert body["report_id"] == "JEJU-2026-0001"
    assert body["errors"][0]["code"] == "INVALID_REQUEST"


@pytest.mark.parametrize(
    ("fallen", "attached", "rate"),
    [(45, 105, 30.0), (1, 2, 33.3), (1, 7, 12.5), (0, 10, 0.0), (0, 0, None), (None, 10, None)],
)
def test_fallen_rate(fallen, attached, rate):
    assert fallen_rate_of(fallen, attached) == rate
