"""/ai/document live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import pytest

from app import demo_data
from app.agents import document
from app.agents.temporal import area_changes
from tests.analysis_fixtures.document import mock_inspection, mock_supplement
from tests.analysis_fixtures.temporal import mock_temporal
from app.schemas.temporal import TemporalResult
from tests.fakes import FakeLLM


def _post(client, req):
    return client.post("/ai/document", json=req.model_dump(mode="json"))


def _supplement_request():
    """Mock temporal 결과를 응답 모델로 감싸 보완 요청서 요청을 만든다."""
    temporal_req = demo_data.temporal_request()
    analysis = mock_temporal(temporal_req)
    temporal_result = TemporalResult(
        **dict(analysis),
        current_observation_id=temporal_req.current_observation.observation_id,
        compared_observation_ids=[o.observation_id for o in temporal_req.previous_observations],
        area_changes=area_changes(temporal_req),
        evidence_ids=[],
    )
    return demo_data.supplement_request(temporal_result)


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(document, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_supplement_live_sends_text_only(live_client, fake_llm):
    req = _supplement_request()
    fake = fake_llm(result=mock_supplement(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    assert body["next_action"] == "AWAIT_OFFICER_REVIEW"
    content = fake.calls[0]
    assert {c["type"] for c in content} == {"input_text"}
    text = "\n".join(c["text"] for c in content)
    assert "- 항목별 신고인 추정 피해물량 변화 (신고인 추정값, 공식 확인값 아님):" in text
    assert "  - 1번 ① 노지감귤: 1,000㎡ → 1,800㎡" in text
    assert "## 최초 관찰: OBS-0001" in text and "## 이번 관찰: OBS-0003" in text
    assert "[evidence_id: EV-0007]" in text
    assert "## 시점 비교 결과" in text
    assert fake.kwargs["agent"] == "document"
    assert fake.kwargs["prompt_version"] == "document-supplement-v5"


def test_supplement_live_filters_unknown_ids_and_adds_disclaimer(live_client, fake_llm):
    req = _supplement_request()
    draft = mock_supplement(req)
    draft.opinion[0].evidence_ids.append("EV-9999")
    fake_llm(result=draft)

    result = _post(live_client, req).json()["result"]

    assert all("EV-9999" not in o["evidence_ids"] for o in result["opinion"])
    assert result["evidence_ids"] == ["EV-0007", "EV-0008", "EV-0009"]
    assert result["disclaimer"].startswith("AI가 작성한 초안입니다.")


def test_inspection_live_sends_field_results_as_text(live_client, fake_llm):
    req = demo_data.inspection_request()
    fake = fake_llm(result=mock_inspection(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    content = fake.calls[0]
    assert {c["type"] for c in content} == {"input_text"}
    text = "\n".join(c["text"] for c in content)
    assert "## 관찰: OBS-0001" in text and "## 관찰: OBS-0003" in text
    assert "1번 ① 신고인 추정 피해물량: 1,800㎡ (신고인 추정값)" in text
    assert "  - 1번 ① 노지감귤: 1,650㎡ (사진: EV-1003)" in text
    assert "(현장 실측값, 확정 피해물량 아님)" in text
    assert "- S-05 낙과 확인: 확인 불가, 메모: 낙과 일부가 수거되어 범위 확인 불가" in text
    assert "## 미확인 항목\n- 낙과 확인: 낙과 일부가 수거되어 범위 확인 불가" in text
    assert fake.kwargs["prompt_version"] == "document-inspection-v4"


def test_inspection_live_keeps_code_owned_parts(live_client, fake_llm):
    req = demo_data.inspection_request()
    draft = mock_inspection(req)
    draft.opinion[0].evidence_ids.append("EV-9999")
    fake_llm(result=draft)

    result = _post(live_client, req).json()["result"]

    assert all("EV-9999" not in o["evidence_ids"] for o in result["opinion"])
    assert [u["item_id"] for u in result["unconfirmed_items"]] == ["S-05"]
    assert result["evidence_ids"] == ["EV-1001", "EV-1002", "EV-1003"]
    assert result["disclaimer"].startswith("AI가 작성한 초안입니다.")


def test_unselected_symptoms_are_not_sent_as_none():
    """증상을 고르지 않은 관찰은 '없음'(증상 없음)이 아니라 '선택 안 함'으로 보낸다."""
    from app.agents.prompt_text import observation_text

    initial = demo_data.initial_observation()
    assert initial.symptoms == []
    assert "- 신고인이 고른 증상: 선택 안 함" in observation_text(initial, "관찰")
    assert "- 신고인이 고른 증상: 변색, 부패 의심, 낙과" in observation_text(
        demo_data.day5_observation(), "관찰"
    )
