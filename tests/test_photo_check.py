"""/ai/photo-check: 사진 한 장 촬영 적합성 확인."""

import pytest

from app import demo_data
from app.agents import photo_check
from app.agents.base import AgentError
from app.prompts.photo_check import VERSION
from app.schemas.common import ErrorCode, Quality
from app.schemas.photo_check import PhotoCheckAnalysis, SubjectMatch
from tests.analysis_fixtures.photo_check import mock_photo_check
from tests.fakes import FakeLLM


def _post(client, body):
    return client.post("/ai/photo-check", json=body)


def _analysis(**changes) -> PhotoCheckAnalysis:
    base = mock_photo_check(demo_data.photo_check_request())
    return base.model_copy(update=changes)


def test_good_photo_is_suitable(client):
    body = _post(client, demo_data.photo_check_request().model_dump(mode="json")).json()

    assert body["success"] is True and body["mode"] == "live"
    assert body["report_id"] == "PHOTO-CHECK-0001"
    assert body["next_action"] == "READY_TO_SUBMIT"
    result = body["result"]
    assert result["status"] == "SUITABLE" and result["issues"] == []
    assert set(result) == {
        "status",
        "issues",
        "subject_match",
        "crop_identifiable",
        "focus",
        "brightness",
        "coverage",
        "message",
    }


@pytest.mark.parametrize(
    ("changes", "issues"),
    [
        ({"focus": Quality.POOR}, ["FOCUS"]),
        ({"brightness": Quality.UNKNOWN}, ["BRIGHTNESS"]),
        ({"subject_match": SubjectMatch.MISMATCH}, ["SUBJECT_MISMATCH"]),
        ({"subject_match": SubjectMatch.UNKNOWN}, ["SUBJECT_MISMATCH"]),
        ({"coverage": Quality.POOR}, ["COVERAGE"]),
        ({"coverage": Quality.UNKNOWN}, []),
        (
            {"coverage": Quality.POOR, "focus": Quality.POOR, "brightness": Quality.POOR},
            ["FOCUS", "BRIGHTNESS", "COVERAGE"],
        ),
    ],
)
def test_code_decides_status_and_issue_order(changes, issues):
    assert photo_check.issues_of(_analysis(**changes)) == issues


@pytest.mark.parametrize("subject", ["OTHER", "UNKNOWN", "LATER"])
def test_unsupported_subject_is_invalid_request(client, subject):
    body = demo_data.photo_check_request().model_dump(mode="json")
    body["subject"] = subject
    res = _post(client, body)
    assert res.status_code == 422
    assert res.json()["report_id"] == "PHOTO-CHECK-0001"
    assert res.json()["errors"][0]["field"] == "subject"


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(photo_check, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_live_sends_one_photo_and_returns_retake(live_client, fake_llm):
    req = demo_data.photo_check_request()
    fake = fake_llm(result=_analysis(focus=Quality.POOR, message="초점을 맞춰 다시 찍어 주세요."))

    body = _post(live_client, req.model_dump(mode="json")).json()

    assert body["success"] is True
    assert body["next_action"] == "REQUEST_MORE_EVIDENCE"
    assert body["result"]["status"] == "RETAKE" and body["result"]["issues"] == ["FOCUS"]
    assert body["result"]["message"] == "초점을 맞춰 다시 찍어 주세요."
    content = fake.calls[0]
    assert [c["type"] for c in content].count("input_image") == 1
    assert "WHOLE_TREE (나무 전체)" in content[0]["text"]
    assert fake.kwargs["agent"] == "photo-check"
    assert fake.kwargs["prompt_version"] == VERSION
    assert fake.kwargs["report_id"] == "PHOTO-CHECK-0001"


def test_live_failure_returns_manual_input(live_client, fake_llm):
    fake_llm(error=AgentError(ErrorCode.LLM_TIMEOUT, "AI 응답 시간이 초과되었습니다."))
    body = _post(live_client, demo_data.photo_check_request().model_dump(mode="json")).json()
    assert body["success"] is False and body["result"] is None
    assert body["next_action"] == "MANUAL_INPUT"
    assert body["errors"][0]["code"] == "LLM_TIMEOUT"


def test_broken_image_returns_image_load_failed(live_client, fake_llm):
    fake = fake_llm(result=_analysis())
    body = demo_data.photo_check_request().model_dump(mode="json")
    body["image_url"] = "data:image/jpeg;base64,bm90LWFuLWltYWdl"
    res = _post(live_client, body).json()
    assert res["success"] is False and res["errors"][0]["code"] == "IMAGE_LOAD_FAILED"
    assert fake.calls == []
