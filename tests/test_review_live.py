"""/ai/review live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import asyncio
import base64
import io
from types import SimpleNamespace

import pytest
from PIL import Image

from app import demo_data
from app.agents import review
from app.agents.base import AgentError
from app.config import Settings
from app.llm.client import LLMClient
from app.llm.images import to_jpeg_data_url
from app.mocks.review import mock_review
from app.schemas.review import ReviewAnalysis


class FakeLLM:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    async def structured(self, *, content, **kwargs):
        self.calls.append(content)
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


def _post(client, req):
    return client.post("/ai/review", json=req.model_dump(mode="json"))


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(review, "get_llm_client", lambda settings: fake)
        return fake

    return install


def test_live_sends_photos_with_ids_and_filters_result(live_client, fake_llm):
    req = demo_data.review_request()
    analysis = mock_review(req)
    # LLM이 없는 ID를 만들고, 사진 하나의 품질 평가를 빠뜨린 경우
    analysis.observed_damage[0].evidence_ids.append("EV-9999")
    analysis.evidence_quality = analysis.evidence_quality[1:]
    fake = fake_llm(result=analysis)

    body = _post(live_client, req).json()

    assert body["success"] is True and body["mode"] == "live"
    content = fake.calls[0]
    ids = [e.evidence_id for e in req.observation.evidences]
    assert [c["type"] for c in content].count("input_image") == len(ids)
    captions = [c["text"] for c in content if c["type"] == "input_text"]
    assert all(any(f"[evidence_id: {i}]" in t for t in captions) for i in ids)
    assert "농민 추정값" in captions[0]
    assert fake.kwargs["agent"] == "review" and fake.kwargs["prompt_version"] == "review-v2"

    result = body["result"]
    assert "EV-9999" not in result["observed_damage"][0]["evidence_ids"]
    assert [q["evidence_id"] for q in result["evidence_quality"]] == ids
    assert result["evidence_quality"][0]["overall"] == "UNKNOWN"


def test_llm_failure_becomes_manual_input(live_client, fake_llm):
    from app.schemas.common import ErrorCode

    fake_llm(error=AgentError(ErrorCode.LLM_REFUSAL, "AI가 요청 처리를 거절했습니다."))
    body = _post(live_client, demo_data.review_request()).json()
    assert body["success"] is False and body["next_action"] == "MANUAL_INPUT"
    assert body["errors"][0]["code"] == "LLM_REFUSAL"


def test_broken_image_becomes_image_load_failed(live_client, fake_llm):
    fake_llm(result=None)
    req = demo_data.review_request()
    req.observation.evidences[0].image_url = "data:image/jpeg;base64,not-base64!!"
    body = _post(live_client, req).json()
    assert body["errors"][0]["code"] == "IMAGE_LOAD_FAILED"
    assert req.observation.evidences[0].evidence_id in body["errors"][0]["message"]


def test_missing_api_settings_becomes_manual_input(client):
    from app.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, ai_mode="live")
    body = _post(client, demo_data.review_request()).json()
    assert body["success"] is False and body["mode"] == "live"
    assert body["errors"][0]["code"] == "LLM_ERROR"


def test_image_is_resized_to_max_edge():
    buf = io.BytesIO()
    Image.new("RGB", (4000, 1000)).save(buf, "PNG")
    url = to_jpeg_data_url(buf.getvalue(), 2048)
    with Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as img:
        assert img.format == "JPEG" and max(img.size) == 2048


# --- LLMClient 응답 검사 ---------------------------------------------------


def _response(status="completed", reason=None, parsed=None, refusal=False):
    part = SimpleNamespace(type="refusal" if refusal else "output_text")
    return SimpleNamespace(
        model="test-model",
        status=status,
        incomplete_details=SimpleNamespace(reason=reason) if reason else None,
        output=[SimpleNamespace(type="message", content=[part])],
        output_parsed=parsed,
        usage=None,
        id="resp_test",
    )


def _client_returning(response):
    from tests.conftest import LIVE_SETTINGS

    llm = LLMClient(LIVE_SETTINGS)

    async def parse(**kwargs):
        return response

    llm._client = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    return llm


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (_response(status="incomplete", reason="max_output_tokens"), "SCHEMA_VALIDATION_FAILED"),
        (_response(status="incomplete", reason="content_filter"), "LLM_REFUSAL"),
        (_response(refusal=True), "LLM_REFUSAL"),
        (_response(parsed=None), "SCHEMA_VALIDATION_FAILED"),
    ],
)
def test_llm_client_rejects_unusable_responses(response, code):
    call = _client_returning(response).structured(
        agent="review",
        report_id="R-1",
        prompt_version="review-v1",
        instructions="",
        content=[],
        output_model=ReviewAnalysis,
    )
    with pytest.raises(AgentError) as exc:
        asyncio.run(call)
    assert exc.value.code == code


def test_report_text_separates_dates():
    req = demo_data.review_request()
    text = review.report_text(req)
    assert "- 재해 발생일: 2026-12-06" in text
    assert "- 신고일: 2026-12-07" in text
    assert "- 관찰일(이번 사진을 올린 날): 2026-12-07" in text

    req.report.reported_at = None
    assert "- 신고일: 미상" in review.report_text(req)
