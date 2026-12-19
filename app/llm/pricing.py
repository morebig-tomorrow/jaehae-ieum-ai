"""모델별 100만 토큰당 단가(USD)로 LLM 호출의 예상 비용을 계산한다.

OpenAI 가격표의 표준 단가를 옮긴 값이다 (2026-12-19 확인). 272K 입력 토큰을 넘는
장문 단가는 반영하지 않는다. 실제 청구 금액은 OpenAI 사용량 화면이 기준이다.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    input: float
    cached_input: float
    cache_write: float
    output: float


PRICES: dict[str, Price] = {
    "gpt-6.2-sol": Price(input=2.00, cached_input=0.10, cache_write=2.50, output=10.00),
}


def find_price(model: str | None) -> Price | None:
    """정확한 이름이 없으면 날짜가 붙은 스냅샷 이름(gpt-6.2-sol-...)을 앞부분으로 찾는다."""
    if not model:
        return None
    if model in PRICES:
        return PRICES[model]
    return next((p for name, p in PRICES.items() if model.startswith(f"{name}-")), None)


def estimate_cost_usd(
    model: str | None,
    *,
    input_tokens: int,
    cached_tokens: int = 0,
    cache_write_tokens: int = 0,
    output_tokens: int,
) -> float | None:
    """표에 없는 모델이면 None. 추론 토큰은 출력 토큰에 포함되어 있다."""
    price = find_price(model)
    if price is None:
        return None
    uncached = max(input_tokens - cached_tokens - cache_write_tokens, 0)
    total = (
        uncached * price.input
        + cached_tokens * price.cached_input
        + cache_write_tokens * price.cache_write
        + output_tokens * price.output
    )
    return round(total / 1_000_000, 6)
