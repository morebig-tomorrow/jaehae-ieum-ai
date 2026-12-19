"""환경 변수 설정. 이름과 기본값은 .env.example, TECH.md 와 같게 유지한다."""

from functools import lru_cache
from pathlib import Path
from typing import ClassVar, Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.common import AIMode


class Settings(BaseSettings):
    # env_ignore_empty: .env 에 빈 값(OPENAI_MODEL=)으로 둔 항목은 기본값을 쓴다.
    # frozen: 해시 가능하게 만들어 클라이언트 캐시 키로 쓸 수 있게 한다.
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True, frozen=True
    )

    ai_mode: ClassVar[AIMode] = AIMode.LIVE

    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    openai_reasoning_effort: Literal["low", "medium", "high"] | None = None
    llm_max_output_tokens: int = 16000
    llm_timeout_seconds: float = 60
    llm_max_retries: int = 2

    agent_timeout_seconds: float = 90

    photo_analysis_concurrency: int = 4

    image_max_edge_px: int = 2048
    image_fetch_timeout_seconds: float = 10

    llm_log_dir: Path | None = None

    complexity_minutes_low: int = 30
    complexity_minutes_medium: int = 60
    complexity_minutes_high: int = 90


@lru_cache
def get_settings() -> Settings:
    return Settings()
