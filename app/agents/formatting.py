"""사람이 읽는 문장을 만드는 결정적 헬퍼. Mock과 LLM 프롬프트에서 같이 쓴다."""

from collections.abc import Iterable

from app.schemas.common import DamageItemInput, DamageQuantity, ObservationInput, ObservationType

OBSERVATION_TYPE_LABELS = {
    ObservationType.INITIAL: "최초 신고",
    ObservationType.FOLLOW_UP: "추가 기록",
    ObservationType.INSPECTION: "현장조사",
}


def josa(word: str, pair: str) -> str:
    """받침에 맞는 조사를 붙인다. pair 예: '이/가', '을/를', '은/는', '과/와', '으로/로'."""
    with_batchim, without = pair.split("/")
    last = word.rstrip()[-1:] if word.strip() else ""
    if not ("가" <= last <= "힣"):
        return f"{word}{with_batchim}({without})"
    batchim = (ord(last) - ord("가")) % 28
    if pair == "으로/로" and batchim == 8:  # ㄹ 받침은 '로'
        return word + without
    return word + (with_batchim if batchim else without)


def area(value: float | None) -> str:
    return f"{value:,.0f}㎡" if value is not None else "미입력"


CIRCLED_NUMBERS = "①②③④⑤⑥⑦⑧⑨⑩"


def item_no_text(item_no: int | None) -> str:
    """신고서와 같은 ①~⑩ 표기."""
    if item_no is None:
        return "항목 미지정"
    return CIRCLED_NUMBERS[item_no - 1] if 1 <= item_no <= len(CIRCLED_NUMBERS) else f"({item_no})"


def item_label(item: DamageItemInput) -> str:
    return f"{item_no_text(item.item_no)} {item.facility_name or '시설명 미상'}"


def quantity(q: DamageQuantity | None) -> str:
    """피해물량을 신고서에 적은 단위 그대로 쓴다. 단위를 바꾸거나 환산하지 않는다."""
    if q is None or q.value is None:
        return "미입력"
    number = f"{q.value:,.0f}" if float(q.value).is_integer() else f"{q.value:,g}"
    return f"{number}{q.unit or '(단위 미상)'}"


def same_unit(a: DamageQuantity | None, b: DamageQuantity | None) -> bool:
    """두 값이 같은 단위로 적혀 비교할 수 있는지. 단위가 없으면 비교하지 않는다."""
    if a is None or b is None or a.value is None or b.value is None:
        return False
    if not a.unit or not b.unit:
        return False
    return a.unit.strip() == b.unit.strip()


def symptoms_text(obs: ObservationInput) -> str:
    """LLM 입력용. 증상을 고르지 않은 것을 '증상 없음'으로 읽지 않도록 구분해 적는다."""
    return ", ".join(obs.symptoms) if obs.symptoms else "선택 안 함"


def sort_observations(observations: Iterable[ObservationInput]) -> list[ObservationInput]:
    """관찰 날짜순으로 정렬한다. 날짜가 없는 관찰은 뒤로 보낸다."""
    return sorted(observations, key=lambda o: (o.observed_at is None, o.observed_at))


def observation_line(obs: ObservationInput) -> str:
    when = obs.observed_at.strftime("%m/%d") if obs.observed_at else "날짜 미상"
    parts = [obs.description or ", ".join(obs.symptoms) or "내용 없음"]
    parts.append(f"사진 {len(obs.evidences)}장")
    for est in obs.item_estimates:
        parts.append(f"{item_no_text(est.item_no)} 신고인 추정 {quantity(est.reported_quantity)}")
    return f"{when} {OBSERVATION_TYPE_LABELS[obs.observation_type]}: {', '.join(parts)}"


def timeline_summary(observations: Iterable[ObservationInput]) -> str:
    return " → ".join(observation_line(o) for o in sort_observations(observations))
