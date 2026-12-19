"""OpenAI 구조화 출력 클라이언트. 모든 Agent가 공유한다.

Responses API의 parse 로 Pydantic 모델에 맞춘 결과를 받는다.
실패는 AgentError 로 바꿔 공통 응답(success=false, MANUAL_INPUT)으로 이어지게 한다.
사용자에게 보이는 메시지에는 내부 예외 내용을 담지 않는다.
"""

import logging
import time
from functools import lru_cache

import openai
from pydantic import BaseModel, ValidationError

from app.agents.base import AgentError
from app.config import Settings
from app.llm import call_log
from app.llm.call_log import LLMCallRecord
from app.prompts import prompt_hash
from app.schemas.common import ErrorCode

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, settings: Settings):
        if not settings.openai_api_key or not settings.openai_model:
            logger.warning("OPENAI_API_KEY 또는 OPENAI_MODEL 이 비어 있습니다.")
            raise AgentError(ErrorCode.LLM_ERROR, "AI 설정이 완료되지 않았습니다.")
        self.settings = settings
        self._client = openai.AsyncOpenAI(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    async def structured[M: BaseModel](
        self,
        *,
        agent: str,
        report_id: str | None,
        prompt_version: str,
        instructions: str,
        content: list[dict],
        output_model: type[M],
    ) -> M:
        """instructions 와 user content 를 보내고 output_model 형식의 결과를 받는다.

        성공·실패와 관계없이 호출 로그(llm_call)를 남긴다.
        """
        s = self.settings
        record = LLMCallRecord(
            agent=agent,
            report_id=report_id,
            prompt_version=prompt_version,
            prompt_hash=prompt_hash(instructions),
            model=s.openai_model,
            reasoning_effort=s.openai_reasoning_effort,
        )
        parsed: M | None = None
        started = time.perf_counter()
        try:
            response = await self._call(instructions, content, output_model)
            record.latency_ms = round((time.perf_counter() - started) * 1000)
            record.model = response.model or record.model
            record.response_id = response.id
            record.set_usage(record.model, response.usage)
            parsed = _check(response)
            return parsed
        except AgentError as e:
            record.latency_ms = record.latency_ms or round((time.perf_counter() - started) * 1000)
            record.result = e.code
            raise
        except Exception:
            record.latency_ms = record.latency_ms or round((time.perf_counter() - started) * 1000)
            record.result = ErrorCode.INTERNAL_ERROR
            raise
        finally:
            call_log.write(
                record,
                log_dir=s.llm_log_dir,
                content=content,
                output=parsed.model_dump(mode="json") if parsed is not None else None,
            )

    async def _call(self, instructions: str, content: list[dict], output_model: type[BaseModel]):
        s = self.settings
        extra = (
            {"reasoning": {"effort": s.openai_reasoning_effort}}
            if s.openai_reasoning_effort
            else {}
        )
        try:
            return await self._client.responses.parse(
                model=s.openai_model,
                instructions=instructions,
                input=[{"role": "user", "content": content}],
                text_format=output_model,
                max_output_tokens=s.llm_max_output_tokens,
                store=False,
                **extra,
            )
        except openai.APITimeoutError as e:
            raise AgentError(ErrorCode.LLM_TIMEOUT, "AI 응답 시간이 초과되었습니다.") from e
        except openai.ContentFilterFinishReasonError as e:
            raise AgentError(ErrorCode.LLM_REFUSAL, "AI가 요청 처리를 거절했습니다.") from e
        except (openai.LengthFinishReasonError, ValidationError) as e:
            raise AgentError(
                ErrorCode.SCHEMA_VALIDATION_FAILED, "AI 응답 형식이 올바르지 않습니다."
            ) from e
        except openai.APIStatusError as e:
            logger.warning("openai status error %s request_id=%s", e.status_code, e.request_id)
            raise AgentError(
                ErrorCode.LLM_ERROR, f"AI 호출에 실패했습니다. ({e.status_code})"
            ) from e
        except openai.APIConnectionError as e:
            raise AgentError(ErrorCode.LLM_ERROR, "AI 서버에 연결하지 못했습니다.") from e


def _check(response):
    """거절·잘림·스키마 불일치를 확인하고 파싱된 결과를 돌려준다."""
    if response.status == "incomplete":
        reason = response.incomplete_details.reason if response.incomplete_details else None
        if reason == "content_filter":
            raise AgentError(ErrorCode.LLM_REFUSAL, "AI가 요청 처리를 거절했습니다.")
        raise AgentError(ErrorCode.SCHEMA_VALIDATION_FAILED, "AI 응답이 중간에 끊겼습니다.")
    if _has_refusal(response):
        raise AgentError(ErrorCode.LLM_REFUSAL, "AI가 요청 처리를 거절했습니다.")
    if response.output_parsed is None:
        raise AgentError(ErrorCode.SCHEMA_VALIDATION_FAILED, "AI 응답 형식이 올바르지 않습니다.")
    return response.output_parsed


def _has_refusal(response) -> bool:
    return any(
        getattr(part, "type", None) == "refusal"
        for item in response.output
        if getattr(item, "type", None) == "message"
        for part in item.content
    )


@lru_cache(maxsize=4)
def get_llm_client(settings: Settings) -> LLMClient:
    """live 모드에서만 부른다. 같은 설정이면 같은 클라이언트(연결 풀)를 다시 쓴다."""
    return LLMClient(settings)
