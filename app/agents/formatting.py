"""사람이 읽는 문장을 만드는 결정적 헬퍼. Mock과 LLM 프롬프트에서 같이 쓴다."""

from collections.abc import Iterable

from app.schemas.common import ObservationInput, ObservationType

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
    if obs.estimated_damage_area_m2 is not None:
        parts.append(f"신고인 추정 {area(obs.estimated_damage_area_m2)}")
    return f"{when} {OBSERVATION_TYPE_LABELS[obs.observation_type]}: {', '.join(parts)}"


def timeline_summary(observations: Iterable[ObservationInput]) -> str:
    return " → ".join(observation_line(o) for o in sort_observations(observations))
