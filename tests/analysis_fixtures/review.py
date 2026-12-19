"""Report Review 고정 분석값. 사진의 촬영 대상(subject)과 note 만 보고 시연용 분석을 만든다.

요청의 evidence_id 를 그대로 쓰므로 Backend가 근거 연결을 실제처럼 확인할 수 있다.
note 에 "흔들" 이 있으면 초점이 나쁜 사진으로 본다(다시 찍기 예시용).
"""

from app.agents.formatting import item_label, josa, quantity
from app.schemas.common import (
    Certainty,
    DisasterType,
    EvidenceInput,
    PhotoAnalysis,
    PhotoAnalysisDraft,
    PhotoFinding,
    PhotoStatus,
    PhotoSubject,
    Quality,
    ReportInput,
    ReviewItem,
    SubjectMatch,
)
from app.schemas.review import (
    Consistency,
    ConsistencyStatus,
    MissingEvidence,
    ReviewRequest,
    ReviewSummaryAnalysis,
)

# 재해 유형 코드는 Backend가 보낸 문자열이다. 목록 밖 코드는 FALLBACK_PHENOMENA 로 처리한다.
INITIAL_PHENOMENA: dict[str, list[tuple[str, str]]] = {
    DisasterType.HAIL: [
        ("과피 상처", "과실 표면에 우박 충격으로 보이는 상처가 보입니다."),
        ("과실 파손", "일부 과실이 갈라지거나 깨진 모습이 보입니다."),
    ],
    DisasterType.FLOODING: [
        ("물 고인 흔적", "농지에 물이 고인 흔적이 보입니다."),
        ("작물 쓰러짐", "작물이 쓰러진 모습이 보입니다."),
    ],
    DisasterType.COLD_DAMAGE: [("잎 변색", "잎이 갈색으로 변한 모습이 보입니다.")],
    DisasterType.STRONG_WIND: [
        ("가지 파손", "가지가 부러진 모습이 보입니다."),
        ("낙과", "바닥에 떨어진 과실이 보입니다."),
    ],
    DisasterType.HEAVY_RAIN: [("과습", "토양이 과습한 모습이 보입니다.")],
}
FALLBACK_PHENOMENA = [("피해 의심 증상", "작물 표면에 손상으로 보이는 부분이 보입니다.")]


def phenomena_of(report: ReportInput) -> list[tuple[str, str]]:
    return INITIAL_PHENOMENA.get(report.disaster_type, FALLBACK_PHENOMENA)


def mock_photo_analysis(report: ReportInput, e: EvidenceInput) -> PhotoAnalysisDraft:
    blurry = "흔들" in (e.note or "")
    if e.subject in (PhotoSubject.CLOSE_UP, PhotoSubject.DAMAGE_ZONE):
        seen = phenomena_of(report)
    elif e.subject == PhotoSubject.WHOLE_TREE:
        seen = phenomena_of(report)[:1]
    else:
        seen = []
    return PhotoAnalysisDraft(
        subject_match=SubjectMatch.MATCH
        if e.subject != PhotoSubject.UNKNOWN
        else SubjectMatch.UNKNOWN,
        crop_identifiable=Quality.GOOD,
        focus=Quality.POOR if blurry else Quality.GOOD,
        brightness=Quality.GOOD,
        coverage=Quality.GOOD,
        findings=[
            PhotoFinding(phenomenon=name, description=desc, certainty=Certainty.OBSERVED)
            for name, desc in seen
        ],
        message="휴대폰을 두 손으로 잡고 초점을 맞춘 뒤 다시 찍어 주세요." if blurry else None,
    )


def mock_review_summary(
    req: ReviewRequest, photos: dict[str, PhotoAnalysis], missing: list[MissingEvidence]
) -> ReviewSummaryAnalysis:
    suitable = [i for i, p in photos.items() if p.status == PhotoStatus.SUITABLE]
    seen = [f.phenomenon for p in photos.values() for f in p.findings]
    if suitable:
        consistency = Consistency(
            status=ConsistencyStatus.CONSISTENT,
            explanation="신고 설명과 사진에서 보이는 현상이 일치합니다.",
            evidence_ids=suitable,
        )
    else:
        consistency = Consistency(
            status=ConsistencyStatus.UNCLEAR,
            explanation="분석에 쓸 수 있는 사진이 없어 신고 내용과 비교할 수 없습니다.",
        )

    if not seen:
        message = "사진에서 피해 현상을 확인하지 못했습니다. 안내에 따라 사진을 촬영해 주세요."
    elif missing:
        names = [m.label.removesuffix(" 사진") for m in missing]
        targets = "".join(josa(n, "과/와") + " " for n in names[:-1]) + names[-1]
        message = (
            f"{josa(seen[0], '이/가')} 사진에서 보입니다. "
            f"안전한 경우 {josa(targets, '을/를')} 추가로 촬영해 주세요."
        )
    else:
        message = f"{josa(seen[0], '이/가')} 사진에서 보입니다. 신고를 제출해 주세요."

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
    return ReviewSummaryAnalysis(
        consistency=consistency, farmer_message=message, review_items=review_items
    )
