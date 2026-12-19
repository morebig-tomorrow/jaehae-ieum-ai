"""/ai/photo-check 를 실제 OpenAI로 실행해 소요 시간을 잰다. (실제 API 호출, 소액 과금)

.env 의 OPENAI_API_KEY, OPENAI_MODEL 을 쓴다. LLM_LOG_DIR 을 지정하면 토큰 수가 JSONL로 남는다.
촬영 대상과 사진 경로를 짝지어 준다. --compare-review 를 붙이면 첫 사진 한 장으로
지금 Backend checkPhoto 처럼 /ai/review 를 불러 시간을 비교한다.

    uv run python -m scripts.photo_check_live_check CLOSE_UP a.jpg FIELD_OVERVIEW b.jpg
    uv run python -m scripts.photo_check_live_check CLOSE_UP a.jpg --compare-review
"""

import asyncio
import base64
import logging
import mimetypes
import sys
import time
from pathlib import Path

from app import demo_data
from app.agents import photo_check, review
from app.agents.base import execute
from app.config import Settings
from app.schemas.common import ObservationInput, ObservationType, PhotoSubject, ReportInput
from app.schemas.review import ReviewRequest


def _data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


async def _timed(name: str, report_id: str, run, settings: Settings):
    started = time.perf_counter()
    response = await execute(
        report_id,
        run,
        agent=name,
        timeout_seconds=settings.agent_timeout_seconds,
        mode=settings.ai_mode,
    )
    return response, time.perf_counter() - started


async def main(args: list[str]) -> None:
    compare = "--compare-review" in args
    args = [a for a in args if a != "--compare-review"]
    pairs = list(zip(args[::2], args[1::2], strict=True))
    settings = Settings()
    print(f"model={settings.openai_model} effort={settings.openai_reasoning_effort}")

    for subject, path in pairs:
        req = demo_data.photo_check_request(PhotoSubject(subject))
        req.image_url = _data_url(Path(path))
        res, sec = await _timed(
            "photo-check", req.check_id, lambda r=req: photo_check.run(r, settings), settings
        )
        r = res.result
        summary = (
            f"{r.status} issues={[str(i) for i in r.issues]} match={r.subject_match} "
            f"focus={r.focus} bright={r.brightness} cover={r.coverage} | {r.message}"
            if r
            else f"FAILED {res.errors[0].code}"
        )
        print(f"photo-check {subject:<14} {Path(path).name:<24} {sec:5.1f}s  {summary}")

    if compare and pairs:
        subject, path = pairs[0]
        # Backend checkPhoto 와 같은 모양: 재해 정보만 있는 신고서 + 사진 한 장
        req = ReviewRequest(
            report=ReportInput(
                report_id="PHOTO-CHECK-REVIEW",
                disaster_type=demo_data.report().disaster_type,
                disaster_name=demo_data.report().disaster_name,
            ),
            observation=ObservationInput(
                observation_id="PHOTO-CHECK-REVIEW",
                observation_type=ObservationType.INITIAL,
                evidences=[
                    demo_data.initial_observation()
                    .evidences[0]
                    .model_copy(update={"image_url": _data_url(Path(path)), "subject": subject})
                ],
            ),
        )
        res, sec = await _timed(
            "review", req.report.report_id, lambda: review.run(req, settings), settings
        )
        name = Path(path).name
        print(f"review(지금 방식) {subject:<10} {name:<24} {sec:5.1f}s  success={res.success}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main(sys.argv[1:]))
