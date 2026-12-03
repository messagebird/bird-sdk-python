from __future__ import annotations

import io
from email.parser import BytesParser
from email.policy import HTTP

import httpx
import pytest
import respx

from bird import APIStatusError, AsyncBird, Bird, WhatsAppFile, WhatsappFileContent

BASE = "https://eu1.platform.bird.com"
FILE_ID = "waf_01kyb2m4xq7whs0d8n3prv6tez"
FROM = "+13124495648"
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
FILE = {
    "id": FILE_ID,
    "from": FROM,
    "name": "invoice-4821.pdf",
    "mime_type": "application/pdf",
    "size": len(PDF),
    "created_at": "2026-12-01T12:00:00Z",
    "expires_at": "2026-12-31T12:00:00Z",
}


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("bird._base_client.time.sleep", lambda _seconds: None)


def _parts(request: httpx.Request) -> list[tuple[str, str | None, bytes]]:
    head = f"Content-Type: {request.headers['content-type']}\r\n\r\n".encode()
    message = BytesParser(policy=HTTP).parsebytes(head + request.content)
    parts: list[tuple[str, str | None, bytes]] = []
    for part in message.iter_parts():
        payload = part.get_payload(decode=True)
        assert isinstance(payload, bytes)
        parts.append((str(part.get_param("name", header="content-disposition")), part.get_filename(), payload))
    return parts


@respx.mock
def test_create_sends_from_name_and_mime_type_before_the_file() -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files").mock(return_value=httpx.Response(201, json=FILE))
    file = Bird(api_key="bk_eu1_x").whatsapp.files.create(
        from_=FROM,
        file=io.BytesIO(PDF),
        filename="scan.pdf",
        name="invoice-4821.pdf",
        mime_type="application/pdf",
    )

    request = route.calls.last.request
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert request.headers["idempotency-key"]
    assert _parts(request) == [
        ("from", None, FROM.encode()),
        ("name", None, b"invoice-4821.pdf"),
        ("mime_type", None, b"application/pdf"),
        ("file", "scan.pdf", PDF),
    ]
    assert isinstance(file, WhatsAppFile)
    assert file.id == FILE_ID
    assert file.from_ == FROM


@respx.mock
def test_create_omits_an_unset_name_and_mime_type() -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files").mock(return_value=httpx.Response(201, json=FILE))
    Bird(api_key="bk_eu1_x").whatsapp.files.create(from_=FROM, file=PDF, filename="invoice-4821.pdf")

    assert [name for name, _, _ in _parts(route.calls.last.request)] == ["from", "file"]


@respx.mock
def test_create_sends_the_largest_file_whole() -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files").mock(return_value=httpx.Response(201, json=FILE))
    video = bytes(100 << 20)
    Bird(api_key="bk_eu1_x").whatsapp.files.create(from_=FROM, file=video, filename="tour.mp4")

    assert _parts(route.calls.last.request)[-1] == ("file", "tour.mp4", video)


# The server dedupes a retried upload by its key; a fresh key per attempt
# would upload the file to WhatsApp a second time.
@respx.mock
def test_create_retries_with_the_same_body_and_key() -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files").mock(
        side_effect=[
            httpx.Response(503, json={"error": {"type": "api_error", "code": "E00503", "message": "try again"}}),
            httpx.Response(201, json=FILE),
        ]
    )
    Bird(api_key="bk_eu1_x", max_retries=1).whatsapp.files.create(
        from_=FROM, file=io.BytesIO(PDF), filename="invoice-4821.pdf"
    )

    first, second = (call.request for call in route.calls)
    assert first.headers["idempotency-key"] == second.headers["idempotency-key"]
    assert first.content == second.content


@respx.mock
def test_create_uses_a_caller_idempotency_key() -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files").mock(return_value=httpx.Response(201, json=FILE))
    Bird(api_key="bk_eu1_x").whatsapp.files.create(
        from_=FROM, file=PDF, filename="invoice-4821.pdf", options={"idempotency_key": "invoice-4821"}
    )

    assert route.calls.last.request.headers["idempotency-key"] == "invoice-4821"


@respx.mock
@pytest.mark.parametrize("as_stream", [False, True])
def test_create_rejects_an_oversized_file_before_sending(as_stream: bool) -> None:
    route = respx.post(f"{BASE}/v1/whatsapp/files")
    data = bytes((100 << 20) + 1)
    with pytest.raises(ValueError, match="exceeds 104,857,600 bytes"):
        Bird(api_key="bk_eu1_x").whatsapp.files.create(
            from_=FROM, file=io.BytesIO(data) if as_stream else data, filename="tour.mp4"
        )
    assert not route.called


@respx.mock
def test_get_reads_the_file() -> None:
    respx.get(f"{BASE}/v1/whatsapp/files/{FILE_ID}").mock(return_value=httpx.Response(200, json=FILE))
    file = Bird(api_key="bk_eu1_x").whatsapp.files.get(FILE_ID)

    assert file.name == "invoice-4821.pdf"
    assert file.size == len(PDF)


@respx.mock
def test_download_returns_the_bytes_type_and_rfc5987_filename() -> None:
    respx.get(f"{BASE}/v1/whatsapp/files/{FILE_ID}/content").mock(
        return_value=httpx.Response(
            200,
            content=PDF,
            headers={
                "Content-Type": "application/pdf",
                "Content-Disposition": "attachment; filename=\"factura-_.pdf\"; filename*=UTF-8''factura-%C3%B1.pdf",
            },
        )
    )
    content = Bird(api_key="bk_eu1_x").whatsapp.files.download(FILE_ID)

    assert content == WhatsappFileContent(data=PDF, content_type="application/pdf", filename="factura-ñ.pdf")


@respx.mock
def test_download_maps_a_404_to_the_api_error() -> None:
    respx.get(f"{BASE}/v1/whatsapp/files/{FILE_ID}/content").mock(
        return_value=httpx.Response(
            404, json={"error": {"type": "not_found_error", "code": "E00404", "message": "file not found"}}
        )
    )
    with pytest.raises(APIStatusError) as exc:
        Bird(api_key="bk_eu1_x").whatsapp.files.download(FILE_ID)
    assert exc.value.status_code == 404


@respx.mock
async def test_async_upload_get_and_download() -> None:
    upload = respx.post(f"{BASE}/v1/whatsapp/files").mock(return_value=httpx.Response(201, json=FILE))
    respx.get(f"{BASE}/v1/whatsapp/files/{FILE_ID}").mock(return_value=httpx.Response(200, json=FILE))
    respx.get(f"{BASE}/v1/whatsapp/files/{FILE_ID}/content").mock(
        return_value=httpx.Response(
            200,
            content=PDF,
            headers={"Content-Type": "application/pdf", "Content-Disposition": 'inline; filename="invoice-4821.pdf"'},
        )
    )
    async with AsyncBird(api_key="bk_eu1_x") as client:
        created = await client.whatsapp.files.create(from_=FROM, file=PDF, filename="invoice-4821.pdf")
        read = await client.whatsapp.files.get(created.id)
        content = await client.whatsapp.files.download(read.id)

    assert [name for name, _, _ in _parts(upload.calls.last.request)] == ["from", "file"]
    assert upload.calls.last.request.headers["idempotency-key"]
    assert content == WhatsappFileContent(data=PDF, content_type="application/pdf", filename="invoice-4821.pdf")
