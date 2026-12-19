import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from tests.analysis_fixtures.install import use_analysis_fixtures


@pytest.fixture
def client():
    """고정 분석 결과를 사용하는 테스트 클라이언트."""
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
    with use_analysis_fixtures(), TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


LIVE_SETTINGS = Settings(
    _env_file=None, openai_api_key="test-key", openai_model="test-model"
)


@pytest.fixture
def live_client():
    """live 모드 테스트 클라이언트. 실제 OpenAI 호출은 각 테스트에서 가짜로 바꾼다."""
    app.dependency_overrides[get_settings] = lambda: LIVE_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
