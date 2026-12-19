"""/ai/fruit-count live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import pytest

from app import demo_data
from app.agents import fruit_count
from app.schemas.common import Quality
from app.schemas.fruit_count import CountDraft
from tests.analysis_fixtures.fruit_count import mock_count
from tests.fakes import FakeLLM


def _post(client, req):
    return client.post("/ai/fruit-count", json=req.model_dump(mode="json"))


def _kind(content) -> str:
    text = content[0]["text"]
    return next(k for k in ("TREE 앞면", "TREE 뒷면", "GROUND") if k in text)


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(fruit_count, "get_llm_client", lambda settings: fake)
        return fake

    return install


def _by_kind(req, **updates):
    photos = {
        "TREE 앞면": req.photos[0],
        "TREE 뒷면": req.photos[1],
        "GROUND": req.photos[2],
    }

    def result(kwargs, content):
        kind = _kind(content)
        draft = mock_count(photos[kind])
        return draft.model_copy(update=updates.get(kind, {}))

    return result


def test_live_counts_each_photo_with_one_image(live_client, fake_llm):
    req = demo_data.fruit_count_request()
    fake = fake_llm(result=_by_kind(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["next_action"] == "CONFIRM_MEASUREMENT"
    assert len(fake.requests) == 3
    for kwargs, content in fake.requests:
        assert kwargs["agent"] == "fruit-count"
        assert kwargs["prompt_version"] == "fruit-count-v1"
        assert kwargs["output_model"] is CountDraft
        assert sum(c["type"] == "input_image" for c in content) == 1
    assert sorted(_kind(c) for _, c in fake.requests) == ["GROUND", "TREE 뒷면", "TREE 앞면"]
    assert body["result"]["fallen_rate"] == 30.0


def test_live_code_decides_retake_and_clips_negative_cells(live_client, fake_llm):
    req = demo_data.fruit_count_request()
    fake_llm(
        result=_by_kind(
            req,
            GROUND={"subject_match": "MISMATCH", "message": "바닥이 보이게 찍어 주세요."},
            **{"TREE 앞면": {"cell_counts": [5, -3, 5], "message": "무시될 문장"}},
        )
    )
    result = _post(live_client, req).json()["result"]

    front, _, ground = result["photos"]
    assert front["status"] == "SUITABLE" and front["attached_count"] == 10
    assert front["message"] is None  # 적합한 사진의 안내 문장은 버린다
    assert ground["status"] == "RETAKE" and ground["issues"] == ["SUBJECT_MISMATCH"]
    assert ground["fallen_count"] is None
    assert result["fallen_rate"] is None


def test_live_unknown_quality_counts_as_retake(live_client, fake_llm):
    req = demo_data.fruit_count_request()
    fake_llm(result=_by_kind(req, GROUND={"brightness": Quality.UNKNOWN}))
    body = _post(live_client, req).json()
    assert body["next_action"] == "RETAKE_PHOTOS"
    assert body["result"]["photos"][2]["issues"] == ["BRIGHTNESS"]


def test_live_llm_failure_returns_manual_input(live_client, fake_llm):
    fake_llm(error=RuntimeError("boom"))
    body = _post(live_client, demo_data.fruit_count_request()).json()
    assert body["success"] is False and body["next_action"] == "MANUAL_INPUT"
    assert body["errors"][0]["code"] == "INTERNAL_ERROR"


def test_live_bad_image_returns_image_load_failed(live_client, fake_llm):
    fake = fake_llm(result=lambda kwargs, content: None)
    req = demo_data.fruit_count_request()
    req.photos[2].image_url = "data:image/jpeg;base64,not-an-image"
    body = _post(live_client, req).json()
    assert body["success"] is False
    assert body["errors"][0]["code"] == "IMAGE_LOAD_FAILED"
    assert "EV-0203" in body["errors"][0]["message"]
    assert all(_kind(c) != "GROUND" for _, c in fake.requests)
