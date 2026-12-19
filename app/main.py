import logging
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import Settings, get_settings
from app.schemas.common import AIResponse, ErrorCode, ErrorDetail, NextAction

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="jaehae-ieum-ai",
    description="재해이음 AI Service. 계약: docs/api-contract.md",
    version="0.1.0",
)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """요청 형식 오류도 공통 응답 형식으로 돌려준다 (HTTP 422)."""
    errors = [
        ErrorDetail(
            code=ErrorCode.INVALID_REQUEST,
            message=f"요청 형식이 올바르지 않습니다. ({err.get('msg', '')})",
            field=".".join(str(p) for p in err.get("loc", ()) if p != "body") or None,
        )
        for err in exc.errors()
    ]
    body = exc.body if isinstance(exc.body, dict) else {}
    report = body.get("report") if isinstance(body.get("report"), dict) else {}
    # photo-check 는 report 없이 check_id 를 report_id 로 돌려준다
    report_id = report.get("report_id", body.get("check_id"))
    response = AIResponse[None](
        success=False,
        report_id=report_id if isinstance(report_id, str) else None,
        next_action=NextAction.MANUAL_INPUT,
        errors=errors,
        mode=get_settings().ai_mode,
    )
    return JSONResponse(status_code=422, content=response.model_dump(mode="json"))


@app.get("/health", tags=["system"])
async def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    return {"status": "ok", "ai_mode": settings.ai_mode}
