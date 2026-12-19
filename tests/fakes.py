"""테스트용 가짜 LLM. 실제 OpenAI를 부르지 않는다."""


class FakeLLM:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    async def structured(self, *, content, **kwargs):
        self.calls.append(content)
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result
