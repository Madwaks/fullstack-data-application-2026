import os
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import Depends, Request

COOKIE_TOKEN = "access_token"
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "true").lower() == "true"


def get_token(request: Request) -> str | None:
    return request.cookies.get(COOKIE_TOKEN)


Token = Annotated[str | None, Depends(get_token)]


def local_path(target: str | None) -> str:
    """Allow local page paths, including encoded input, never an external authority."""
    if not target:
        return "/items"
    decoded = target
    for _ in range(4):
        decoded_next = unquote(decoded)
        if decoded_next == decoded:
            break
        decoded = decoded_next
    if (not decoded.startswith("/") or decoded.startswith("//")
            or "\\" in decoded or "%" in decoded
            or any(ord(char) <= 32 or ord(char) == 127 for char in decoded)):
        return "/items"
    parts = urlsplit(decoded)
    if parts.scheme or parts.netloc:
        return "/items"
    return decoded
