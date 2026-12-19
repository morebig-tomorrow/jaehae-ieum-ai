"""/ai/document(조사대장)를 실제 OpenAI로 한 번 실행해 본다. (실제 API 호출, 소액 과금)

.env 의 OPENAI_API_KEY, OPENAI_MODEL 을 쓴다. LLM_LOG_DIR 을 지정하면 호출 기록이
JSONL로 남는다. 사진은 보내지 않고, 시연 사례의 12/13 현장조사 결과를 쓴다.

    uv run python -m scripts.document_live_check
"""

import asyncio
import logging
import time

from app import demo_data
from app.agents import document
from app.agents.base import execute
from app.config import Settings


async def main() -> None:
    settings = Settings()
    req = demo_data.inspection_request()

    print(f"model={settings.openai_model} effort={settings.openai_reasoning_effort}")
    started = time.perf_counter()
    response = await execute(
        req.report.report_id,
        lambda: document.run(req, settings),
        agent="document",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    print(f"elapsed={time.perf_counter() - started:.1f}s")
    print(response.model_dump_json(indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
