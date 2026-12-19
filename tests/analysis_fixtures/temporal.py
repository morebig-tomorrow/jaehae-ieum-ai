"""Temporal Evidence Mock. 촬영 대상과 신고인이 고른 증상으로 시연용 비교 결과를 만든다."""

from app.agents.formatting import josa
from tests.analysis_fixtures.review import FALLBACK_PHENOMENA, INITIAL_PHENOMENA
from app.schemas.common import Certainty, Finding, FindingSource, PhotoSubject, ReviewItem
from app.schemas.temporal import (
    ChangeType,
    Comparability,
    ComparisonRow,
    TemporalAnalysis,
    TemporalRequest,
)

# 사진으로 관찰 가능한 증상 (그 외는 신고인 신고로 취급)
PHOTO_VISIBLE_SYMPTOMS = {"변색", "부패", "부패 의심", "무름", "곰팡이", "잎 변색"}


def mock_temporal(req: TemporalRequest) -> TemporalAnalysis:
    prev_evidences = [e for obs in req.previous_observations for e in obs.evidences]
    cur = req.current_observation
    prev_ids = [e.evidence_id for e in prev_evidences]
    cur_ids = [e.evidence_id for e in cur.evidences]

    prev_subjects = {e.subject for e in prev_evidences} - {PhotoSubject.UNKNOWN}
    cur_subjects = {e.subject for e in cur.evidences} - {PhotoSubject.UNKNOWN}
    shared = prev_subjects & cur_subjects
    if prev_ids and cur_ids and shared:
        comparability = Comparability.SAME
        reason = "이전과 같은 촬영 대상(농지 전경 등)이 포함되어 같은 구역으로 비교할 수 있습니다."
    elif prev_ids and cur_ids:
        comparability = Comparability.DIFFERENT
        reason = "이전 사진과 촬영 대상이 달라 같은 구역인지 확인할 수 없습니다."
    else:
        comparability = Comparability.UNKNOWN
        reason = "비교할 사진이 부족합니다."

    base_name = INITIAL_PHENOMENA.get(req.report.disaster_type, FALLBACK_PHENOMENA)[0][0]
    persistent: list[Finding] = []
    rows: list[ComparisonRow] = []
    if prev_ids and cur_ids:
        persistent.append(
            Finding(
                phenomenon=base_name,
                description=f"이전과 동일하게 {josa(base_name, '이/가')} 관찰됩니다.",
                certainty=Certainty.OBSERVED,
                source=FindingSource.AI_PHOTO,
                evidence_ids=prev_ids[:1] + cur_ids[:1],
            )
        )
        rows.append(
            ComparisonRow(
                item=base_name,
                before="관찰됨",
                after="관찰됨",
                change=ChangeType.PERSISTENT,
                evidence_ids=prev_ids[:1] + cur_ids[:1],
            )
        )

    new: list[Finding] = []
    for symptom in cur.symptoms:
        if symptom in PHOTO_VISIBLE_SYMPTOMS and cur_ids:
            new.append(
                Finding(
                    phenomenon=symptom,
                    description=f"추가 사진에서 {symptom} 증상이 새롭게 관찰됩니다.",
                    certainty=Certainty.SUSPECTED,
                    source=FindingSource.AI_PHOTO,
                    evidence_ids=cur_ids,
                )
            )
            rows.append(
                ComparisonRow(
                    item=symptom,
                    before="확인되지 않음",
                    after="새롭게 관찰됨",
                    change=ChangeType.NEW,
                    evidence_ids=cur_ids,
                )
            )
        else:
            new.append(
                Finding(
                    phenomenon=symptom,
                    description=(
                        f"신고인이 {josa(symptom, '을/를')} 추가로 신고했습니다. "
                        "사진으로 범위는 확인되지 않습니다."
                    ),
                    certainty=Certainty.SUSPECTED,
                    source=FindingSource.FARMER_REPORT,
                )
            )
            rows.append(
                ComparisonRow(
                    item=symptom,
                    before="신고 없음",
                    after="신고인이 추가 신고",
                    change=ChangeType.FARMER_REPORTED,
                )
            )

    rows.append(
        ComparisonRow(
            item="증거자료",
            before=f"사진 {len(prev_ids)}장",
            after=f"추가 사진 {len(cur_ids)}장",
            change=ChangeType.NEW if cur_ids else ChangeType.NOT_OBSERVED,
            evidence_ids=cur_ids,
        )
    )

    uncertainty = []
    if any(f.source == FindingSource.AI_PHOTO for f in new):
        uncertainty.append("부패 의심 등은 사진상 색 변화로 추정한 것으로 현장 확인이 필요합니다.")
    if comparability != Comparability.SAME:
        uncertainty.append(reason)
    uncertainty.append("이전 사진과 같은 과실을 촬영했는지는 확인되지 않습니다.")

    review_items = [
        ReviewItem(
            item=f"{f.phenomenon} 현장 확인",
            reason="사진 추정" if f.source == FindingSource.AI_PHOTO else "신고인 신고 내용",
            evidence_ids=f.evidence_ids,
        )
        for f in new
    ]

    return TemporalAnalysis(
        new_observations=new,
        persistent_observations=persistent,
        comparison=rows,
        comparability=comparability,
        comparability_reason=reason,
        uncertainty=uncertainty,
        review_items=review_items,
        supplement_recommended=bool(new),
        supplement_reason="최초 신고 이후 새로운 피해 현상이 기록되었습니다." if new else None,
    )
