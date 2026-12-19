import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


@pytest.fixture
def client():
    """Mock 모드로 고정한 테스트 클라이언트 (.env 설정의 영향을 받지 않는다)."""
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, ai_mode="mock")
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


LIVE_SETTINGS = Settings(
    _env_file=None, ai_mode="live", openai_api_key="test-key", openai_model="test-model"
)


@pytest.fixture
def live_client():
    """live 모드 테스트 클라이언트. 실제 OpenAI 호출은 각 테스트에서 가짜로 바꾼다."""
    app.dependency_overrides[get_settings] = lambda: LIVE_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
