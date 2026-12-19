"""낙과·착과 사진 카운트 (/ai/fruit-count, P1).

대표 나무 한 그루의 사진 세 장(앞면·뒷면·바닥)을 사진마다 따로, 동시에 센다.
MVP 엔진은 멀티모달 LLM이며 칸별 개수만 채운다.
합산, 다시 찍기 판단, 낙과율, 안내 문구는 코드가 정한다.
실제 서비스에서는 _count_live 를 학습한 검출 모델 호출로 바꾸고 counter 를 DETECTION_MODEL 로 둔다.
"""

import asyncio
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.config import Settings
from app.llm.client import get_llm_client
from app.llm.images import load_image
from app.prompts.fruit_count import INSTRUCTIONS, VERSION
from app.schemas.common import NextAction, PhotoIssue, PhotoStatus, Quality, SubjectMatch
from app.schemas.fruit_count import (
    CountDraft,
    Counter,
    CounterEngine,
    CountPhotoInput,
    CountPhotoResult,
    CountTarget,
    FruitCountRequest,
    FruitCountResult,
    Occlusion,
)

TARGET_LABELS = {
    CountTarget.TREE: "나무에 달린 과실(착과)",
    CountTarget.GROUND: "나무 아래 떨어진 과실(낙과)",
}
SIDE_LABELS = {"FRONT": "앞면", "BACK": "뒷면"}

NOTE_SUGGESTION = "사진에 보이는 면만 센 제안값입니다. 조사자 확인 후 반영해 주세요."
NOTE_SIDES = "앞면과 뒷면 사진 경계의 과실은 겹쳐 세거나 빠졌을 수 있습니다."
NOTE_OCCLUSION = "잎 가림이나 과실 겹침이 많은 사진이 있어 실제보다 적게 셌을 수 있습니다."
NOTE_RETAKE = "다시 찍을 사진이 있어 합계를 내지 않았습니다. 해당 사진을 다시 찍어 주세요."


def photo_text(req: FruitCountRequest, p: CountPhotoInput) -> str:
    side = f" {SIDE_LABELS[p.side]}" if p.side else ""
    return "\n".join(
        [
            "## 과실을 셀 사진",
            f"- 촬영 종류: {p.target}{side} — {TARGET_LABELS[p.target]}만 센다",
            f"- 표본: {req.sample.zone_no}구역 대표 {req.sample.tree_no}주",
            f"- 피해시설명: {req.facility_name or '미상'}",
            f"- 생육단계: {req.growth_stage or '미상'}",
        ]
    )


async def _count_live(req: FruitCountRequest, p: CountPhotoInput, settings: Settings) -> CountDraft:
    async with httpx.AsyncClient(timeout=settings.image_fetch_timeout_seconds) as client:
        image = await load_image(p.image_url, p.evidence_id, client, settings.image_max_edge_px)
    content = [
        {"type": "input_text", "text": photo_text(req, p)},
        {"type": "input_image", "image_url": image, "detail": "high"},
        {"type": "input_text", "text": "위 사진의 과실을 기준에 맞게 세세요."},
    ]
    return await get_llm_client(settings).structured(
        agent="fruit-count",
        report_id=req.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=CountDraft,
    )


def issues_of(draft: CountDraft) -> list[PhotoIssue]:
    """다시 찍어야 하는 이유. 규칙은 /ai/review 의 사진 분석과 같다."""
    issues: list[PhotoIssue] = []
    if draft.focus != Quality.GOOD:
        issues.append(PhotoIssue.FOCUS)
    if draft.brightness != Quality.GOOD:
        issues.append(PhotoIssue.BRIGHTNESS)
    if draft.subject_match != SubjectMatch.MATCH:
        issues.append(PhotoIssue.SUBJECT_MISMATCH)
    if draft.coverage == Quality.POOR:
        issues.append(PhotoIssue.COVERAGE)
    return issues


def finalize(p: CountPhotoInput, draft: CountDraft) -> CountPhotoResult:
    issues = issues_of(draft)
    retake = bool(issues)
    count = None if retake else sum(max(0, n) for n in draft.cell_counts)
    return CountPhotoResult(
        evidence_id=p.evidence_id,
        target=p.target,
        side=p.side,
        status=PhotoStatus.RETAKE if retake else PhotoStatus.SUITABLE,
        issues=issues,
        message=draft.message if retake else None,
        fallen_count=count if p.target == CountTarget.GROUND else None,
        attached_count=count if p.target == CountTarget.TREE else None,
        occlusion=draft.occlusion,
    )


def fallen_rate_of(fallen: int | None, attached: int | None) -> float | None:
    if fallen is None or attached is None or fallen + attached == 0:
        return None
    rate = Decimal(fallen * 100) / Decimal(fallen + attached)
    return float(rate.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def notes_of(photos: list[CountPhotoResult], retake: bool) -> list[str]:
    notes = [NOTE_SUGGESTION, NOTE_SIDES]
    if any(p.occlusion == Occlusion.HIGH for p in photos if p.status == PhotoStatus.SUITABLE):
        notes.append(NOTE_OCCLUSION)
    if retake:
        notes.append(NOTE_RETAKE)
    return notes


async def run(req: FruitCountRequest, settings: Settings) -> tuple[FruitCountResult, NextAction]:
    limit = asyncio.Semaphore(settings.photo_analysis_concurrency)

    async def one(p: CountPhotoInput) -> CountPhotoResult:
        async with limit:
            return finalize(p, await _count_live(req, p, settings))

    photos = list(await asyncio.gather(*(one(p) for p in req.photos)))
    retake = any(p.status == PhotoStatus.RETAKE for p in photos)
    fallen = attached = None
    if not retake:
        fallen = sum(p.fallen_count or 0 for p in photos if p.target == CountTarget.GROUND)
        attached = sum(p.attached_count or 0 for p in photos if p.target == CountTarget.TREE)
    result = FruitCountResult(
        sample=req.sample,
        photos=photos,
        fallen_count=fallen,
        attached_count=attached,
        fallen_rate=fallen_rate_of(fallen, attached),
        counter=Counter(engine=CounterEngine.LLM_VISION, version=VERSION),
        notes=notes_of(photos, retake),
    )
    return result, NextAction.RETAKE_PHOTOS if retake else NextAction.CONFIRM_MEASUREMENT
