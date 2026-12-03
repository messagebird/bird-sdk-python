"""Shared helpers for resources that download files."""

from __future__ import annotations

import re
from urllib.parse import unquote

_EXTENDED_FILENAME = re.compile(r"filename\*\s*=\s*UTF-8''([^;]+)", re.IGNORECASE)
_PLAIN_FILENAME = re.compile(r'filename\s*=\s*(?:"([^"]*)"|([^;]+))', re.IGNORECASE)


def disposition_filename(header: str | None) -> str | None:
    # The server sends an ASCII ``filename`` fallback and the RFC 5987
    # ``filename*`` original; the original wins when it is there.
    if not header:
        return None
    extended = _EXTENDED_FILENAME.search(header)
    if extended:
        try:
            return unquote(extended.group(1).strip(), errors="strict")
        except UnicodeDecodeError:
            pass
    plain = _PLAIN_FILENAME.search(header)
    if not plain:
        return None
    return (plain.group(1) if plain.group(1) is not None else plain.group(2).strip()) or None
