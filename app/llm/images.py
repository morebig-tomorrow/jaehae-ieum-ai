"""증거 사진을 OpenAI Responses API 입력(input_image)으로 바꾼다.

MVP에서 Backend는 사진을 JPEG/PNG data URL로 보낸다. 서명 URL(http(s))도 받을 수 있게 둔다.
EXIF 회전을 보정하고 긴 변을 줄여 다시 JPEG data URL로 만든다.
"""

import asyncio
import base64
import binascii
import io

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.agents.base import AgentError
from app.schemas.common import PHOTO_SUBJECT_LABELS, ErrorCode, EvidenceInput

JPEG_QUALITY = 85


def decode_data_url(url: str) -> bytes:
    header, sep, data = url.partition(",")
    if not sep or ";base64" not in header:
        raise ValueError("base64 data URL이 아닙니다.")
    return base64.b64decode(data, validate=True)


async def load_image_bytes(url: str, client: httpx.AsyncClient) -> bytes:
    if url.startswith("data:"):
        return decode_data_url(url)
    if url.startswith(("http://", "https://")):
        response = await client.get(url, follow_redirects=True)
        response.raise_for_status()
        return response.content
    raise ValueError("지원하지 않는 image_url 형식입니다.")


def to_jpeg_data_url(raw: bytes, max_edge_px: int) -> str:
    with Image.open(io.BytesIO(raw)) as img:
        img = ImageOps.exif_transpose(img)  # 휴대폰 사진 회전 보정
        img = img.convert("RGB")
        img.thumbnail((max_edge_px, max_edge_px))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def evidence_caption(e: EvidenceInput) -> str:
    captured = e.captured_at.isoformat() if e.captured_at else "미상"
    item = f"피해 항목 {e.damage_item_no}번" if e.damage_item_no else "피해 항목 미지정"
    return (
        f"[evidence_id: {e.evidence_id}] {item}, 촬영 대상(신고인 선택): "
        f"{PHOTO_SUBJECT_LABELS[e.subject]}, 촬영 시각: {captured}"
    )


async def load_image(
    url: str | None, evidence_id: str, client: httpx.AsyncClient, max_edge_px: int
) -> str:
    """사진 한 장을 줄인 JPEG data URL로 바꾼다. 못 불러오면 IMAGE_LOAD_FAILED."""
    try:
        if url is None:
            raise ValueError("image_url 이 없습니다.")
        raw = await load_image_bytes(url, client)
        return await asyncio.to_thread(to_jpeg_data_url, raw, max_edge_px)
    except (
        ValueError,
        binascii.Error,
        httpx.HTTPError,
        UnidentifiedImageError,
        OSError,
    ) as exc:
        raise AgentError(
            ErrorCode.IMAGE_LOAD_FAILED, f"사진을 불러오지 못했습니다: {evidence_id}"
        ) from exc


async def evidence_content(
    evidences: list[EvidenceInput], *, max_edge_px: int, timeout_seconds: float
) -> list[dict]:
    """사진마다 [설명 텍스트, 이미지] 쌍을 만든다.

    설명 텍스트의 evidence_id 로 모델이 근거를 인용하게 한다.
    """
    content: list[dict] = []
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for e in evidences:
            image_url = await load_image(e.image_url, e.evidence_id, client, max_edge_px)
            content.append({"type": "input_text", "text": evidence_caption(e)})
            content.append({"type": "input_image", "image_url": image_url, "detail": "high"})
    return content
