import pytest

from app import demo_data


def _post(client, req):
    return client.post("/ai/review", json=req.model_dump(mode="json"))


def test_initial_photos_request_more_evidence(client):
    req = demo_data.review_request()
    body = _post(client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    assert body["next_action"] == "REQUEST_MORE_EVIDENCE"
    missing = {m["type"] for m in body["result"]["missing_evidence"]}
    assert missing == {"WHOLE_TREE", "FIELD_OVERVIEW"}
    assert "recheck_recommended" not in body["result"]
    assert "missing_fields" not in body["result"]


def test_reinforced_photos_ready_to_submit(client):
    body = _post(client, demo_data.review_request(reinforced=True)).json()
    assert body["next_action"] == "READY_TO_SUBMIT"
    assert body["result"]["missing_evidence"] == []


def test_evidence_ids_come_from_request(client):
    req = demo_data.review_request(reinforced=True)
    allowed = {e.evidence_id for e in req.observation.evidences}
    result = _post(client, req).json()["result"]

    used = {i for f in result["observed_damage"] for i in f["evidence_ids"]}
    used |= {i for s in result["satisfied_evidence"] for i in s["evidence_ids"]}
    used |= {q["evidence_id"] for q in result["evidence_quality"]}
    assert used and used <= allowed


def test_empty_report_fields_do_not_block(client):
    req = demo_data.review_request()
    req.report.damage_items = []
    req.report.disaster_type = None
    assert _post(client, req).json()["success"] is True


def test_invalid_request_returns_common_422(client):
    res = client.post("/ai/review", json={"report": {"report_id": "JEJU-2026-0001"}})
    body = res.json()
    assert res.status_code == 422
    assert body["success"] is False and body["next_action"] == "MANUAL_INPUT"
    assert body["report_id"] == "JEJU-2026-0001"
    assert body["errors"][0]["code"] == "INVALID_REQUEST"
    assert body["errors"][0]["field"] == "observation"


def test_unknown_disaster_type_from_backend_is_accepted(client):
    """재해 유형은 Backend 재해 사건의 코드 그대로다. 목록 밖 코드도 422 없이 받는다."""
    req = demo_data.review_request()
    req.report.disaster_type = "TYPHOON"
    req.report.disaster_name = "2026-09-10 제주 태풍"
    res = _post(client, req)
    assert res.status_code == 200 and res.json()["success"] is True


def test_disaster_lines_show_event_and_fixed_type():
    from app.agents.prompt_text import disaster_lines
    from app.schemas.common import disaster_label

    report = demo_data.review_request().report
    lines = disaster_lines(report)
    assert "- 재해 사건: 2026-12-06 제주 우박 (가상 시연 사례)" in lines
    assert "- 재해 유형: 우박 (신고 때 정해진 값)" in lines
    assert disaster_label("TYPHOON") == "TYPHOON"
    assert disaster_label(None) == "미상"


def test_guidance_target_matches_missing_evidence_type(client):
    """웹·Backend는 guidance.target 을 missing_evidence.type 과 비교해 안내를 붙인다."""
    result = _post(client, demo_data.review_request()).json()["result"]
    missing = {(m["type"], m["damage_item_no"]) for m in result["missing_evidence"]}
    targets = {(g["target"], g["damage_item_no"]) for g in result["guidance"]}
    assert missing and targets == missing


@pytest.mark.parametrize(
    ("crop", "focus", "brightness", "coverage", "expected"),
    [
        ("GOOD", "GOOD", "GOOD", "POOR", "GOOD"),  # 근접 사진은 범위가 좁아도 괜찮다
        ("GOOD", "POOR", "GOOD", "GOOD", "POOR"),
        ("UNKNOWN", "GOOD", "POOR", "GOOD", "POOR"),
        ("GOOD", "UNKNOWN", "GOOD", "GOOD", "UNKNOWN"),
    ],
)
def test_overall_quality_is_computed_in_code(crop, focus, brightness, coverage, expected):
    from app.agents.review import overall_quality
    from app.schemas.review import EvidenceQualityAnalysis

    q = EvidenceQualityAnalysis(
        evidence_id="EV-0001",
        crop_identifiable=crop,
        focus=focus,
        brightness=brightness,
        coverage=coverage,
    )
    assert overall_quality(q) == expected


def test_llm_output_has_no_overall():
    from app.schemas.review import ReviewAnalysis

    quality_schema = ReviewAnalysis.model_json_schema()["$defs"]["EvidenceQualityAnalysis"]
    assert "overall" not in quality_schema["properties"]
