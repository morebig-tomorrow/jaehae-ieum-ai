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
    assert "evidence_quality" not in body["result"]
    photos = body["result"]["photos"]
    assert [p["evidence_id"] for p in photos] == ["EV-0001", "EV-0002"]
    assert all(p["status"] == "SUITABLE" and not p["reused"] for p in photos)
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
    used |= {p["evidence_id"] for p in result["photos"]}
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


def test_retake_reuses_stored_photos_and_excludes_retake_photo(client):
    body = _post(client, demo_data.review_retake_request()).json()
    result = body["result"]

    assert body["next_action"] == "RETAKE_PHOTOS"
    photos = {p["evidence_id"]: p for p in result["photos"]}
    assert [p["reused"] for p in result["photos"]] == [True, True, False, False]
    blurry = photos["EV-0003"]
    assert blurry["status"] == "RETAKE" and blurry["issues"] == ["FOCUS"]
    assert blurry["message"] and blurry["findings"] == []
    assert photos["EV-0004"]["status"] == "SUITABLE" and photos["EV-0004"]["message"] is None

    # 다시 찍을 사진은 근거로 쓰지 않고, 부족한 증거에도 넣지 않는다
    used = {i for f in result["observed_damage"] for i in f["evidence_ids"]}
    used |= {i for s in result["satisfied_evidence"] for i in s["evidence_ids"]}
    used |= set(result["consistency"]["evidence_ids"])
    assert "EV-0003" not in used
    assert {s["type"] for s in result["satisfied_evidence"]} == {"CLOSE_UP", "FIELD_OVERVIEW"}
    assert result["missing_evidence"] == [] and result["guidance"] == []


def test_required_subjects_decide_missing_evidence(client):
    req = demo_data.review_request()
    req.required_subjects = ["DAMAGE_ZONE", "FIELD_OVERVIEW", "CLOSE_UP"]
    result = _post(client, req).json()["result"]
    assert [m["type"] for m in result["missing_evidence"]] == ["DAMAGE_ZONE", "FIELD_OVERVIEW"]
    assert [g["target"] for g in result["guidance"]] == ["DAMAGE_ZONE", "FIELD_OVERVIEW"]


def test_unsupported_required_subject_is_invalid_request(client):
    body = demo_data.review_request().model_dump(mode="json")
    body["required_subjects"] = ["OTHER"]
    assert client.post("/ai/review", json=body).status_code == 422


def test_new_photo_without_image_is_invalid_request(client):
    body = demo_data.review_request().model_dump(mode="json")
    body["observation"]["evidences"][0]["image_url"] = None
    res = client.post("/ai/review", json=body)
    assert res.status_code == 422
    assert res.json()["errors"][0]["code"] == "INVALID_REQUEST"


def test_photo_check_endpoint_is_removed(client):
    assert client.post("/ai/photo-check", json={}).status_code == 404


@pytest.mark.parametrize(
    ("subject", "changes", "issues"),
    [
        ("CLOSE_UP", {}, []),
        ("CLOSE_UP", {"focus": "POOR"}, ["FOCUS"]),
        ("CLOSE_UP", {"brightness": "UNKNOWN"}, ["BRIGHTNESS"]),
        ("CLOSE_UP", {"subject_match": "UNKNOWN"}, ["SUBJECT_MISMATCH"]),
        ("CLOSE_UP", {"coverage": "UNKNOWN"}, []),
        ("CLOSE_UP", {"coverage": "POOR", "focus": "POOR"}, ["FOCUS", "COVERAGE"]),
        ("UNKNOWN", {"subject_match": "UNKNOWN"}, []),  # 대상을 고르지 않은 사진은 대상 판정 안 함
    ],
)
def test_issues_rules(subject, changes, issues):
    from app.agents.photo_analysis import issues_of
    from app.schemas.common import PhotoAnalysisDraft

    draft = PhotoAnalysisDraft(
        **{
            "subject_match": "MATCH",
            "crop_identifiable": "GOOD",
            "focus": "GOOD",
            "brightness": "GOOD",
            "coverage": "GOOD",
            "findings": [],
            "message": None,
            **changes,
        }
    )
    assert issues_of(draft, subject) == issues
