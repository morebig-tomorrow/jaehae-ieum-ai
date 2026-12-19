"""/ai/fruit-count 를 실제 OpenAI로 실행해 개수와 소요 시간을 본다. (실제 API 호출, 소액 과금)

.env 의 OPENAI_API_KEY, OPENAI_MODEL 을 쓴다. LLM_LOG_DIR 을 지정하면 호출 기록이 JSONL로 남는다.
FRONT·BACK·GROUND 에 사진 경로를 주면 시연 요청의 사진을 그 파일로 바꿔 보낸다.
주지 않은 사진은 자리 표시용 8x8 사진이 간다(다시 찍기로 나온다).

    uv run python -m scripts.fruit_count_live_check FRONT=a.jpg BACK=b.jpg GROUND=c.jpg
"""

import asyncio
import base64
import logging
import mimetypes
import sys
import time
from pathlib import Path

from app import demo_data
from app.agents import fruit_count
from app.agents.base import execute
from app.config import Settings


def _data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


async def main(args: list[str]) -> None:
    files = dict(a.split("=", 1) for a in args if "=" in a)
    req = demo_data.fruit_count_request()
    for p in req.photos:
        key = p.side.value if p.side else "GROUND"
        if key in files:
            p.image_url = _data_url(Path(files[key]))

    settings = Settings()
    started = time.perf_counter()
    response = await execute(
        req.report_id,
        lambda: fruit_count.run(req, settings),
        agent="fruit-count",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    print(f"\nelapsed={time.perf_counter() - started:.1f}s success={response.success}")
    print(f"next_action={response.next_action}")
    r = response.result
    if r is None:
        print(response.errors)
        return
    for p in r.photos:
        count = p.attached_count if p.fallen_count is None else p.fallen_count
        print(
            f"  {p.evidence_id} {p.target}/{p.side or '-'} {p.status:<8} count={count} "
            f"occlusion={p.occlusion} issues={[str(i) for i in p.issues]} {p.message or ''}"
        )
    print(f"  fallen={r.fallen_count} attached={r.attached_count} rate={r.fallen_rate}")
    for n in r.notes:
        print(f"  - {n}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main(sys.argv[1:]))
