"""테스트용 가짜 LLM. 실제 OpenAI를 부르지 않는다."""


class FakeLLM:
    """result 가 함수면 호출마다 result(kwargs, content) 로 결과를 만든다(여러 단계 Agent용)."""

    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls, self.requests = result, error, [], []

    async def structured(self, *, content, **kwargs):
        self.calls.append(content)
        self.requests.append((kwargs, content))
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result(kwargs, content) if callable(self.result) else self.result
