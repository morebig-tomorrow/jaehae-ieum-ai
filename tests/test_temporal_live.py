"""/ai/temporal live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import pytest

from app import demo_data
from app.agents import temporal
from tests.analysis_fixtures.temporal import mock_temporal
from tests.fakes import FakeLLM


def _post(client, req):
    return client.post("/ai/temporal", json=req.model_dump(mode="json"))


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(temporal, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_live_sends_timeline_in_order_with_photos(live_client, fake_llm):
    req = demo_data.temporal_request()
    fake = fake_llm(result=mock_temporal(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    content = fake.calls[0]
    texts = [c["text"] for c in content if c["type"] == "input_text"]
    headers = [t.splitlines()[0] for t in texts if t.startswith("## ") and "관찰" in t[:10]]
    assert headers == [
        "## 이전 관찰: OBS-0001 (최초 신고)",
        "## 이전 관찰: OBS-0002 (추가 기록)",
        "## 이번 관찰: OBS-0003 (추가 기록)",
    ]
    all_photos = [*req.previous_observations, req.current_observation]
    n_photos = sum(len(o.evidences) for o in all_photos)
    assert [c["type"] for c in content].count("input_image") == n_photos
    assert "항목별 신고인 추정 피해물량 변화 (신고인 추정값, 공식 확인값 아님)" in texts[0]
    assert "  - 1번 ① 노지감귤: 1,000㎡ → 1,800㎡" in texts[0]
    assert fake.kwargs["agent"] == "temporal"
    assert fake.kwargs["prompt_version"] == "temporal-v5"


def test_area_increase_forces_supplement_and_filters_ids(live_client, fake_llm):
    req = demo_data.temporal_request()
    analysis = mock_temporal(req)
    analysis.new_observations = []
    analysis.supplement_recommended = False
    analysis.supplement_reason = None
    analysis.persistent_observations[0].evidence_ids.append("EV-9999")
    fake_llm(result=analysis)

    body = _post(live_client, req).json()
    result = body["result"]

    assert body["next_action"] == "CREATE_SUPPLEMENT_DRAFT"
    assert result["supplement_recommended"] is True
    assert result["supplement_reason"] == "신고인 추정 피해물량이 늘었습니다(1번)."
    assert "EV-9999" not in result["persistent_observations"][0]["evidence_ids"]


def test_no_change_records_only(live_client, fake_llm):
    req = demo_data.temporal_request()
    req.current_observation.item_estimates = []
    analysis = mock_temporal(req)
    analysis.new_observations = []
    analysis.supplement_recommended = False
    analysis.supplement_reason = None
    fake_llm(result=analysis)

    body = _post(live_client, req).json()
    assert body["next_action"] == "RECORD_ONLY"
    assert body["result"]["area_changes"][0]["after"] is None
