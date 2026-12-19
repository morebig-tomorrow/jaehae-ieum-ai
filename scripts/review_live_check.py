"""/ai/review 를 실제 OpenAI로 실행해 소요 시간을 잰다. (실제 API 호출, 소액 과금)

.env 의 OPENAI_API_KEY, OPENAI_MODEL 을 쓴다. LLM_LOG_DIR 을 지정하면 호출 기록이 JSONL로 남는다.
촬영 대상=사진 경로를 주면 시연 사례의 사진을 그 파일로 바꿔 보낸다. 주지 않으면 자리 표시용
8x8 사진이 간다. --retake 를 붙이면 첫 호출 결과를 photo_analysis 로 넘기고 마지막 사진만
새로 분석하는 두 번째 호출(다시 찍은 경우)도 잰다.

    uv run python -m scripts.review_live_check
    uv run python -m scripts.review_live_check CLOSE_UP=a.jpg WHOLE_TREE=b.jpg FIELD_OVERVIEW=c.jpg
    uv run python -m scripts.review_live_check CLOSE_UP=a.jpg FIELD_OVERVIEW=c.jpg --retake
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
from app.schemas.common import EvidenceInput, PhotoSubject
from app.schemas.review import ReviewRequest


def _data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


async def _run(label: str, req: ReviewRequest, settings: Settings):
    started = time.perf_counter()
    response = await execute(
        req.report.report_id,
        lambda: review.run(req, settings),
        agent="review",
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    print(f"\n[{label}] elapsed={time.perf_counter() - started:.1f}s success={response.success}")
    print(f"next_action={response.next_action}")
    if response.result:
        for p in response.result.photos:
            print(
                f"  {p.evidence_id} {p.subject:<14} {p.status:<8} reused={p.reused} "
                f"issues={[str(i) for i in p.issues]} findings={len(p.findings)} {p.message or ''}"
            )
        print(f"  missing={[str(m.type) for m in response.result.missing_evidence]}")
        print(f"  farmer_message={response.result.farmer_message}")
    else:
        print(response.errors)
    return response


async def main(args: list[str]) -> None:
    retake = "--retake" in args
    pairs = [a.split("=", 1) for a in args if "=" in a]
    settings = Settings()
    req = demo_data.review_request()
    if pairs:
        req.observation.evidences = [
            EvidenceInput(
                evidence_id=f"EV-{n:04d}",
                image_url=_data_url(Path(path)),
                subject=PhotoSubject(subject),
                damage_item_no=1,
            )
            for n, (subject, path) in enumerate(pairs, start=1)
        ]
    print(
        f"model={settings.openai_model} effort={settings.openai_reasoning_effort} "
        f"photos={len(req.observation.evidences)}"
    )
    first = await _run("모든 사진 새로 분석", req, settings)

    if retake and first.result:
        for e, p in zip(req.observation.evidences[:-1], first.result.photos, strict=False):
            e.photo_analysis = p
        await _run("마지막 사진만 새로 분석", req, settings)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main(sys.argv[1:]))
