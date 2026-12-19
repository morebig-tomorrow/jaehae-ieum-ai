"""Agent별 프롬프트. 파일마다 VERSION 과 INSTRUCTIONS 를 둔다."""

import hashlib


def prompt_hash(text: str) -> str:
    """프롬프트 문구의 SHA-256 앞 8자리. 버전을 올리지 않고 문구를 바꾼 경우를 찾는 데 쓴다."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
