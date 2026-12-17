from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest
import respx

from bird import AsyncBird, Bird
from bird._base_client import USER_AGENT, AsyncAPIClient, SyncAPIClient
from bird._caller import detect_caller_info
from bird._exceptions import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    RateLimitError,
    ValidationError,
    parse_retry_after,
)

BASE = "https://eu1.platform.bird.com"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip real backoff waits so the retry tests are fast."""
    monkeypatch.setattr("bird._base_client.time.sleep", lambda _seconds: None)

    async def _async_noop(_seconds: float) -> None:
        return None

    monkeypatch.setattr("bird._base_client.asyncio.sleep", _async_noop)


def client(**kwargs: Any) -> SyncAPIClient:
    return SyncAPIClient(base_url=BASE, api_key="bk_eu1_secret", **kwargs)


@respx.mock
def test_success_sets_auth_and_ua_and_no_idempotency_on_get() -> None:
    route = respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(200, json={"ok": True}))
    response = client().request("GET", "/v1/x")
    assert response.json() == {"ok": True}
    sent = route.calls.last.request
    assert sent.headers["authorization"] == "Bearer bk_eu1_secret"
    assert sent.headers["user-agent"] == USER_AGENT
    assert "idempotency-key" not in sent.headers


@respx.mock
def test_rejects_off_origin_paths_before_sending() -> None:
    # A crafted path must raise before any request leaves, so the API key can
    # never reach a host other than the configured origin.
    route = respx.route().mock(return_value=httpx.Response(200))
    for path in [
        "@attacker.example/collect",  # userinfo: host becomes attacker.example
        "//attacker.example/collect",  # protocol-relative authority
        "https://attacker.example/x",  # absolute URL
        "v1/email/domains",  # bare-relative, no leading slash
    ]:
        with pytest.raises(ValueError):
            client().request("GET", path)
    assert route.call_count == 0


@respx.mock
def test_retries_5xx_then_succeeds_reusing_one_idempotency_key() -> None:
    route = respx.post(f"{BASE}/v1/email/messages").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={"id": "eml_1"})]
    )
    response = client().request("POST", "/v1/email/messages", body={"x": 1})
    assert response.status_code == 200
    assert route.call_count == 2
    keys = {call.request.headers.get("idempotency-key") for call in route.calls}
    assert len(keys) == 1 and None not in keys  # one key, reused across attempts


@respx.mock
def test_non_retryable_422_raises_parsed_validation_error() -> None:
    respx.post(f"{BASE}/v1/email/messages").mock(
        return_value=httpx.Response(
            422,
            json={
                "error": {
                    "type": "validation_error",
                    "code": "E1",
                    "message": "bad",
                    "details": [{"param": "to", "message": "x", "code": "recipient_file_empty"}, {"param": "subject", "message": "y"}],
                }
            },
        )
    )
    with pytest.raises(ValidationError) as exc:
        client().request("POST", "/v1/email/messages", body={})
    assert exc.value.code == "E1"
    assert exc.value.details[0].param == "to"
    assert exc.value.details[0].code == "recipient_file_empty"
    assert exc.value.details[1].code is None


@respx.mock
@pytest.mark.parametrize(
    ("header", "expected_wait"),
    [("8", 8), ("+61", 0.5), ("Thu, 06 Nov 2095 08:49:37 GMT", 0.5), ("Tue, 06-Nov-40 08:49:37 GMT", 0.5)],
)
def test_429_waits_for_retry_after_and_reuses_mutation_key(
    monkeypatch: pytest.MonkeyPatch, header: str, expected_wait: float
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("bird._base_client.time.sleep", waits.append)
    monkeypatch.setattr("bird._base_client.random.random", lambda: 0.0)
    route = respx.post(f"{BASE}/v1/x").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": header}),
            httpx.Response(200, json={}),
        ]
    )
    client().request("POST", "/v1/x")
    assert waits == [expected_wait]
    assert route.call_count == 2
    assert route.calls[0].request.headers["idempotency-key"] == route.calls[1].request.headers["idempotency-key"]


@respx.mock
def test_exhausted_retries_raises_final_error() -> None:
    respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(503))
    with pytest.raises(APIStatusError) as exc:
        client(max_retries=1).request("GET", "/v1/x")
    assert exc.value.status_code == 503


@respx.mock
def test_terminal_429_raises_rate_limit_error_with_retry_after() -> None:
    respx.get(f"{BASE}/v1/x").mock(
        return_value=httpx.Response(
            429, headers={"Retry-After": "30"}, json={"error": {"type": "rate_limit_error"}}
        )
    )
    with pytest.raises(RateLimitError) as exc:
        client(max_retries=0).request("GET", "/v1/x")
    assert exc.value.status_code == 429
    assert exc.value.retry_after == 30.0


@respx.mock
@pytest.mark.parametrize(
    "header",
    [
        "Fri, 06 Nov 2026 08:49:37 GMT",
        "Friday, 06-Nov-26 08:49:37 GMT",
        "Fri Nov  6 08:49:37 2026",
        "Fri Nov 06 08:49:37 2026",
    ],
)
def test_retry_after_http_date_returns_utc_delay(header: str) -> None:
    route = respx.get(f"{BASE}/v1/x").mock(
        return_value=httpx.Response(429, headers={"Retry-After": header})
    )
    with patch("bird._exceptions.datetime") as clock:
        clock.timezone = timezone
        clock.datetime.now.return_value = datetime(2026, 11, 6, 8, 49, 7, tzinfo=timezone.utc)
        with client() as sync_client, pytest.raises(RateLimitError) as exc:
            sync_client.request("GET", "/v1/x")
    assert route.call_count == 1
    assert exc.value.retry_after == 30


@respx.mock
@pytest.mark.parametrize(
    "header",
    [
        "Fri, 06 Nov 2026 08:51:37 GMT junk",
        "Friday, 06-Nov-26 08:51:37 GMT junk",
        "Fri Nov  6 08:51:37 2026 junk",
        "Fri, 06 Nov 2026 10:51:37 +0200",
    ],
)
def test_malformed_http_date_falls_back_to_backoff(monkeypatch: pytest.MonkeyPatch, header: str) -> None:
    waits: list[float] = []
    monkeypatch.setattr("bird._base_client.time.sleep", waits.append)
    monkeypatch.setattr("bird._base_client.random.random", lambda: 0.0)
    route = respx.get(f"{BASE}/v1/x").mock(
        side_effect=[httpx.Response(503, headers={"Retry-After": header}), httpx.Response(200, json={})]
    )
    with patch("bird._exceptions.datetime") as clock:
        clock.timezone = timezone
        clock.datetime.now.return_value = datetime(2026, 11, 6, 8, 49, 37, tzinfo=timezone.utc)
        client().request("GET", "/v1/x")
    assert route.call_count == 2
    assert waits == [0.5]


@respx.mock
@pytest.mark.parametrize(("asynchronous", "status", "wait"), [(False, 429, 61), (True, 503, 30)])
async def test_retry_after_beyond_budget_surfaces_original_refusal(
    asynchronous: bool, status: int, wait: int
) -> None:
    route = respx.post(f"{BASE}/v1/x").mock(
        side_effect=[
            httpx.Response(
                status,
                headers={"Retry-After": str(wait), "X-Request-Id": "req_first"},
                json={"error": {"message": "retry later"}},
            ),
            httpx.Response(200, json={}),
        ]
    )
    with pytest.raises(APIStatusError) as exc:
        if asynchronous:
            async with AsyncBird(base_url=BASE, api_key="bk_eu1_secret") as async_client:
                await async_client.post("/v1/x")
        else:
            with Bird(base_url=BASE, api_key="bk_eu1_secret") as sync_client:
                sync_client.post("/v1/x")
    assert route.call_count == 1
    assert (exc.value.status_code, exc.value.request_id, exc.value.message) == (status, "req_first", "retry later")
    assert exc.value.retry_after == wait
    if status == 429:
        assert isinstance(exc.value, RateLimitError)


@respx.mock
@pytest.mark.parametrize(
    ("status", "expected_type"),
    [
        (401, "auth_error"),
        (403, "permission_error"),
        (404, "not_found_error"),
        (409, "conflict_error"),
        (402, "billing_error"),
    ],
)
def test_status_maps_to_error_type(status: int, expected_type: str) -> None:
    respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(status))
    with pytest.raises(APIStatusError) as exc:
        client(max_retries=0).request("GET", "/v1/x")
    assert exc.value.status_code == status
    assert exc.value.type == expected_type


@respx.mock
def test_non_json_error_body_infers_type_and_default_message() -> None:
    respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(500, text="<html>oops</html>"))
    with pytest.raises(APIStatusError) as exc:
        client(max_retries=0).request("GET", "/v1/x")
    assert exc.value.type == "internal_error"
    assert "500" in exc.value.message


@respx.mock
@pytest.mark.parametrize("status", [409, 501])
def test_no_retry_statuses_fail_on_first_attempt(status: int) -> None:
    # 409 (a conflict a retry can't resolve) and 501 are excluded from retries.
    route = respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(status))
    with pytest.raises(APIStatusError):
        client(max_retries=3).request("GET", "/v1/x")
    assert route.call_count == 1


def test_parse_retry_after_branches() -> None:
    from email.utils import format_datetime
    from datetime import datetime, timedelta, timezone

    assert parse_retry_after({"Retry-After": "30"}) == 30.0
    assert parse_retry_after({"Retry-After": "9" * 400}) == sys.float_info.max
    future = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=120), usegmt=True)
    assert parse_retry_after({"Retry-After": future}) is not None
    past = format_datetime(datetime.now(timezone.utc) - timedelta(seconds=120), usegmt=True)
    assert parse_retry_after({"Retry-After": past}) is None  # a past date is a negative wait
    for malformed in ("-5", "3_0", "６１", "1e2", "Sun, 06 Nov 10000000000 08:49:37 GMT"):
        assert parse_retry_after({"Retry-After": malformed}) is None
    assert parse_retry_after({"Retry-After": "soon"}) is None
    assert parse_retry_after({}) is None


@respx.mock
def test_transport_errors_are_caught_by_except_api_error() -> None:
    # The error tree mirrors openai/anthropic: APIConnectionError/APITimeoutError are
    # APIError subclasses, so `except APIError` covers transport failures too.
    respx.get(f"{BASE}/v1/x").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(APIError) as exc:
        client(max_retries=0).request("GET", "/v1/x")
    assert isinstance(exc.value, APITimeoutError)  # the live raised object, not just the class tree


def test_exception_hierarchy_shape() -> None:
    from bird._exceptions import WebhookVerificationError

    assert issubclass(
        APIStatusError, APIError
    )  # status errors carry the HTTP status under APIError
    assert issubclass(RateLimitError, APIStatusError)
    assert issubclass(ValidationError, APIStatusError)
    assert issubclass(APITimeoutError, APIConnectionError)
    assert issubclass(APIConnectionError, APIError)  # transport failures are APIError too
    assert not issubclass(
        WebhookVerificationError, APIError
    )  # happens after a 200; not a request failure


@respx.mock
def test_retries_transport_error_then_succeeds() -> None:
    route = respx.get(f"{BASE}/v1/x").mock(
        side_effect=[httpx.ConnectTimeout("slow"), httpx.Response(200, json={"ok": True})]
    )
    response = client(max_retries=1).request("GET", "/v1/x")
    assert response.status_code == 200
    assert route.call_count == 2  # a transient transport error is retried, then succeeds


@respx.mock
def test_caller_cannot_override_reserved_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("DO_NOT_TRACK", "BIRD_TELEMETRY", "BIRD_CLIENT_ENRICHMENT"):
        monkeypatch.setenv(key, "")
    route = respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(200, json={}))
    client(
        default_headers={
            "bird-caller-source": "spoofed",
            "bird-caller-execution": "spoofed",
        }
    ).request("GET", "/v1/x", extra_headers={"Authorization": "Bearer HACK", "X-Custom": "ok"})
    sent = route.calls.last.request
    assert sent.headers["authorization"] == "Bearer bk_eu1_secret"
    assert sent.headers["x-custom"] == "ok"
    info = detect_caller_info()
    assert sent.headers.get("bird-caller-source") == (info["source"] if info["name"] else None)
    assert sent.headers.get("bird-caller-execution") == (
        info["execution"] if info["name"] else None
    )

    fixtures = json.loads((Path(__file__).parent / "caller-detection-cases.json").read_text())
    env_keys = {"DO_NOT_TRACK", "BIRD_TELEMETRY", "BIRD_CLIENT_ENRICHMENT"} | {
        key for case in fixtures["cases"] for key in case["env"]
    }
    for case in fixtures["enrichment_cases"]:
        with monkeypatch.context() as patch:
            for key in env_keys:
                patch.setenv(key, "")
            for key, value in case["env"].items():
                patch.setenv(key, value)
            client().request("GET", "/v1/x", extra_headers=case["headers"])
            sent = route.calls.last.request
            for key, want in case["want"].items():
                assert sent.headers.get(key, "") == want, case["name"]
            assert not any("private-" in value for value in sent.headers.values())


@respx.mock
def test_connection_error_is_wrapped() -> None:
    respx.get(f"{BASE}/v1/x").mock(side_effect=httpx.ConnectError("boom"))
    with pytest.raises(APIConnectionError):
        client(max_retries=0).request("GET", "/v1/x")


@respx.mock
async def test_async_retries_5xx_then_succeeds() -> None:
    route = respx.post(f"{BASE}/v1/email/messages").mock(
        side_effect=[httpx.Response(500), httpx.Response(200, json={"id": "eml_1"})]
    )
    async with AsyncAPIClient(base_url=BASE, api_key="bk_eu1_secret") as client_:
        response = await client_.request("POST", "/v1/email/messages", body={})
    assert response.status_code == 200
    assert route.call_count == 2


@respx.mock
async def test_async_terminal_error_and_exhaustion() -> None:
    route = respx.get(f"{BASE}/v1/x").mock(return_value=httpx.Response(503))
    async with AsyncAPIClient(base_url=BASE, api_key="bk_eu1_secret") as client_:
        with pytest.raises(APIStatusError) as exc:
            await client_.request("GET", "/v1/x", max_retries=0)
    assert exc.value.status_code == 503
    assert route.call_count == 1  # the per-call max_retries=0 override is honored


@respx.mock
async def test_async_connection_error_is_wrapped() -> None:
    respx.get(f"{BASE}/v1/x").mock(side_effect=httpx.ConnectError("boom"))
    async with AsyncAPIClient(base_url=BASE, api_key="bk_eu1_secret") as client_:
        with pytest.raises(APIConnectionError):
            await client_.request("GET", "/v1/x", max_retries=0)
