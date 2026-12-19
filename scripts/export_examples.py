"""계약 문서에 사용할 요청·응답 JSON 예시를 docs/examples/ 에 만든다.

정상 응답의 내용은 테스트용 고정값을 사용한다.
계약을 바꾸면 다시 실행해 예시를 갱신한다.

    uv run python -m scripts.export_examples
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import demo_data
from app.config import Settings, get_settings
from app.main import app
from app.schemas.review import ReviewResult
from app.schemas.temporal import TemporalResult
from tests.analysis_fixtures.install import use_analysis_fixtures

OUT = Path(__file__).resolve().parent.parent / "docs" / "examples"


def _write(name: str, data: dict) -> None:
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(OUT.parent.parent)}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, openai_api_key=None, openai_model=None
    )
    client = TestClient(app)

    def call(name: str, path: str, model) -> dict:
        request = model.model_dump(mode="json")
        response = client.post(path, json=request).json()
        _write(f"{name}.request", request)
        _write(f"{name}.response", response)
        return response

    with use_analysis_fixtures():
        call("01_review_initial", "/ai/review", demo_data.review_request())
        review = call("02_review_reinforced", "/ai/review", demo_data.review_request(reinforced=True))
        temporal = call("03_temporal", "/ai/temporal", demo_data.temporal_request())
        temporal_result = TemporalResult.model_validate(temporal["result"])
        call("04_document_supplement", "/ai/document", demo_data.supplement_request(temporal_result))
        review_result = ReviewResult.model_validate(review["result"])
        call("05_plan", "/ai/plan", demo_data.plan_request(review_result, temporal_result))
        call("06_document_inspection", "/ai/document", demo_data.inspection_request())

    # AI 실패 예시: 호출 설정이 없는 경우
    failed = client.post("/ai/review", json=demo_data.review_request().model_dump(mode="json"))
    _write("98_error_ai_failure.response", failed.json())

    # 요청 형식 오류 예시 (HTTP 422)
    bad = demo_data.review_request().model_dump(mode="json")
    bad["observation"]["observation_type"] = "LATER"
    _write("99_error_invalid_request.response", client.post("/ai/review", json=bad).json())

    app.dependency_overrides.clear()


if __name__ == "__main__":
    main()
