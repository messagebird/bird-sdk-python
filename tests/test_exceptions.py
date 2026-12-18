"""Guards for the hand-maintained error facade (_exceptions).

No generator emits the exception classes, so these tests are the guard that every
ErrorBody wire field is surfaced on the typed error, and that the ADR-0073 recovery
fields (remediation + next) round-trip through from_response.
"""

from __future__ import annotations

import enum
import json
import typing

import pytest

from bird._exceptions import (
    ErrorType,
    IncompletePeriodContext,
    NextAction,
    QuotaContext,
    ValidationError,
    _infer_type,
    from_response,
)
from bird._generated import ErrorBody
from bird._generated import NextAction as WireNextAction

# Each ErrorBody wire field → the attribute that surfaces it on the exception.
# A new wire field is unmapped here until it is added to _exceptions.py.
WIRE_TO_ATTR = {
    "type": "type",
    "code": "code",
    "name": "name",
    "message": "message",
    "param": "param",
    "doc_url": "doc_url",
    "request_id": "request_id",
    "vendor_code": "vendor_code",
    "details": "details",
    "remediation": "remediation",
    "next": "next",
    "rate_limit": "rate_limit",
    "quota": "quota",
    "incomplete_period": "incomplete_period",
}


def test_error_body_fields_all_surfaced() -> None:
    """Every generated ErrorBody field maps to a facade attribute."""
    for field in ErrorBody.model_fields:
        assert field in WIRE_TO_ATTR, f"wire field {field!r} is unmapped in _exceptions.py"


def test_next_action_fields_all_surfaced() -> None:
    """The same guard one level down: every generated NextAction field is on the
    facade dataclass. The ErrorBody guard above sees `next` only as a whole, so a
    field added inside a step passes it unnoticed — which is how `kind`, `params`
    and `url` were dropped for a release."""
    facade = set(NextAction.__dataclass_fields__)
    for field in WireNextAction.model_fields:
        assert field in facade, f"wire field {field!r} of NextAction is unmapped in _exceptions.py"


def test_from_response_surfaces_recovery() -> None:
    """from_response carries the wire recovery (remediation + next, ADR-0073/0124), and
    the resulting error exposes an attribute for every mapped wire field."""
    body = json.dumps(
        {
            "error": {
                "type": "validation_error",
                "code": "E11005",
                "message": "empty pool",
                "remediation": "Assign a dedicated IP to the pool, then retry.",
                "next": [
                    {
                        "kind": "operation",
                        "operation": "assignDedicatedIp",
                        "description": "Assign a dedicated IP",
                        "params": {"pool_id": "pool_123"},
                    }
                ],
            }
        }
    )
    err = from_response(422, body, {})
    assert isinstance(err, ValidationError)
    assert err.remediation == "Assign a dedicated IP to the pool, then retry."
    assert err.next == [
        NextAction(
            kind="operation",
            description="Assign a dedicated IP",
            operation="assignDedicatedIp",
            params={"pool_id": "pool_123"},
        )
    ]
    for attr in WIRE_TO_ATTR.values():
        assert hasattr(err, attr), f"error is missing surfaced attribute {attr!r}"


def test_from_response_leaves_an_op_less_step_without_an_operation() -> None:
    """A step whose kind is not `operation` carries no operation, and must arrive with
    `operation` as None — an empty string reads as an operationId the caller can call."""
    body = json.dumps(
        {
            "error": {
                "type": "precondition_error",
                "code": "E01028",
                "message": "domain not verified",
                "next": [
                    {
                        "kind": "external",
                        "description": "Publish the DKIM record at your DNS provider",
                        "url": "https://example.test/dns",
                    },
                    {"kind": "wait", "description": "Verification is in progress; read again shortly"},
                ],
            }
        }
    )
    err = from_response(412, body, {})
    external, wait = err.next
    assert external.operation is None
    assert external.url == "https://example.test/dns"
    assert wait.operation is None
    assert wait.params is None
    assert wait.url is None


@pytest.mark.parametrize("next_value", ['"next": null,', ""], ids=["null", "absent"])
def test_from_response_tolerates_null_or_absent_next(next_value: str) -> None:
    """A present-but-null `next` (or an absent one) must not crash from_response —
    `.get("next", [])` returns None on an explicit null, so the comprehension would
    iterate None. `.next` degrades to []."""
    body = '{"error":{"type":"conflict_error","code":"E01028","message":"x",' + next_value + '"remediation":"r"}}'
    err = from_response(409, body, {})
    assert err.next == []
    assert err.remediation == "r"


def _rate_limited(rate_limit: object) -> str:
    return json.dumps({"error": {"type": "rate_limit_error", "code": "E01003", "message": "slow down", "rate_limit": rate_limit}})


def test_rate_limit_context_round_trips() -> None:
    """The refusing policy limit is read from the body; a malformed one is dropped."""
    context = {"policy_key": "email_send", "scope": "workspace", "window_seconds": 60, "limit": 300}
    err = from_response(429, _rate_limited(context), {"Retry-After": "12"})
    assert err.rate_limit is not None
    assert (err.rate_limit.policy_key, err.rate_limit.scope, err.rate_limit.window_seconds, err.rate_limit.limit) == (
        "email_send",
        "workspace",
        60,
        300,
    )
    assert from_response(429, _rate_limited({"policy_key": "email_send"}), {}).rate_limit is None


def test_from_response_surfaces_quota_context() -> None:
    """The refusing quota limit is read from the body and is absent when the API
    sent none."""
    body = {"error": {"type": "validation_error", "code": "E06009", "message": "x", "quota": {"quota_key": "webhook_subscriptions_max", "scope": "workspace"}}}
    err = from_response(422, json.dumps(body), {})
    assert isinstance(err, ValidationError)
    assert err.quota == QuotaContext(quota_key="webhook_subscriptions_max", scope="workspace")
    enriched_body = {
        "error": {
            "type": "validation_error",
            "code": "E06009",
            "message": "x",
            "quota": {
                "quota_key": "email_monthly_max",
                "scope": "organization",
                "limit": 0,
                "usage": 0,
                "resets_at": "2027-01-01T00:00:00Z",
            },
        }
    }
    enriched = from_response(422, json.dumps(enriched_body), {})
    assert isinstance(enriched, ValidationError)
    assert enriched.quota == QuotaContext(
        quota_key="email_monthly_max",
        scope="organization",
        limit=0,
        usage=0,
        resets_at="2027-01-01T00:00:00Z",
    )
    bare = from_response(422, json.dumps({"error": {"type": "validation_error", "code": "E06009", "message": "x"}}), {})
    assert isinstance(bare, ValidationError)
    assert bare.quota is None


def test_from_response_surfaces_incomplete_period_context() -> None:
    """The incomplete tag-stats period is read from the body and is absent when none
    was sent."""
    body = {
        "error": {
            "type": "validation_error",
            "code": "E01038",
            "message": "x",
            "incomplete_period": {
                "tag_name": "campaign",
                "from": "2026-05-01T00:00:00Z",
                "to": "2026-05-02T00:00:00Z",
                "reason": "value_limit_exceeded",
                "window": "current",
            },
        }
    }
    err = from_response(422, json.dumps(body), {})
    assert isinstance(err, ValidationError)
    assert err.incomplete_period == IncompletePeriodContext(
        from_="2026-05-01T00:00:00Z",
        to="2026-05-02T00:00:00Z",
        reason="value_limit_exceeded",
        window="current",
        tag_name="campaign",
    )
    bare = from_response(422, json.dumps({"error": {"type": "validation_error", "code": "E01038", "message": "x"}}), {})
    assert isinstance(bare, ValidationError)
    assert bare.incomplete_period is None


def _wire_error_types() -> set[str]:
    annotation = ErrorBody.model_fields["type"].annotation
    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return {member.value for member in annotation}
    return {arg for arg in typing.get_args(annotation) if isinstance(arg, str)}


def test_error_type_covers_the_wire_enum() -> None:
    """ErrorType is hand-listed, so a type the spec adds would otherwise make
    ErrorType(err.type) raise; too_early_error shipped that way."""
    wire = _wire_error_types()
    assert wire, "found no ErrorBody.type values; the generated model changed shape"
    assert wire <= {member.value for member in ErrorType}, wire - {m.value for m in ErrorType}


@pytest.mark.parametrize(
    ("status", "expected"),
    [(410, ErrorType.gone), (425, ErrorType.too_early), (499, ErrorType.client_closed_request)],
)
def test_infer_type_from_bodyless_status(status: int, expected: ErrorType) -> None:
    assert _infer_type(status) == expected
    assert from_response(status, b"upstream", {}).type == expected
