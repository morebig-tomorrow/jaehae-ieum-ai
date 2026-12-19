"""Report Review: 사진별 적합 판정·피해 현상(1단계)과 신고 단위 검토(2단계).

1단계는 app.agents.photo_analysis 가 사진마다 한다. 2단계는 사진 없이 글만 LLM에 보낸다.
갖춰진·부족한 증거, 촬영 안내, 피해 현상 목록, next_action 은 코드가 정한다.
"""

from datetime import datetime

from app.agents import photo_analysis
from app.agents.base import keep_known_refs
from app.agents.formatting import item_label, symptoms_text
from app.agents.prompt_text import damage_item_lines, disaster_lines
from app.config import Settings
from app.llm.client import get_llm_client
from app.prompts.review import INSTRUCTIONS, VERSION
from app.schemas.common import (
    PHOTO_SUBJECT_LABELS,
    EvidenceInput,
    Finding,
    FindingSource,
    NextAction,
    PhotoAnalysis,
    PhotoStatus,
    PhotoSubject,
)
from app.schemas.review import (
    Guidance,
    MissingEvidence,
    ReviewRequest,
    ReviewResult,
    ReviewSummaryAnalysis,
    SatisfiedEvidence,
)

# 촬영 대상별 라벨, 없을 때 이유, 촬영 방법 (고정 문구)
EVIDENCE_RULES: dict[PhotoSubject, tuple[str, str, str]] = {
    PhotoSubject.CLOSE_UP: (
        "피해 부위 근접 사진",
        "피해 현상을 확인할 근접 사진이 없습니다.",
        "흔적이 보이는 잎, 열매 또는 파손 부위를 가까이에서 초점을 맞춰 촬영해 주세요.",
    ),
    PhotoSubject.WHOLE_TREE: (
        "나무 전체 사진",
        "나무나 시설 한 곳에서 피해가 어느 정도 퍼졌는지 확인할 사진이 없습니다.",
        "한 걸음 물러나 나무나 시설의 전체 모습이 한 화면에 들어오게 촬영해 주세요.",
    ),
    PhotoSubject.FIELD_OVERVIEW: (
        "농지 전경 사진",
        "농지 전체에서 피해 범위를 확인할 사진이 없습니다.",
        "안전한 위치에서 밭의 경계와 전체 모습이 보이게 넓게 촬영해 주세요.",
    ),
    PhotoSubject.DAMAGE_ZONE: (
        "피해 구역 사진",
        "피해가 있는 구역과 주변을 함께 확인할 사진이 없습니다.",
        "피해가 있는 구역과 바로 주변이 함께 나오게 촬영해 주세요.",
    ),
}


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else "미상"


def evidence_groups(req: ReviewRequest) -> list[tuple[int | None, str, list[EvidenceInput]]]:
    """피해 항목별 사진 묶음. (항목 번호, 라벨 앞말, 사진)

    항목이 없으면 신고 전체 하나, 하나면 모든 사진을 그 항목 것으로 본다.
    여러 개면 damage_item_no 로 나눈다.
    """
    items = req.report.damage_items
    evidences = req.observation.evidences
    if not items:
        return [(None, "", evidences)]
    if len(items) == 1:
        return [(items[0].item_no, "", evidences)]
    return [
        (
            item.item_no,
            f"{item_label(item)} ",
            [e for e in evidences if e.damage_item_no == item.item_no],
        )
        for item in items
    ]


def item_no_of(req: ReviewRequest, e: EvidenceInput) -> int | None:
    """사진이 속한 피해 항목 번호. 항목이 하나면 그 항목, 모르는 번호면 null."""
    items = req.report.damage_items
    if len(items) == 1:
        return items[0].item_no
    return e.damage_item_no if e.damage_item_no in {i.item_no for i in items} else None


def evidence_coverage(
    req: ReviewRequest, photos: dict[str, PhotoAnalysis]
) -> tuple[list[SatisfiedEvidence], list[MissingEvidence], list[Guidance]]:
    """피해 항목마다 필요한 촬영 대상이 적합한 사진으로 갖춰졌는지.

    다시 찍을 사진만 있는 대상은 부족한 증거에 넣지 않는다(다시 찍기 안내와 겹친다).
    """
    satisfied, missing, guidance = [], [], []
    for item_no, prefix, group in evidence_groups(req):
        for subject in req.subjects_required():
            label, reason, how_to = EVIDENCE_RULES[subject]
            shots = [e for e in group if e.subject == subject]
            ok = [
                e.evidence_id for e in shots if photos[e.evidence_id].status == PhotoStatus.SUITABLE
            ]
            if ok:
                satisfied.append(
                    SatisfiedEvidence(
                        type=subject, label=prefix + label, evidence_ids=ok, damage_item_no=item_no
                    )
                )
            elif not shots:
                missing.append(
                    MissingEvidence(
                        type=subject, label=prefix + label, reason=reason, damage_item_no=item_no
                    )
                )
                guidance.append(
                    Guidance(target=subject, instruction=how_to, damage_item_no=item_no)
                )
    return satisfied, missing, guidance


def observed_damage(req: ReviewRequest, photos: dict[str, PhotoAnalysis]) -> list[Finding]:
    """적합한 사진의 현상을 모은다. 근거는 그 사진 하나, 항목 번호는 그 사진의 항목."""
    found = []
    for e in req.observation.evidences:
        p = photos[e.evidence_id]
        if p.status != PhotoStatus.SUITABLE:
            continue
        found += [
            Finding(
                phenomenon=f.phenomenon,
                description=f.description,
                certainty=f.certainty,
                source=FindingSource.AI_PHOTO,
                evidence_ids=[e.evidence_id],
                damage_item_no=item_no_of(req, e),
            )
            for f in p.findings
        ]
    return found


def report_text(req: ReviewRequest) -> str:
    """신고 내용. 개인정보는 계약에서부터 받지 않는다."""
    r, obs = req.report, req.observation
    lines = [
        "## 신고 내용",
        *disaster_lines(r),
        f"- 재해 발생일: {r.disaster_occurred_at or '미상'}",
        f"- 신고일: {_date(r.reported_at)}",
        f"- 관찰일(이번 사진을 올린 날): {_date(obs.observed_at)}",
        f"- 지역: {r.region or '미상'}",
        *damage_item_lines(r),
        f"- 신고인 설명: {obs.description or '없음'}",
        f"- 신고인이 고른 증상: {symptoms_text(obs)}",
    ]
    return "\n".join(lines)


def photos_text(
    req: ReviewRequest, photos: dict[str, PhotoAnalysis], missing: list[MissingEvidence]
) -> str:
    lines = [f"## 사진 분석 결과 ({len(photos)}장)"]
    for e in req.observation.evidences:
        p = photos[e.evidence_id]
        item_no = item_no_of(req, e)
        item = f"피해 항목 {item_no}번" if item_no else "피해 항목 미지정"
        head = f"- [evidence_id: {e.evidence_id}] {item}, {PHOTO_SUBJECT_LABELS[e.subject]}"
        if p.status == PhotoStatus.RETAKE:
            lines.append(f"{head}: 다시 촬영 필요({', '.join(p.issues)}), 근거로 쓰지 않음")
            continue
        seen = "; ".join(f"{f.phenomenon}({f.certainty}): {f.description}" for f in p.findings)
        lines.append(f"{head}: {seen or '보이는 피해 현상 없음'}")
    lines.append("## 부족한 사진 (코드가 정함, 신고인에게 따로 안내됨)")
    lines += [f"- {m.label}" for m in missing] or ["- 없음"]
    return "\n".join(lines)


async def _summarize_live(
    req: ReviewRequest,
    photos: dict[str, PhotoAnalysis],
    missing: list[MissingEvidence],
    settings: Settings,
) -> ReviewSummaryAnalysis:
    content = [
        {"type": "input_text", "text": report_text(req)},
        {"type": "input_text", "text": photos_text(req, photos, missing)},
        {"type": "input_text", "text": "위 신고와 사진 분석 결과를 기준에 맞게 검토하세요."},
    ]
    return await get_llm_client(settings).structured(
        agent="review",
        report_id=req.report.report_id,
        prompt_version=VERSION,
        instructions=INSTRUCTIONS,
        content=content,
        output_model=ReviewSummaryAnalysis,
    )


def next_action_of(result: ReviewResult) -> NextAction:
    if any(p.status == PhotoStatus.RETAKE for p in result.photos):
        return NextAction.RETAKE_PHOTOS
    if result.missing_evidence:
        return NextAction.REQUEST_MORE_EVIDENCE
    return NextAction.READY_TO_SUBMIT


async def run(req: ReviewRequest, settings: Settings) -> tuple[ReviewResult, NextAction]:
    evidences = req.observation.evidences
    photo_list = await photo_analysis.analyze_photos(req.report, evidences, settings)
    photos = {p.evidence_id: p for p in photo_list}
    satisfied, missing, guidance = evidence_coverage(req, photos)

    summary = await _summarize_live(req, photos, missing, settings)
    suitable = [p.evidence_id for p in photo_list if p.status == PhotoStatus.SUITABLE]
    summary = keep_known_refs(summary, suitable, [i.item_no for i in req.report.damage_items])

    result = ReviewResult(
        photos=photo_list,
        observed_damage=observed_damage(req, photos),
        consistency=summary.consistency,
        satisfied_evidence=satisfied,
        missing_evidence=missing,
        guidance=guidance,
        farmer_message=summary.farmer_message,
        review_items=summary.review_items[:3],
    )
    return result, next_action_of(result)
