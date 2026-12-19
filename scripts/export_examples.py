"""시연 사례로 Mock 모드 요청·응답 예시 JSON을 docs/examples/ 에 만든다.

Backend가 서버를 띄우지 않고도 계약을 확인하고 Mock으로 쓸 수 있게 한다.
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

OUT = Path(__file__).resolve().parent.parent / "docs" / "examples"


def _write(name: str, data: dict) -> None:
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(OUT.parent.parent)}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mock = Settings(_env_file=None, ai_mode="mock")
    app.dependency_overrides[get_settings] = lambda: mock
    client = TestClient(app)

    def call(name: str, path: str, model) -> dict:
        request = model.model_dump(mode="json")
        response = client.post(path, json=request).json()
        _write(f"{name}.request", request)
        _write(f"{name}.response", response)
        return response

    call("01_review_initial", "/ai/review", demo_data.review_request())
    review = call("02_review_reinforced", "/ai/review", demo_data.review_request(reinforced=True))
    temporal = call("03_temporal", "/ai/temporal", demo_data.temporal_request())
    temporal_result = TemporalResult.model_validate(temporal["result"])
    call("04_document_supplement", "/ai/document", demo_data.supplement_request(temporal_result))
    review_result = ReviewResult.model_validate(review["result"])
    call("05_plan", "/ai/plan", demo_data.plan_request(review_result, temporal_result))
    call("06_document_inspection", "/ai/document", demo_data.inspection_request())

    # AI 실패 예시: live 모드에서 분석이 준비되지 않았거나 실패한 경우
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, ai_mode="live")
    failed = client.post("/ai/review", json=demo_data.review_request().model_dump(mode="json"))
    _write("98_error_ai_failure.response", failed.json())
    app.dependency_overrides[get_settings] = lambda: mock

    # 요청 형식 오류 예시 (HTTP 422)
    bad = demo_data.review_request().model_dump(mode="json")
    bad["observation"]["observation_type"] = "LATER"
    _write("99_error_invalid_request.response", client.post("/ai/review", json=bad).json())

    app.dependency_overrides.clear()


if __name__ == "__main__":
    main()
