"""/ai/review 를 실제 OpenAI로 한 번 실행해 본다. (실제 API 호출, 소액 과금)

.env 의 OPENAI_API_KEY, OPENAI_MODEL 을 쓴다. LLM_LOG_DIR 을 지정하면 호출 기록이
JSONL로 남는다. 사진 경로를 주면 시연 사례의 사진을 그 파일로 바꿔 보낸다.
주지 않으면 자리 표시용 8x8 사진이 그대로 간다.

    uv run python -m scripts.review_live_check
    uv run python -m scripts.review_live_check photo1.jpg photo2.jpg
"""

import asyncio
import base64
import logging
import mimetypes
import sys
import time
from pathlib import Path

from app import demo_data
from app.agents import review
from app.agents.base import execute
from app.config import Settings


def _data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


async def main(paths: list[str]) -> None:
    settings = Settings(ai_mode="live")
    req = demo_data.review_request()
    if paths:
        evidences = req.observation.evidences
        for evidence, path in zip(evidences, paths, strict=False):
            evidence.image_url = _data_url(Path(path))
        req.observation.evidences = evidences[: len(paths)]

    print(
        f"model={settings.openai_model} effort={settings.openai_reasoning_effort} "
        f"photos={len(req.observation.evidences)}"
    )
    started = time.perf_counter()
    response = await execute(
        req.report.report_id,
        lambda: review.run(req, settings),
        agent="review",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    print(f"elapsed={time.perf_counter() - started:.1f}s")
    print(response.model_dump_json(indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main(sys.argv[1:]))
