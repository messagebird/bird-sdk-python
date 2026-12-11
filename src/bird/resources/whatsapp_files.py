"""Stored WhatsApp files: ``client.whatsapp.files``. Get is generated; the upload
and the byte read are written here because one sends a multipart body and the
other returns raw bytes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import IO
from urllib.parse import quote

import httpx

from bird._generated import WhatsAppFile
from bird._resource import _opts
from bird._types import RequestOptions
from bird._files import disposition_filename
from bird.resources.whatsapp_files_gen import AsyncWhatsappFilesBase, WhatsappFilesBase
from bird._models import _parse_response

_PATH = "/v1/whatsapp/files"
_MAX_FILE_BYTES = 100 << 20


@dataclass(frozen=True)
class WhatsappFileContent:
    """The bytes of a stored WhatsApp file. ``content_type`` and ``filename``
    are what the server declared for it."""

    data: bytes
    content_type: str
    filename: str | None


def _file_content(response: httpx.Response) -> WhatsappFileContent:
    return WhatsappFileContent(
        data=response.content,
        content_type=response.headers.get("Content-Type") or "application/octet-stream",
        filename=disposition_filename(response.headers.get("Content-Disposition")),
    )


def _upload(
    from_: str, file: bytes | IO[bytes], filename: str, name: str | None, mime_type: str | None
) -> tuple[dict[str, tuple[str, bytes]], dict[str, object]]:
    if isinstance(file, bytes):
        content = file
    else:
        # Bounded so an endless stream fails here instead of filling memory.
        chunks = bytearray()
        while len(chunks) <= _MAX_FILE_BYTES:
            chunk = file.read(min(65536, _MAX_FILE_BYTES + 1 - len(chunks)))
            if not chunk:
                break
            chunks.extend(chunk)
        content = bytes(chunks)
    if len(content) > _MAX_FILE_BYTES:
        raise ValueError("WhatsApp file exceeds 104,857,600 bytes")
    # The server reads the form as a stream and needs from (and name and
    # mime_type) before the file part; httpx writes these fields ahead of
    # the files, in this order.
    fields: dict[str, object] = {"from": from_}
    if name is not None:
        fields["name"] = name
    if mime_type is not None:
        fields["mime_type"] = mime_type
    return {"file": (filename, content)}, fields


class WhatsappFiles(WhatsappFilesBase):
    """Files stored for WhatsApp messages. Reach it via ``client.whatsapp.files``."""

    def create(
        self,
        *,
        from_: str,
        file: bytes | IO[bytes],
        filename: str,
        name: str | None = None,
        mime_type: str | None = None,
        options: RequestOptions | None = None,
    ) -> WhatsAppFile:
        """Upload a file of up to 100 MB for the number in ``from_`` and get back
        a ``waf_`` file to send by id: pass ``id`` as the ``file_id`` of an
        ``image``, ``video``, ``audio``, ``sticker`` or ``document`` send, or of
        a template's media header, from that same number. One upload serves any
        number of recipients for 30 days.

        ``name`` defaults to ``filename``. ``mime_type`` defaults to the type the
        server detects from the contents; send it for an Office document or for
        AAC, AMR, M4A or 3GPP media. Retrying the call reuses its idempotency
        key, so a retried upload returns the first file instead of a second one.

        ```python
        with open("invoice-4821.pdf", "rb") as f:
            file = client.whatsapp.files.create(
                from_="+13124495648",
                file=f,
                filename="invoice-4821.pdf",
            )
        # Send it from the same number as document={"file_id": file.id}.
        print(file.id, file.expires_at)
        ```
        """
        files, fields = _upload(from_, file, filename, name, mime_type)
        response = self._client.request("POST", _PATH, body=fields, files=files, **_opts(options))
        return _parse_response(WhatsAppFile, response, strict=self._client._strict_response_validation)

    def download(self, file_id: str, *, options: RequestOptions | None = None) -> WhatsappFileContent:
        """Download the bytes of a stored WhatsApp file, with its media type and
        name. A file past its 30-day expiry raises a 404 :class:`APIStatusError`.

        ```python
        content = client.whatsapp.files.download("waf_01kyb2m4xq7whs0d8n3prv6tez")
        print(content.filename, content.content_type, len(content.data))
        ```
        """
        response = self._client.request("GET", f"{_PATH}/{quote(file_id, safe='')}/content", **_opts(options))
        return _file_content(response)


class AsyncWhatsappFiles(AsyncWhatsappFilesBase):
    """Async mirror of `WhatsappFiles`."""

    async def create(
        self,
        *,
        from_: str,
        file: bytes | IO[bytes],
        filename: str,
        name: str | None = None,
        mime_type: str | None = None,
        options: RequestOptions | None = None,
    ) -> WhatsAppFile:
        """Upload a file to send by id; see :meth:`WhatsappFiles.create`."""
        files, fields = _upload(from_, file, filename, name, mime_type)
        response = await self._client.request("POST", _PATH, body=fields, files=files, **_opts(options))
        return _parse_response(WhatsAppFile, response, strict=self._client._strict_response_validation)

    async def download(self, file_id: str, *, options: RequestOptions | None = None) -> WhatsappFileContent:
        """Download a stored file's bytes; see :meth:`WhatsappFiles.download`."""
        response = await self._client.request(
            "GET", f"{_PATH}/{quote(file_id, safe='')}/content", **_opts(options)
        )
        return _file_content(response)
