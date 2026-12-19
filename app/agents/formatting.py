"""사람이 읽는 문장을 만드는 결정적 헬퍼. Mock과 LLM 프롬프트에서 같이 쓴다."""

from collections.abc import Iterable

from app.schemas.common import ObservationInput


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


def sort_observations(observations: Iterable[ObservationInput]) -> list[ObservationInput]:
    """관찰 날짜순으로 정렬한다. 날짜가 없는 관찰은 뒤로 보낸다."""
    return sorted(observations, key=lambda o: (o.observed_at is None, o.observed_at))
