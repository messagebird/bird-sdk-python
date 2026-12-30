from __future__ import annotations

import base64
import hashlib
import hmac
import time

import pytest

from bird import Bird, GenericWebhookEvent, WebhookEvent, WebhookVerificationError

SECRET = "whsec_" + base64.b64encode(b"0123456789abcdef").decode()


def client() -> Bird:
    return Bird(api_key="bk_eu1_secret", webhook_secret=SECRET)


def _headers(payload: bytes, secret: str = SECRET, msg_id: str = "msg_1", timestamp: str | None = None) -> dict[str, str]:
    timestamp = timestamp or str(int(time.time()))
    key = base64.b64decode(secret[len("whsec_"):])
    signed = msg_id.encode() + b"." + timestamp.encode() + b"." + payload
    signature = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    return {"webhook-id": msg_id, "webhook-timestamp": timestamp, "webhook-signature": f"v1,{signature}"}


def test_unwrap_verifies_and_returns_typed_event() -> None:
    payload = b'{"type":"domain.failed","timestamp":"2026-06-01T17:00:12Z","data":{"domain_id":"dom_01krdgeqcxet5s7t44vh8rt9mg","domain":"mail.example.com","workspace_id":"ws_01krdgeqcxet5s7t44vh8rt9mg"}}'
    event = client().webhooks.unwrap(payload, _headers(payload))
    assert isinstance(event, WebhookEvent)
    assert event.root.type == "domain.failed"


def test_unwrap_rejects_tampered_signature() -> None:
    payload = b'{"type":"domain.failed"}'
    headers = _headers(payload)
    headers["webhook-signature"] = "v1,deadbeef"
    with pytest.raises(WebhookVerificationError):
        client().webhooks.unwrap(payload, headers)


def test_unwrap_rejects_stale_timestamp() -> None:
    payload = b'{"type":"domain.failed"}'
    stale = str(int(time.time()) - 10_000)
    with pytest.raises(WebhookVerificationError):
        client().webhooks.unwrap(payload, _headers(payload, timestamp=stale))


def test_unwrap_rejects_missing_headers() -> None:
    with pytest.raises(WebhookVerificationError):
        client().webhooks.unwrap(b'{"type":"domain.failed"}', {"webhook-id": "msg_1"})


def test_unwrap_without_secret_raises() -> None:
    payload = b'{"type":"domain.failed"}'
    with pytest.raises(WebhookVerificationError):
        Bird(api_key="bk_eu1_secret").webhooks.unwrap(payload, _headers(payload))


def test_unwrap_valid_signature_invalid_body_raises_verification_error() -> None:
    # A correctly-signed but malformed body must surface as WebhookVerificationError,
    # not a raw JSONDecodeError leaking past the BirdError contract.
    payload = b"not json at all"
    with pytest.raises(WebhookVerificationError):
        client().webhooks.unwrap(payload, _headers(payload))


def test_unwrap_unknown_event_type_returns_generic_envelope() -> None:
    # A future event type this SDK version doesn't know must NOT raise — the open
    # enum means it deserializes into a generic envelope under event.root, so an
    # older client keeps verifying webhooks from a newer server.
    payload = b'{"type":"email.brand_new_event","timestamp":"2026-06-01T17:00:12Z","data":{"foo":"bar"}}'
    event = client().webhooks.unwrap(payload, _headers(payload))
    assert isinstance(event, WebhookEvent)
    assert isinstance(event.root, GenericWebhookEvent)
    assert event.root.type == "email.brand_new_event"
    assert event.root.data == {"foo": "bar"}


_OPENED_DATA = (
    '"email_id":"em_01m9xfg591e7pa79ftk1fz736a","recipient_id":"er_01ky7qc398fmwsc96nt6anrbqs",'
    '"workspace_id":"ws_01krdgeqcxet5s7t44vh8rt9mg","recipient":"alice@example.com","recipient_role":"to",'
    '"tags":null,"metadata":null,"broadcast_id":null,"ip_address":"203.0.113.9","user_agent":"Mozilla/5.0"'
)


@pytest.mark.parametrize(
    ("is_prefetched", "expected"),
    [("", None), (',"is_prefetched":true', True), (',"is_prefetched":false', False), (',"is_prefetched":null', None)],
    ids=["recorded-before-the-field", "true", "false", "null"],
)
def test_unwrap_email_opened_accepts_every_is_prefetched_shape(is_prefetched: str, expected: bool | None) -> None:
    # Retries and replays resend the stored body, so an open recorded before
    # is_prefetched existed arrives without the key and must still unwrap.
    payload = ('{"type":"email.opened","timestamp":"2026-06-01T17:00:12Z","data":{' + _OPENED_DATA + is_prefetched + "}}").encode()
    event = client().webhooks.unwrap(payload, _headers(payload))
    assert event.root.type == "email.opened"
    assert event.root.data.is_prefetched is expected
    assert ("is_prefetched" in event.root.data.model_fields_set) is bool(is_prefetched)


@pytest.mark.parametrize(
    ("leg_id", "expected"),
    [("", None), (',"leg_id":"vcl_01krdgeqcxet5s7t44vh8rt9mg"', "vcl_01krdgeqcxet5s7t44vh8rt9mg")],
    ids=["emitted-before-the-field", "present"],
)
def test_unwrap_voice_call_ended_accepts_optional_leg_id(leg_id: str, expected: str | None) -> None:
    # Retries and replays resend the stored body, so a voice lifecycle event
    # emitted before leg_id existed arrives without the key and must still unwrap.
    base = (
        '"call_id":"vcl_01krdgeqcxet5s7t44vh8rt9mg","session_id":"vcs_01krdgeqcxet5s7t44vh8rt9mh",'
        '"workspace_id":"ws_01krdgeqcxet5s7t44vh8rt9mg","direction":"outbound","from":"+14155551234",'
        '"to":"+16505559876","status":"answered","sip_response_code":200,"duration_ms":65000,"billable_ms":60000'
    )
    payload = ('{"type":"voice_call.ended","timestamp":"2026-06-10T14:31:05Z","data":{' + base + leg_id + "}}").encode()
    event = client().webhooks.unwrap(payload, _headers(payload))
    assert event.root.type == "voice_call.ended"
    assert event.root.data.leg_id == expected
    assert ("leg_id" in event.root.data.model_fields_set) is bool(leg_id)


def test_receiver_only_client_unwraps_without_api_key() -> None:
    payload = b'{"type":"domain.failed","timestamp":"2026-06-01T17:00:12Z","data":{"domain_id":"dom_01krdgeqcxet5s7t44vh8rt9mg","domain":"mail.example.com","workspace_id":"ws_01krdgeqcxet5s7t44vh8rt9mg"}}'
    receiver = Bird(webhook_secret=SECRET)
    event = receiver.webhooks.unwrap(payload, _headers(payload))
    assert isinstance(event, WebhookEvent)
    assert event.root.type == "domain.failed"


def test_receiver_only_client_rejects_api_calls() -> None:
    from bird import MissingAPIKeyError

    receiver = Bird(webhook_secret=SECRET)
    with pytest.raises(MissingAPIKeyError):
        receiver.get("/v1/workspace", cast_to=None)


def test_client_requires_api_key_or_webhook_secret() -> None:
    from bird import BirdError

    with pytest.raises(BirdError):
        Bird()
