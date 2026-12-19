"""/ai/* 라우터. 엔드포인트는 Agent별로 추가한다."""

from fastapi import APIRouter

router = APIRouter(prefix="/ai", tags=["ai"])
