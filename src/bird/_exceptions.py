"""The SDK's error model: a typed exception hierarchy and the single wire-to-error map.

Catch ``BirdError`` for anything the SDK raises. ``APIError`` is every failure that
originates from issuing a request — both transport failures with no HTTP response
(``APIConnectionError`` / ``APITimeoutError``) and HTTP status errors
(``APIStatusError`` and its subclasses), so ``except APIError`` catches a timeout or
connection reset alongside a 500. ``APIResponseValidationError``, also an
``APIError``, reports a successful response the SDK cannot read: a body that is not
JSON, or with ``strict_response_validation=True`` one that does not match its model.
``APIStatusError`` carries the HTTP ``status_code``; branch on its ``type`` (the
categories in ``ErrorType``) or catch ``RateLimitError`` / ``ValidationError`` for
the extra data they carry. A bad webhook
signature is ``WebhookVerificationError`` — it happens after a 200, so it is not an
``APIError``.
"""

from __future__ import annotations

import datetime
import email.utils
import json
import re
import sys
from dataclasses import dataclass
from typing import Any, Mapping

from bird._types import StrEnum


class ErrorType(StrEnum):
    """The coarse error category clients branch on."""

    bad_request = "bad_request_error"
    auth = "auth_error"
    billing = "billing_error"
    permission = "permission_error"
    not_found = "not_found_error"
    conflict = "conflict_error"
    precondition = "precondition_error"
    payload_too_large = "payload_too_large_error"
    misdirected = "misdirected_error"
    validation = "validation_error"
    rate_limit = "rate_limit_error"
    internal = "internal_error"
    not_implemented = "not_implemented_error"
    service_unavailable = "service_unavailable_error"
    gone = "gone_error"
    too_early = "too_early_error"
    client_closed_request = "client_closed_request_error"


@dataclass(frozen=True)
class ErrorDetail:
    """One per-field validation failure."""

    param: str
    message: str
    code: str | None = None
    """A stable problem code, present when one field can be refused for several reasons."""


@dataclass(frozen=True)
class NextAction:
    """One recovery step the server suggests. Read ``kind`` before ``operation``:
    only an ``operation`` step carries one.

    ``kind`` is ``operation`` (call the operation named in ``operation``, then read
    again), ``external`` (act somewhere this API does not reach), ``wait`` (read
    again later) or ``terminal`` (nothing resolves this, so stop retrying). A value
    this SDK version does not know is display-only: show ``description`` and offer
    no action."""

    kind: str
    description: str
    operation: str | None = None
    params: Mapping[str, str] | None = None
    url: str | None = None


@dataclass(frozen=True)
class RateLimitContext:
    """The policy limit that refused a request. ``scope`` is ``organization`` for the
    limit shared by every workspace in the organization, or ``workspace`` for a limit
    set on the workspace itself."""

    policy_key: str
    scope: str
    window_seconds: int
    limit: int


@dataclass(frozen=True)
class QuotaContext:
    """The quota limit that refused a resource change. ``scope`` is ``organization``
    for the limit shared by every workspace in the organization, or ``workspace``
    for a limit set on the workspace itself."""

    quota_key: str
    scope: str
    limit: int | None = None
    usage: int | None = None
    resets_at: str | None = None


@dataclass(frozen=True)
class IncompletePeriodContext:
    """The incomplete sub-range when per-value tag statistics are unavailable (``E01038``)."""

    from_: str
    to: str
    reason: str
    window: str
    tag_name: str | None = None


class BirdError(Exception):
    """Base class for every error raised by the SDK."""


class MissingAPIKeyError(BirdError):
    """An API call on a client constructed without an API key (a receiver-only
    client, which can still ``unwrap`` webhooks). Raised before any request."""


class APIError(BirdError):
    """Base for every error that originates from issuing a request.

    Covers both transport failures with no HTTP response (``APIConnectionError`` /
    ``APITimeoutError``) and HTTP status errors (``APIStatusError`` and below), so a
    single ``except APIError`` handles anything that can go wrong on a request. Catch
    ``BirdError`` to also cover a bad webhook signature.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class APIConnectionError(APIError):
    """A network-level failure with no HTTP response (DNS, refused, reset)."""

    def __init__(self, message: str = "Connection error.") -> None:
        super().__init__(message)


class APITimeoutError(APIConnectionError):
    """A single attempt exceeded its timeout."""

    def __init__(self, message: str = "Request timed out.") -> None:
        super().__init__(message)


class APIResponseValidationError(APIError):
    """A successful response this SDK cannot read.

    Raised for a body that is not JSON or not the JSON type the model needs, and for a
    page of results whose ``data`` list, rows or cursors cannot be read, since built
    loosely it would end or restart the listing. On a client built with
    ``strict_response_validation=True`` it is also raised for a body that does not
    match the model; by default such a body is built loosely instead.
    ``status_code`` and ``request_id`` identify the response for support. The message
    names the model, the failing field paths and their pydantic error types but not
    the response body. Pydantic's own error is not chained, since it quotes response
    values.
    """

    def __init__(self, message: str, *, status_code: int, request_id: str | None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.request_id = request_id


class APIStatusError(APIError):
    """An error returned by the Bird API, carrying its HTTP status — the base for
    every server-side failure.

    Branch on ``type`` for the coarse category, or catch ``RateLimitError`` or
    ``ValidationError``. ``retry_after`` is the server-advised wait in seconds,
    or ``None`` when the header is absent or invalid. ``request_id`` correlates
    with the ``X-Request-Id`` response header — the fastest way to get support help.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        type: str,
        code: str | None = None,
        name: str | None = None,
        doc_url: str | None = None,
        request_id: str | None = None,
        retry_after: float | None = None,
        param: str | None = None,
        vendor_code: str | None = None,
        remediation: str | None = None,
        next: list[NextAction] | None = None,
        rate_limit: RateLimitContext | None = None,
        quota: QuotaContext | None = None,
        incomplete_period: IncompletePeriodContext | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.type = type
        self.code = code
        self.name = name
        self.doc_url = doc_url
        self.request_id = request_id
        self.retry_after = retry_after
        self.param = param
        self.vendor_code = vendor_code
        self.remediation = remediation
        self.next = next or []
        self.rate_limit = rate_limit
        self.quota = quota
        self.incomplete_period = incomplete_period

    def __str__(self) -> str:
        return f"{self.message} (status {self.status_code}, type {self.type}, request_id {self.request_id})"


class RateLimitError(APIStatusError):
    """A 429. ``retry_after`` is the server-advised wait in seconds, or ``None``."""


class ValidationError(APIStatusError):
    """A 422. ``details`` carries the per-field failures."""

    def __init__(self, *args: Any, details: list[ErrorDetail] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.details = details or []


class WebhookVerificationError(BirdError):
    """A webhook payload failed signature verification — a bad signature, a stale
    timestamp, or malformed headers. It happens after a 200, so it carries no HTTP
    status and is not an ``APIError``."""


_STATUS_TYPES: dict[int, ErrorType] = {
    400: ErrorType.bad_request,
    401: ErrorType.auth,
    402: ErrorType.billing,
    403: ErrorType.permission,
    404: ErrorType.not_found,
    409: ErrorType.conflict,
    412: ErrorType.precondition,
    413: ErrorType.payload_too_large,
    410: ErrorType.gone,
    421: ErrorType.misdirected,
    422: ErrorType.validation,
    425: ErrorType.too_early,
    428: ErrorType.precondition,
    429: ErrorType.rate_limit,
    499: ErrorType.client_closed_request,
    501: ErrorType.not_implemented,
    503: ErrorType.service_unavailable,
}


def _infer_type(status_code: int) -> str:
    """Map a status to a type for error bodies that carry none."""
    fallback = ErrorType.internal if status_code >= 500 else ErrorType.bad_request
    return _STATUS_TYPES.get(status_code, fallback)


def _header(headers: Mapping[str, str], name: str) -> str | None:
    """Case-insensitive header lookup."""
    name_lower = name.lower()
    for key, value in headers.items():
        if key.lower() == name_lower:
            return value
    return None


def from_response(status_code: int, body: bytes | str, headers: Mapping[str, str]) -> APIStatusError:
    """Turn a terminal non-2xx response into a typed error — the single place a wire
    error becomes an exception. The API wraps errors as ``{"error": {...}}``; a bare
    top-level body and a non-JSON body are both tolerated."""
    data: dict[str, Any] = {}
    try:
        parsed = json.loads(body)
    except (ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict):
        inner = parsed.get("error")
        data = inner if isinstance(inner, dict) else parsed

    type_ = data.get("type") or _infer_type(status_code)
    request_id = data.get("request_id") or _header(headers, "X-Request-Id")
    message = data.get("message") or f"request failed with status {status_code}"
    common: dict[str, Any] = {
        "status_code": status_code,
        "type": type_,
        "code": data.get("code"),
        "name": data.get("name"),
        "doc_url": data.get("doc_url"),
        "request_id": request_id,
        "retry_after": parse_retry_after(headers),
        "param": data.get("param"),
        "vendor_code": data.get("vendor_code"),
        "remediation": data.get("remediation"),
        "next": [
            NextAction(
                kind=n.get("kind", ""),
                description=n.get("description", ""),
                operation=n.get("operation"),
                params=n.get("params"),
                url=n.get("url"),
            )
            for n in (data.get("next") or [])  # `or []` handles both an absent key and an explicit null
            if isinstance(n, dict)
        ],
        "rate_limit": _rate_limit(data.get("rate_limit")),
        "quota": _quota(data.get("quota")),
        "incomplete_period": _incomplete_period(data.get("incomplete_period")),
    }

    if type_ == ErrorType.rate_limit:
        return RateLimitError(message, **common)
    if type_ == ErrorType.validation:
        details = [
            ErrorDetail(param=d.get("param", ""), message=d.get("message", ""), code=d.get("code"))
            for d in data.get("details", [])
            if isinstance(d, dict)
        ]
        return ValidationError(message, details=details, **common)
    return APIStatusError(message, **common)


_HTTP_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_HTTP_MONTH = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_HTTP_TIME = "[0-9]{2}:[0-9]{2}:[0-9]{2}"
# The email parser discards trailing text and accepts zones other than GMT, so a
# malformed date could still stop retries.
_HTTP_DATE = re.compile(
    rf"[A-Z][a-z]{{2}}, [0-9]{{2}} {_HTTP_MONTH} [0-9]{{4}} {_HTTP_TIME} GMT"
    rf"|[A-Z][a-z]{{5,8}}, [0-9]{{2}}-{_HTTP_MONTH}-[0-9]{{2}} {_HTTP_TIME} GMT"
    rf"|[A-Z][a-z]{{2}} {_HTTP_MONTH} (?: [0-9]|[0-9]{{2}}) {_HTTP_TIME} [0-9]{{4}}"
)


def parse_retry_after(headers: Mapping[str, str]) -> float | None:
    """Read a ``Retry-After`` header (delta-seconds or HTTP-date) as seconds. A
    negative or unparseable value returns ``None`` — a negative wait is meaningless."""
    value = _header(headers, "Retry-After")
    if not value:
        return None
    value = value.strip(" \t")
    if value.isascii() and value.isdigit():
        # A valid interval can exceed the float range.
        return min(float(value), sys.float_info.max)
    if not _HTTP_DATE.fullmatch(value):
        return None
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    # The email parser ignores the weekday. HTTP weekday names are English in every locale.
    weekday, _, rest = value.partition(" ")
    date_start = rest.partition(" ")[0]
    name = _HTTP_WEEKDAYS[when.weekday()]
    if "-" in date_start:  # RFC 850
        expected = name + ","
    elif date_start.isdigit():  # IMF-fixdate
        expected = name[:3] + ","
    else:  # asctime
        expected = name[:3]
    if weekday != expected:
        return None
    # The HTTP asctime format omits the zone but still represents UTC.
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    seconds = (when - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
    return seconds if seconds >= 0 else None


def _rate_limit(raw: Any) -> RateLimitContext | None:
    """The refusing policy limit, or ``None``. A malformed context is dropped rather
    than raised: an error response must always arrive as its own error."""
    if not isinstance(raw, dict):
        return None
    policy_key, scope = raw.get("policy_key"), raw.get("scope")
    window_seconds, limit = raw.get("window_seconds"), raw.get("limit")
    if not (isinstance(policy_key, str) and isinstance(scope, str) and isinstance(window_seconds, int) and isinstance(limit, int)):
        return None
    return RateLimitContext(policy_key=policy_key, scope=scope, window_seconds=window_seconds, limit=limit)


def _quota(raw: Any) -> QuotaContext | None:
    """The refusing quota limit, or ``None``. A malformed context is dropped rather
    than raised: an error response must always arrive as its own error."""
    if not isinstance(raw, dict):
        return None
    quota_key, scope = raw.get("quota_key"), raw.get("scope")
    if not (isinstance(quota_key, str) and isinstance(scope, str)):
        return None
    raw_limit, raw_usage, raw_resets = raw.get("limit"), raw.get("usage"), raw.get("resets_at")
    limit = raw_limit if isinstance(raw_limit, int) and not isinstance(raw_limit, bool) else None
    usage = raw_usage if isinstance(raw_usage, int) and not isinstance(raw_usage, bool) else None
    resets_at = raw_resets if isinstance(raw_resets, str) else None
    return QuotaContext(
        quota_key=quota_key,
        scope=scope,
        limit=limit,
        usage=usage,
        resets_at=resets_at,
    )


def _incomplete_period(raw: Any) -> IncompletePeriodContext | None:
    """The incomplete tag-stats period, or ``None``. Malformed contexts are dropped
    rather than raised so the error response always arrives as its own error."""
    if not isinstance(raw, dict):
        return None
    from_, to, reason, window = raw.get("from"), raw.get("to"), raw.get("reason"), raw.get("window")
    tag_name = raw.get("tag_name")
    if not (
        isinstance(from_, str)
        and isinstance(to, str)
        and isinstance(reason, str)
        and isinstance(window, str)
        and (tag_name is None or isinstance(tag_name, str))
    ):
        return None
    return IncompletePeriodContext(from_=from_, to=to, reason=reason, window=window, tag_name=tag_name)
