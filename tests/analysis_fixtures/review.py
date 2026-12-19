"""Report Review Mock. 사진의 촬영 대상(subject)만 보고 시연용 분석을 만든다.

요청의 evidence_id 를 그대로 쓰므로 Backend가 근거 연결을 실제처럼 확인할 수 있다.
"""

from app.agents.formatting import item_label, josa, quantity
from app.schemas.common import (
    Certainty,
    DisasterType,
    EvidenceInput,
    Finding,
    FindingSource,
    PhotoSubject,
    Quality,
    ReviewItem,
)
from app.schemas.review import (
    Consistency,
    ConsistencyStatus,
    EvidenceQualityItem,
    EvidenceType,
    Guidance,
    MissingEvidence,
    ReviewAnalysis,
    ReviewRequest,
    SatisfiedEvidence,
)

# 재해 유형 코드는 Backend가 보낸 문자열이다. 목록 밖 코드는 FALLBACK_PHENOMENA 로 처리한다.
INITIAL_PHENOMENA: dict[str, list[tuple[str, str]]] = {
    DisasterType.HAIL: [
        ("과피 상처", "과실 표면에 우박 충격으로 보이는 상처가 관찰됩니다."),
        ("과실 파손", "일부 과실이 갈라지거나 깨진 모습이 관찰됩니다."),
    ],
    DisasterType.FLOODING: [
        ("물 고인 흔적", "농지에 물이 고인 흔적이 관찰됩니다."),
        ("작물 쓰러짐", "작물이 쓰러진 모습이 관찰됩니다."),
    ],
    DisasterType.COLD_DAMAGE: [("잎 변색", "잎이 갈색으로 변한 모습이 관찰됩니다.")],
    DisasterType.STRONG_WIND: [
        ("가지 파손", "가지가 부러진 모습이 관찰됩니다."),
        ("낙과", "바닥에 떨어진 과실이 관찰됩니다."),
    ],
    DisasterType.HEAVY_RAIN: [("과습", "토양이 과습한 모습이 관찰됩니다.")],
}
FALLBACK_PHENOMENA = [("피해 의심 증상", "작물 표면에 손상으로 보이는 부분이 관찰됩니다.")]

# 뒤늦게 피해가 드러나는 재해 유형 → 재관찰 권장
DELAYED_DAMAGE_TYPES = {
    DisasterType.HAIL,
    DisasterType.COLD_DAMAGE,
    DisasterType.FLOODING,
    DisasterType.HEAVY_RAIN,
}

REQUIRED_EVIDENCE: list[tuple[EvidenceType, str, PhotoSubject, str, str]] = [
    (
        EvidenceType.CLOSE_UP,
        "피해 부위 근접 사진",
        PhotoSubject.CLOSE_UP,
        "피해 현상을 확인할 근접 사진이 없습니다.",
        "상처가 있는 과실이나 잎을 30cm 이내에서 초점을 맞춰 촬영해주세요.",
    ),
    (
        EvidenceType.WHOLE_TREE,
        "나무 전체 사진",
        PhotoSubject.WHOLE_TREE,
        "근접 사진만으로는 나무 한 그루에서 피해가 어느 정도 퍼졌는지 확인하기 어렵습니다.",
        "피해 나무 1~2그루를 2~3m 떨어져 나무 전체가 한 화면에 들어오도록 촬영해주세요.",
    ),
    (
        EvidenceType.FIELD_OVERVIEW,
        "농지 전경 사진",
        PhotoSubject.FIELD_OVERVIEW,
        "농지 전체에서 피해 범위를 확인하기 어렵습니다.",
        "농지 입구나 가장자리에서 피해 구역이 보이도록 농지 전경을 가로로 촬영해주세요.",
    ),
]


def _quality(e: EvidenceInput) -> EvidenceQualityItem:
    if e.subject == PhotoSubject.UNKNOWN:
        return EvidenceQualityItem(
            evidence_id=e.evidence_id,
            crop_identifiable=Quality.UNKNOWN,
            focus=Quality.UNKNOWN,
            brightness=Quality.UNKNOWN,
            coverage=Quality.UNKNOWN,
            overall=Quality.UNKNOWN,
            note="촬영 대상이 지정되지 않아 판단하지 않았습니다.",
        )
    close_up = e.subject == PhotoSubject.CLOSE_UP
    return EvidenceQualityItem(
        evidence_id=e.evidence_id,
        crop_identifiable=Quality.GOOD,
        focus=Quality.GOOD,
        brightness=Quality.GOOD,
        coverage=Quality.POOR if close_up else Quality.GOOD,
        overall=Quality.GOOD,
        note="근접 사진이라 전체 피해 범위는 담기지 않았습니다." if close_up else None,
    )


def _evidence_groups(req: ReviewRequest) -> list[tuple[int | None, str, list[EvidenceInput]]]:
    """피해 항목별 사진 묶음. (항목 번호, 라벨 앞말, 사진)

    항목이 하나면 모든 사진을 그 항목 것으로 본다. 여러 개면 damage_item_no 로 나눈다.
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


def mock_review(req: ReviewRequest) -> ReviewAnalysis:
    evidences = req.observation.evidences
    phenomena = INITIAL_PHENOMENA.get(req.report.disaster_type, FALLBACK_PHENOMENA)

    observed: list[Finding] = []
    satisfied, missing, guidance = [], [], []
    damage_ids: list[str] = []
    for item_no, prefix, group in _evidence_groups(req):
        ids_by_subject: dict[PhotoSubject, list[str]] = {}
        for e in group:
            ids_by_subject.setdefault(e.subject, []).append(e.evidence_id)
        group_damage_ids = ids_by_subject.get(PhotoSubject.CLOSE_UP) or [
            e.evidence_id for e in group
        ]
        damage_ids += group_damage_ids
        if group:
            observed += [
                Finding(
                    phenomenon=name,
                    description=desc,
                    certainty=Certainty.OBSERVED,
                    source=FindingSource.AI_PHOTO,
                    evidence_ids=group_damage_ids,
                    damage_item_no=item_no,
                )
                for name, desc in phenomena
            ]
        for etype, label, subject, reason, how_to in REQUIRED_EVIDENCE:
            ids = ids_by_subject.get(subject, [])
            if ids:
                satisfied.append(
                    SatisfiedEvidence(
                        type=etype, label=prefix + label, evidence_ids=ids, damage_item_no=item_no
                    )
                )
            else:
                missing.append(
                    MissingEvidence(
                        type=etype, label=prefix + label, reason=reason, damage_item_no=item_no
                    )
                )
                guidance.append(
                    Guidance(
                        target=prefix + label.removesuffix(" 사진"),
                        instruction=how_to,
                        damage_item_no=item_no,
                    )
                )

    if evidences:
        consistency = Consistency(
            status=ConsistencyStatus.CONSISTENT,
            explanation="신고 설명과 사진에서 관찰되는 현상이 일치합니다.",
            evidence_ids=damage_ids,
        )
    else:
        consistency = Consistency(
            status=ConsistencyStatus.UNCLEAR,
            explanation="첨부된 사진이 없어 신고 내용과 비교할 수 없습니다.",
        )

    if not evidences:
        message = "첨부된 사진이 없습니다. 안전한 경우 피해 부위와 농지 전경을 촬영해주세요."
    elif missing:
        names = [m.label.removesuffix(" 사진") for m in missing]
        targets = "".join(josa(n, "과/와") + " " for n in names[:-1]) + names[-1]
        message = (
            f"{josa(phenomena[0][0], '이/가')} 사진에서 관찰됩니다. "
            "현재 사진만으로 전체 피해 범위를 확인하기 어렵습니다. "
            f"안전한 경우 {josa(targets, '을/를')} 추가 촬영해주세요. "
            "촬영이 어려우면 사유를 적고 그대로 제출할 수 있습니다."
        )
    else:
        message = "제출하신 사진으로 피해 현상과 범위를 확인할 수 있습니다. 신고를 제출해주세요."

    review_items = [
        ReviewItem(
            item=f"{item_label(item)} 실제 피해물량 측정",
            reason=(
                f"신고인 추정 피해물량({quantity(item.reported_quantity)})은 "
                "사진으로 확인할 수 없습니다."
                if item.reported_quantity and item.reported_quantity.value is not None
                else "신고 피해물량이 없어 현장 측정이 필요합니다."
            ),
            damage_item_no=item.item_no,
        )
        for item in req.report.damage_items
    ] or [
        ReviewItem(
            item="실제 피해물량 측정", reason="신고 피해 항목이 없어 현장 측정이 필요합니다."
        )
    ]
    recheck = req.report.disaster_type in DELAYED_DAMAGE_TYPES
    if recheck:
        review_items.append(
            ReviewItem(
                item="피해 진행 여부 재관찰",
                reason="이 재해 유형은 수일 뒤 부패·낙과 등으로 피해가 드러날 수 있습니다.",
                evidence_ids=damage_ids,
            )
        )

    return ReviewAnalysis(
        observed_damage=observed,
        evidence_quality=[_quality(e) for e in evidences],
        consistency=consistency,
        satisfied_evidence=satisfied,
        missing_evidence=missing,
        guidance=guidance,
        farmer_message=message,
        review_items=review_items,
        recheck_recommended=recheck,
    )
