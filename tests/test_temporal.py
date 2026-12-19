from app import demo_data


def _post(client, req):
    return client.post("/ai/temporal", json=req.model_dump(mode="json"))


def test_day5_recommends_supplement_and_keeps_farmer_areas(client):
    body = _post(client, demo_data.temporal_request()).json()
    result = body["result"]

    assert body["success"] is True
    assert body["next_action"] == "CREATE_SUPPLEMENT_DRAFT"
    assert result["supplement_recommended"] is True
    assert result["area_changes"] == [
        {
            "damage_item_no": 1,
            "facility_name": "노지감귤",
            "before": {"value": 1000, "unit": "㎡"},
            "after": {"value": 1800, "unit": "㎡"},
            "increased": True,
            "source": "FARMER_ESTIMATE",
            "is_official": False,
        }
    ]
    assert result["current_observation_id"] == "OBS-0003"
    assert result["compared_observation_ids"] == ["OBS-0001", "OBS-0002"]


def test_photo_symptoms_vs_farmer_only_symptoms(client):
    result = _post(client, demo_data.temporal_request()).json()["result"]
    sources = {f["phenomenon"]: f["source"] for f in result["new_observations"]}
    assert sources["부패 의심"] == "AI_PHOTO"
    assert sources["낙과"] == "FARMER_REPORT"


def test_no_change_records_only(client):
    req = demo_data.temporal_request()
    req.current_observation.symptoms = []
    req.current_observation.item_estimates = []
    body = _post(client, req).json()
    assert body["next_action"] == "RECORD_ONLY"
    assert body["result"]["supplement_recommended"] is False


def test_evidence_ids_come_from_request(client):
    req = demo_data.temporal_request()
    allowed = {
        e.evidence_id
        for o in [*req.previous_observations, req.current_observation]
        for e in o.evidences
    }
    result = _post(client, req).json()["result"]
    used = {
        i
        for key in ("new_observations", "persistent_observations", "comparison")
        for row in result[key]
        for i in row["evidence_ids"]
    }
    assert used <= allowed and set(result["evidence_ids"]) == allowed
