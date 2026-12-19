"""/ai/review live 모드. OpenAI는 호출하지 않고 가짜 클라이언트로 바꾼다."""

import asyncio
import base64
import io
import re
from types import SimpleNamespace

import pytest
from PIL import Image

from app import demo_data
from app.agents import photo_analysis, review
from app.agents.base import AgentError
from app.config import Settings
from app.llm.client import LLMClient
from app.llm.images import to_jpeg_data_url
from app.prompts import photo_analysis as photo_prompt
from app.prompts import review as review_prompt
from app.schemas.common import PhotoAnalysisDraft, PhotoSubject, Quality
from app.schemas.review import ReviewSummaryAnalysis
from tests.analysis_fixtures.review import mock_photo_analysis, mock_review_summary
from tests.fakes import FakeLLM


def _post(client, req):
    return client.post("/ai/review", json=req.model_dump(mode="json"))


def _photo_id(content) -> str:
    text = " ".join(c.get("text", "") for c in content)
    return re.search(r"\[evidence_id: ([^\]]+)\]", text).group(1)


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**kwargs):
        fake = FakeLLM(**kwargs)
        monkeypatch.setattr(photo_analysis, "get_llm_client", lambda settings: fake)
        monkeypatch.setattr(review, "get_llm_client", lambda settings: fake)
        return fake

    return install


def _staged(req, blurry: str | None = None):
    """사진 분석은 사진마다, 신고 검토는 고정 분석값을 돌려준다. 신고 검토에는 없는 ID를 섞는다."""
    evidences = {e.evidence_id: e for e in req.observation.evidences}

    def result(kwargs, content):
        if kwargs["output_model"] is PhotoAnalysisDraft:
            e = evidences[_photo_id(content)]
            draft = mock_photo_analysis(req.report, e)
            poor = {"focus": Quality.POOR}
            return draft.model_copy(update=poor) if e.evidence_id == blurry else draft
        summary = mock_review_summary(req, {}, [])
        summary.consistency.evidence_ids = ["EV-0001", "EV-0003", "EV-9999"]
        return summary

    return result


def _by_model(fake, model):
    return [(k, c) for k, c in fake.requests if k["output_model"] is model]


def test_live_analyzes_each_photo_then_summarizes_text_only(live_client, fake_llm):
    req = demo_data.review_request(reinforced=True)
    fake = fake_llm(result=_staged(req, blurry="EV-0003"))

    body = _post(live_client, req).json()
    assert body["success"] is True and body["mode"] == "live"
    assert body["next_action"] == "RETAKE_PHOTOS"

    photo_calls = _by_model(fake, PhotoAnalysisDraft)
    assert sorted(_photo_id(c) for _, c in photo_calls) == [
        "EV-0001",
        "EV-0002",
        "EV-0003",
        "EV-0004",
    ]
    for kwargs, content in photo_calls:
        assert [c["type"] for c in content].count("input_image") == 1
        assert kwargs["agent"] == "photo-analysis"
        assert kwargs["prompt_version"] == photo_prompt.VERSION
        assert kwargs["report_id"] == "JEJU-2026-0001"

    [(kwargs, content)] = _by_model(fake, ReviewSummaryAnalysis)
    assert all(c["type"] == "input_text" for c in content)
    assert kwargs["agent"] == "review" and kwargs["prompt_version"] == review_prompt.VERSION
    text = "\n".join(c["text"] for c in content)
    assert "[evidence_id: EV-0003]" in text and "다시 촬영 필요(FOCUS)" in text
    assert "신고인 추정값" in text

    result = body["result"]
    # 다시 찍을 사진과 없는 ID는 신고 검토 근거에서 빠진다
    assert result["consistency"]["evidence_ids"] == ["EV-0001"]
    assert [p["status"] for p in result["photos"]] == ["SUITABLE", "SUITABLE", "RETAKE", "SUITABLE"]


def test_live_sends_only_new_photos_to_model(live_client, fake_llm):
    req = demo_data.review_retake_request()
    fake = fake_llm(result=_staged(req))

    body = _post(live_client, req).json()
    assert body["success"] is True
    assert sorted(_photo_id(c) for _, c in _by_model(fake, PhotoAnalysisDraft)) == [
        "EV-0003",
        "EV-0004",
    ]
    assert [p["reused"] for p in body["result"]["photos"]] == [True, True, False, False]


def test_changed_subject_is_analyzed_again(live_client, fake_llm):
    req = demo_data.review_retake_request()
    first = req.observation.evidences[0]
    first.subject = PhotoSubject.WHOLE_TREE
    first.image_url = req.observation.evidences[2].image_url
    fake = fake_llm(result=_staged(req))

    body = _post(live_client, req).json()
    assert "EV-0001" in [_photo_id(c) for _, c in _by_model(fake, PhotoAnalysisDraft)]
    assert body["result"]["photos"][0]["reused"] is False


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


def test_missing_api_settings_becomes_manual_input(live_client):
    from app.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, openai_api_key=None, openai_model=None
    )
    body = _post(live_client, demo_data.review_request()).json()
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
        output_model=ReviewSummaryAnalysis,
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
