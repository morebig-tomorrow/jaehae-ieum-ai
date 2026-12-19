"""/ai/document live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import pytest

from app import demo_data
from app.agents import document
from tests.analysis_fixtures.document import mock_inspection
from tests.fakes import FakeLLM


def _post(client, req):
    return client.post("/ai/document", json=req.model_dump(mode="json"))


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(document, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_inspection_live_sends_field_results_as_text(live_client, fake_llm):
    req = demo_data.inspection_request()
    fake = fake_llm(result=mock_inspection(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    content = fake.calls[0]
    assert {c["type"] for c in content} == {"input_text"}
    text = "\n".join(c["text"] for c in content)
    assert "## 관찰: OBS-0001" in text and "OBS-0003" not in text
    assert "신고 피해물량 1,000㎡ (신고인 추정값)" in text
    assert "  - 1번 ① 노지감귤: 1,650㎡ (사진: EV-1003)" in text
    assert "(현장 실측값, 확정 피해물량 아님)" in text
    assert "- S-03 낙과 확인: 확인 불가, 메모: 낙과 일부가 수거되어 범위 확인 불가" in text
    assert "## 미확인 항목\n- 낙과 확인: 낙과 일부가 수거되어 범위 확인 불가" in text
    assert fake.kwargs["prompt_version"] == "document-inspection-v5"


def test_inspection_live_keeps_code_owned_parts(live_client, fake_llm):
    req = demo_data.inspection_request()
    draft = mock_inspection(req)
    draft.opinion[0].evidence_ids.append("EV-9999")
    fake_llm(result=draft)

    result = _post(live_client, req).json()["result"]

    assert all("EV-9999" not in o["evidence_ids"] for o in result["opinion"])
    assert [u["item_id"] for u in result["unconfirmed_items"]] == ["S-03"]
    assert result["evidence_ids"] == ["EV-1001", "EV-1002", "EV-1003"]
    assert result["disclaimer"].startswith("AI가 작성한 초안입니다.")


def test_unselected_symptoms_are_not_sent_as_none():
    """증상을 고르지 않은 관찰은 '없음'(증상 없음)이 아니라 '선택 안 함'으로 보낸다."""
    from app.agents.prompt_text import observation_text

    initial = demo_data.initial_observation()
    assert initial.symptoms == []
    assert "- 신고인이 고른 증상: 선택 안 함" in observation_text(initial, "관찰")
    initial.symptoms = ["과피 상처", "낙과"]
    assert "- 신고인이 고른 증상: 과피 상처, 낙과" in observation_text(initial, "관찰")
