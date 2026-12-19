"""/ai/plan live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import pytest

from app.agents import plan
from tests.analysis_fixtures.plan import mock_plan
from app.schemas.plan import Complexity, PriorityReason, PriorityReasonType
from tests.fakes import FakeLLM
from tests.test_plan import _full_request


def _post(client, req):
    return client.post("/ai/plan", json=req.model_dump(mode="json"))


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(plan, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_plan_live_sends_history_and_results_as_text(live_client, fake_llm):
    req = _full_request()
    fake = fake_llm(result=mock_plan(req))

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    assert body["next_action"] == "READY_FOR_ALLOCATION"
    content = fake.calls[0]
    assert {c["type"] for c in content} == {"input_text"}
    texts = [c["text"] for c in content]
    headers = [t.splitlines()[0] for t in texts if t.startswith("## 관찰")]
    assert headers == [
        "## 관찰: OBS-0001 (최초 신고)",
        "## 관찰: OBS-0002 (추가 기록)",
        "## 관찰: OBS-0003 (추가 기록)",
    ]
    joined = "\n".join(texts)
    assert "## 신고 검토 결과" in joined
    assert "## 시점 비교 결과 (이번 관찰 OBS-0003)" in joined
    assert "1번 ① 신고인 추정 피해물량: 1,800㎡ (신고인 추정값)" in joined
    assert "1번 ① 노지감귤: 총면적 3,300㎡, 신고 피해물량 1,000㎡ (신고인 추정값)" in joined
    assert "대기" not in joined  # 대기일·관리자 시급성은 코드가 붙이므로 보내지 않는다
    assert fake.kwargs["agent"] == "plan"
    assert fake.kwargs["prompt_version"] == "plan-v5"


def test_plan_live_code_owns_ids_minutes_and_reasons(live_client, fake_llm):
    req = _full_request()
    analysis = mock_plan(req)
    analysis.complexity = Complexity.HIGH
    analysis.case_checklist[0].evidence_ids.append("EV-9999")
    analysis.priority_reasons.append(
        PriorityReason(type=PriorityReasonType.WAITING_DAYS, description="LLM이 만든 대기 사유")
    )
    fake_llm(result=analysis)

    result = _post(live_client, req).json()["result"]

    case_items = [c for c in result["checklist"] if c["category"] == "CASE_SPECIFIC"]
    assert case_items[0]["item_id"] == "S-01"
    assert "EV-9999" not in case_items[0]["evidence_ids"]
    assert result["estimated_minutes"] == 90
    waiting = [r for r in result["priority_reasons"] if r["type"] == "WAITING_DAYS"]
    assert [r["description"] for r in waiting] == ["접수 후 6일째 대기 중입니다."]
