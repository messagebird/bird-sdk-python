"""The email channel: ``client.email.send`` / ``get`` / ``list``."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping, Sequence

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird._exceptions import BirdError
from bird._generated import (
    EmailMessage,
    EmailMessageBatchRequest,
    EmailMessageBatchResponse,
    EmailMessageSendRequest,
)

from bird._models import _parse_response, _reject_nested_input_nulls, to_wire
from bird._response import APIResponse
from bird.resources.email_mailboxes import AsyncEmailMailboxes, EmailMailboxes
from bird.resources.email_threads import AsyncEmailThreads, EmailThreads
from bird.resources.email_templates import AsyncEmailTemplates, EmailTemplates
from bird.resources.email_blocks import AsyncEmailBlocks, EmailBlocks
from bird.resources.email_competitive import AsyncEmailCompetitive, EmailCompetitive
from bird.resources.email_inbox_insights import AsyncEmailInboxInsights, EmailInboxInsights
from bird.resources.email_seeding import AsyncEmailSeeding, EmailSeeding
from bird.resources.email_stats_gen import AsyncEmailStats, EmailStats
from bird.resources.email_topics_gen import AsyncEmailTopics, EmailTopics
from bird._types import (
    Attachment,
    EmailAddressInput,
    EmailDefaults,
    EmailSendParams,
    Omit,
    omit,
    RequestOptions,
)
from .email_gen import AsyncEmailBase, EmailBase

_BATCH_PATH = "/v1/email/batches"

_PATH = "/v1/email/messages"


def _parse_address(addr: EmailAddressInput) -> str | dict[str, str]:
    """Pass an address through to the wire verbatim — no client-side parsing.

    The wire's string form accepts both a plain address and an RFC 5322 mailbox
    with a display name ("Jane <jane@x.com>"), so the server parses; a dict /
    EmailAddress is passed through as the object form.
    """
    if isinstance(addr, str):
        return addr
    return dict(addr)  # type: ignore[arg-type]


def _parse_address_list(
    addrs: Sequence[EmailAddressInput] | None,
) -> list[str | dict[str, str]] | None:
    if addrs is None:
        return None
    return [_parse_address(a) for a in addrs]


def _send_body(
    *,
    from_: EmailAddressInput | None,
    to: Sequence[EmailAddressInput],
    subject: str | None,
    html: str | None,
    text: str | None,
    template: str | None,
    language: str | None,
    parameters: Mapping[str, Any] | None,
    cc: Sequence[EmailAddressInput] | None,
    bcc: Sequence[EmailAddressInput] | None,
    reply_to: Sequence[EmailAddressInput] | None,
    headers: Mapping[str, str] | None,
    tags: Sequence[Mapping[str, str]] | None,
    metadata: Mapping[str, Any] | None,
    track_opens: bool | None,
    track_clicks: bool | None,
    ip_pool_id: str | None,
    category: str | None,
    attachments: Sequence[Attachment] | None,
    scheduled_at: str | datetime | None,
    defaults: EmailDefaults | None,
    brand_id: str | None | Omit = omit,
    topic_id: str | None | Omit = omit,
) -> dict[str, Any]:
    # A per-send value wins; an unset field falls back to the client's EmailDefaults
    #. `from_` maps to the wire field "from" (a Python keyword). `template`
    # and `parameters` are per-send only (not defaultable).
    if language is not None and template is None:
        raise BirdError("invalid request: language requires template")
    d = defaults or {}
    raw_from = from_ if from_ is not None else d.get("from_")
    raw_reply_to = reply_to if reply_to is not None else d.get("reply_to")
    template_body: dict[str, Any] | None = None
    if template is not None:
        template_body = {"id" if template.startswith("emt_") else "slug": template}
        if language is not None:
            template_body["language"] = language
        if parameters is not None:
            template_body["parameters"] = parameters
    return to_wire(EmailMessageSendRequest, {
        "from":         _parse_address(raw_from) if raw_from is not None else None,
        "to":           _parse_address_list(to),
        "subject":      subject,
        "html":         html,
        "text":         text,
        # A template send nests its reference (id or slug), language, and variables
        # under the template object; an inline send uses the top-level parameters
        # (the two content modes are exclusive). The `emt_` prefix marks an id, else
        # a slug handle.
        "template":     template_body,
        "parameters":   parameters if template is None else None,
        "cc":           _parse_address_list(cc),
        "bcc":          _parse_address_list(bcc),
        "reply_to":     _parse_address_list(raw_reply_to),  # type: ignore[arg-type]
        "headers":      headers      if headers      is not None else d.get("headers"),
        "tags":         tags         if tags         is not None else d.get("tags"),
        "metadata":     metadata     if metadata     is not None else d.get("metadata"),
        "track_opens":  track_opens  if track_opens  is not None else d.get("track_opens"),
        "track_clicks": track_clicks if track_clicks is not None else d.get("track_clicks"),
        "ip_pool_id":   ip_pool_id   if ip_pool_id   is not None else d.get("ip_pool_id"),
        "category":     category     if category     is not None else d.get("category"),
        "attachments":  attachments,
        "scheduled_at": scheduled_at.isoformat() if isinstance(scheduled_at, datetime) else scheduled_at,
        "brand_id":     brand_id,
        "topic_id":     topic_id,
    })


def _batch_body(
    messages: Sequence[EmailSendParams],
    defaults: EmailDefaults | None,
) -> dict[str, Any]:
    for message in messages:
        _reject_nested_input_nulls(EmailMessageSendRequest, message)
    # Each item is built exactly like a single send (address parsing, the from_->"from"
    # alias, the EmailDefaults merge, exclude_unset) via _send_body, which validates the
    # item through EmailMessageSendRequest. The list's own 1..100 length bound is checked
    # against the generated model's `messages` field constraints so a too-short/long batch
    # fails client-side as a BirdError, mirroring to_wire — without re-dumping the items
    # (that would re-apply model defaults and undo exclude_unset).
    items = [
        _send_body(
            from_=m.get("from_"),
            to=m["to"],
            subject=m.get("subject"),
            html=m.get("html"),
            text=m.get("text"),
            template=m.get("template"),
            language=m.get("language"),
            parameters=m.get("parameters"),
            cc=m.get("cc"),
            bcc=m.get("bcc"),
            reply_to=m.get("reply_to"),
            headers=m.get("headers"),
            tags=m.get("tags"),
            metadata=m.get("metadata"),
            track_opens=m.get("track_opens"),
            track_clicks=m.get("track_clicks"),
            ip_pool_id=m.get("ip_pool_id"),
            category=m.get("category"),
            attachments=m.get("attachments"),
            scheduled_at=m.get("scheduled_at"),
            defaults=defaults,
            brand_id=m.get("brand_id", omit),
            topic_id=m.get("topic_id", omit),
        )
        for m in messages
    ]
    field = EmailMessageBatchRequest.model_fields["messages"]
    lo = next((m.min_length for m in field.metadata if hasattr(m, "min_length")), None)
    hi = next((m.max_length for m in field.metadata if hasattr(m, "max_length")), None)
    if (lo is not None and len(items) < lo) or (hi is not None and len(items) > hi):
        raise BirdError(f"invalid request: messages: list must have between {lo} and {hi} items, got {len(items)}")
    return {"messages": items}


def _opts(options: RequestOptions | None) -> dict[str, Any]:
    return dict(options or {})


class Email(EmailBase):
    def __init__(self, client: SyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        super().__init__(client)
        self._defaults = defaults
        self.stats = EmailStats(client)
        self.topics = EmailTopics(client)
        self.templates = EmailTemplates(client)
        self.blocks = EmailBlocks(client)
        self.mailboxes = EmailMailboxes(client, defaults)
        self.threads = EmailThreads(client)
        self.competitive = EmailCompetitive(client)
        self.inbox_insights = EmailInboxInsights(client)
        self.seeding = EmailSeeding(client)

    @property
    def with_raw_response(self) -> "EmailWithRawResponse":
        """Same methods, but each returns an `APIResponse` exposing status, headers,
        and `request_id` alongside `.parse()`."""
        return EmailWithRawResponse(self._client, self._defaults)

    def send(
        self,
        *,
        from_: EmailAddressInput | None = None,
        to: Sequence[EmailAddressInput],
        subject: str | None = None,
        html: str | None = None,
        text: str | None = None,
        template: str | None = None,
        language: str | None = None,
        parameters: Mapping[str, Any] | None = None,
        cc: Sequence[EmailAddressInput] | None = None,
        bcc: Sequence[EmailAddressInput] | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None = None,
        category: str | None = None,
        attachments: Sequence[Attachment] | None = None,
        scheduled_at: str | datetime | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailMessage:
        """Send an email and return the created message.

        Each address (``from_``, ``to``, ``cc``, ``bcc``, ``reply_to``) accepts a plain
        email string (``"jane@x.com"``), an RFC 5322 mailbox string
        (``"Jane Doe <jane@x.com>"``), or a dict/``EmailAddress`` object
        (``{"email": "jane@x.com", "name": "Jane Doe"}``). Strings are sent verbatim;
        the server accepts both plain addresses and RFC 5322 mailbox form and normalises them.

        ```python
        msg = client.email.send(
            from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
            to=["delivered@messagebird.dev"],
            subject="Hello from Bird",
            html="<p>My first Bird email.</p>",
        )
        print(msg.id, msg.status)
        ```

        Sending a published template instead of inline content:

        ```python
        msg = client.email.send(
            from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
            to=["delivered@messagebird.dev"],
            category="transactional",
            template="welcome-email",
            parameters={"first_name": "Jane"},
        )
        print(msg.id, msg.status)
        ```

        Sending to the sandbox bounce address, which hard-bounces every time:

        ```python
        msg = client.email.send(
            from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
            to=["bounce+signup-flow@messagebird.dev"],
            subject="Sandbox bounce test",
            html="<p>This message will hard-bounce.</p>",
            tags=[{"name": "flow", "value": "signup"}],
            metadata={"test_run": "docs-capture-1"},
        )
        print(msg.id, msg.status)
        ```

        Pass ``options`` for per-call overrides (``timeout``, ``idempotency_key``, …):

        ```python
        client.email.send(
            from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
            to=["delivered@messagebird.dev"],
            subject="Hello from Bird",
            text="My first Bird email.",
            options={"timeout": 10, "max_retries": 0},
        )
        ```

        A failure raises a typed ``APIError``; catch the subclasses you act on:

        ```python
        from bird import APIStatusError, RateLimitError, ValidationError

        try:
            client.email.send(
                from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
                to=["delivered@messagebird.dev"],
                subject="Hello from Bird",
                text="My first Bird email.",
            )
        except RateLimitError as err:
            print("rate limited; retry after", err.retry_after)
        except ValidationError as err:
            print(err.status_code, err.details)
        except APIStatusError as err:
            print(err.status_code, err.code, err.request_id)
        ```
        """
        body = _send_body(
            from_=from_, to=to, subject=subject, html=html, text=text,
            template=template, language=language, parameters=parameters,
            cc=cc, bcc=bcc, reply_to=reply_to, headers=headers, tags=tags,
            metadata=metadata, track_opens=track_opens, track_clicks=track_clicks,
            ip_pool_id=ip_pool_id, category=category, attachments=attachments,
            scheduled_at=scheduled_at, defaults=self._defaults, brand_id=brand_id, topic_id=topic_id,
        )
        response = self._client.request("POST", _PATH, body=body, **_opts(options))
        return _parse_response(EmailMessage, response, strict=self._client._strict_response_validation)

    def send_batch(
        self,
        *,
        messages: Sequence[EmailSendParams],
        options: RequestOptions | None = None,
    ) -> EmailMessageBatchResponse:
        """Send a batch of emails in one request and return one result per message.

        ``messages`` is a sequence of per-message params, each shaped exactly like the
        keyword arguments of :meth:`send` (an ``EmailSendParams`` dict). The batch holds
        1–100 messages; the server validates every message before queuing any. The
        client's ``email_defaults`` fill each message's unset fields, and a per-message
        value always wins — the same merge :meth:`send` applies.

        ```python
        batch = client.email.send_batch(
            messages=[
                {
                    "from_": {"email": "onboarding@messagebird.dev", "name": "Bird"},
                    "to": ["delivered@messagebird.dev"],
                    "subject": "Hello from Bird",
                    "html": "<p>My first Bird email.</p>",
                },
                {
                    "from_": {"email": "onboarding@messagebird.dev", "name": "Bird"},
                    "to": ["someone-else@messagebird.dev"],
                    "subject": "Hello again from Bird",
                    "text": "My second Bird email.",
                },
            ],
        )
        for item in batch.data:
            print(item.id, item.status)
        ```
        """
        body = _batch_body(messages, self._defaults)
        response = self._client.request("POST", _BATCH_PATH, body=body, **_opts(options))
        return _parse_response(EmailMessageBatchResponse, response, strict=self._client._strict_response_validation)


class AsyncEmail(AsyncEmailBase):
    """Async mirror of `Email`: ``await`` each call, ``async for`` over a list.

    ```python
    from bird import AsyncBird

    async with AsyncBird() as client:
        async for message in client.email.list(status="delivered"):
            print(message.id)
    ```
    """

    def __init__(self, client: AsyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        super().__init__(client)
        self._defaults = defaults
        self.stats = AsyncEmailStats(client)
        self.topics = AsyncEmailTopics(client)
        self.templates = AsyncEmailTemplates(client)
        self.blocks = AsyncEmailBlocks(client)
        self.mailboxes = AsyncEmailMailboxes(client, defaults)
        self.threads = AsyncEmailThreads(client)
        self.competitive = AsyncEmailCompetitive(client)
        self.inbox_insights = AsyncEmailInboxInsights(client)
        self.seeding = AsyncEmailSeeding(client)

    @property
    def with_raw_response(self) -> "AsyncEmailWithRawResponse":
        return AsyncEmailWithRawResponse(self._client, self._defaults)

    async def send(
        self,
        *,
        from_: EmailAddressInput | None = None,
        to: Sequence[EmailAddressInput],
        subject: str | None = None,
        html: str | None = None,
        text: str | None = None,
        template: str | None = None,
        language: str | None = None,
        parameters: Mapping[str, Any] | None = None,
        cc: Sequence[EmailAddressInput] | None = None,
        bcc: Sequence[EmailAddressInput] | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None = None,
        category: str | None = None,
        attachments: Sequence[Attachment] | None = None,
        scheduled_at: str | datetime | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailMessage:
        body = _send_body(
            from_=from_, to=to, subject=subject, html=html, text=text,
            template=template, language=language, parameters=parameters,
            cc=cc, bcc=bcc, reply_to=reply_to, headers=headers, tags=tags,
            metadata=metadata, track_opens=track_opens, track_clicks=track_clicks,
            ip_pool_id=ip_pool_id, category=category, attachments=attachments,
            scheduled_at=scheduled_at, defaults=self._defaults, brand_id=brand_id, topic_id=topic_id,
        )
        response = await self._client.request("POST", _PATH, body=body, **_opts(options))
        return _parse_response(EmailMessage, response, strict=self._client._strict_response_validation)

    async def send_batch(
        self,
        *,
        messages: Sequence[EmailSendParams],
        options: RequestOptions | None = None,
    ) -> EmailMessageBatchResponse:
        body = _batch_body(messages, self._defaults)
        response = await self._client.request("POST", _BATCH_PATH, body=body, **_opts(options))
        return _parse_response(EmailMessageBatchResponse, response, strict=self._client._strict_response_validation)


class EmailWithRawResponse:
    """`Email` methods that return an `APIResponse` (status, headers, request_id, `.parse()`)."""

    def __init__(self, client: SyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        self._client = client
        self._defaults = defaults

    def send(
        self, *, from_: EmailAddressInput | None = None, to: Sequence[EmailAddressInput],
        subject: str | None = None, html: str | None = None, text: str | None = None,
        template: str | None = None, language: str | None = None, parameters: Mapping[str, Any] | None = None,
        cc: Sequence[EmailAddressInput] | None = None, bcc: Sequence[EmailAddressInput] | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None, headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None, metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None, track_clicks: bool | None = None,
        ip_pool_id: str | None = None, category: str | None = None,
        attachments: Sequence[Attachment] | None = None, scheduled_at: str | datetime | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> APIResponse[EmailMessage]:
        body = _send_body(
            from_=from_, to=to, subject=subject, html=html, text=text,
            template=template, language=language, parameters=parameters,
            cc=cc, bcc=bcc, reply_to=reply_to, headers=headers, tags=tags,
            metadata=metadata, track_opens=track_opens, track_clicks=track_clicks,
            ip_pool_id=ip_pool_id, category=category, attachments=attachments,
            scheduled_at=scheduled_at, defaults=self._defaults, brand_id=brand_id, topic_id=topic_id,
        )
        return APIResponse(self._client.request("POST", _PATH, body=body, **_opts(options)), EmailMessage, strict=self._client._strict_response_validation)

    def get(self, message_id: str, *, options: RequestOptions | None = None) -> APIResponse[EmailMessage]:
        return APIResponse(self._client.request("GET", f"{_PATH}/{message_id}", **_opts(options)), EmailMessage, strict=self._client._strict_response_validation)


class AsyncEmailWithRawResponse:
    """Async mirror of `EmailWithRawResponse`."""

    def __init__(self, client: AsyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        self._client = client
        self._defaults = defaults

    async def send(
        self, *, from_: EmailAddressInput | None = None, to: Sequence[EmailAddressInput],
        subject: str | None = None, html: str | None = None, text: str | None = None,
        template: str | None = None, language: str | None = None, parameters: Mapping[str, Any] | None = None,
        cc: Sequence[EmailAddressInput] | None = None, bcc: Sequence[EmailAddressInput] | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None, headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None, metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None, track_clicks: bool | None = None,
        ip_pool_id: str | None = None, category: str | None = None,
        attachments: Sequence[Attachment] | None = None, scheduled_at: str | datetime | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> APIResponse[EmailMessage]:
        body = _send_body(
            from_=from_, to=to, subject=subject, html=html, text=text,
            template=template, language=language, parameters=parameters,
            cc=cc, bcc=bcc, reply_to=reply_to, headers=headers, tags=tags,
            metadata=metadata, track_opens=track_opens, track_clicks=track_clicks,
            ip_pool_id=ip_pool_id, category=category, attachments=attachments,
            scheduled_at=scheduled_at, defaults=self._defaults, brand_id=brand_id, topic_id=topic_id,
        )
        return APIResponse(await self._client.request("POST", _PATH, body=body, **_opts(options)), EmailMessage, strict=self._client._strict_response_validation)

    async def get(self, message_id: str, *, options: RequestOptions | None = None) -> APIResponse[EmailMessage]:
        return APIResponse(await self._client.request("GET", f"{_PATH}/{message_id}", **_opts(options)), EmailMessage, strict=self._client._strict_response_validation)
