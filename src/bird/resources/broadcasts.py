"""client.broadcasts — one piece of template content sent to a stored audience.

The reads plus ``cancel`` and ``delete`` are generated; ``create``, ``update``
and ``send`` are hand-written because each carries a ``scheduled_at`` the
generator has no wire conversion for, and ``create``/``update`` also carry a
``from`` address union.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Mapping, Sequence, TypedDict
from urllib.parse import quote

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird._exceptions import BirdError
from bird._generated import (
    EmailBroadcast,
    EmailMessage,
    EmailBroadcastValidationResult,
    EmailBroadcastValidationRequest,
    EmailBroadcastPreviewRequest,
    EmailBroadcastTestRequest,
    EmailBroadcastPreviewResult,
    EmailBroadcastCreateRequest,
    EmailBroadcastSendNowRequest,
    EmailBroadcastUpdateRequest,
    EmailBroadcastTemplateUpdate,
)
from bird._models import to_wire
from bird._types import EmailAddressInput, EmailDefaults, Omit, RequestOptions, omit
from bird.resources.broadcasts_gen import AsyncBroadcastsBase, BroadcastsBase


class BroadcastUpdateParams(TypedDict, total=False):
    """Params for ``client.broadcasts.update`` (the broadcast id is positional).

    An absent key retains the stored value. ``template``, ``reply_to`` and
    ``ip_pool_id`` accept ``None`` to clear; template changes use the typed
    ``EmailBroadcastTemplateUpdate`` model, including an empty change object.
    """

    from_: EmailAddressInput
    audience_id: str
    brand_id: str | None | Omit
    topic_id: str | None | Omit
    template: EmailBroadcastTemplateUpdate | None | Omit
    reply_to: Sequence[EmailAddressInput] | None
    headers: Mapping[str, str]
    tags: Sequence[Mapping[str, str]]
    metadata: Mapping[str, Any]
    track_opens: bool
    track_clicks: bool
    ip_pool_id: str | None
    category: str
    automatic_seeding: Mapping[str, Any] | None | Omit


_NAIVE_SCHEDULED_AT = (
    "scheduled_at requires a timezone-aware datetime (e.g. tzinfo=timezone.utc): "
    "the API measures the delay from now in absolute time, so an offset-less "
    "value has no defined meaning on the wire"
)


def _scheduled_at_wire(value: str | datetime | None) -> str | None:
    """RFC 3339 with an explicit offset. A string is already wire-shaped and
    passes through verbatim; a naive ``datetime`` (no ``tzinfo``) is rejected
    rather than silently assumed to be UTC. A zero offset is written ``Z``,
    which is what the conformance vectors and the other three SDKs emit --
    ``isoformat()`` alone gives ``+00:00``."""
    if not isinstance(value, datetime):
        return value
    if value.utcoffset() is None:
        raise BirdError(_NAIVE_SCHEDULED_AT)
    return value.isoformat().replace("+00:00", "Z")


# The email defaults a broadcast create accepts, derived rather than listed so a
# field added to EmailDefaults reaches it for free. Only ``from_`` is spelled
# differently on the wire, which the merge below maps.
_BROADCAST_DEFAULT_KEYS = tuple(
    k for k in EmailDefaults.__annotations__ if k in EmailBroadcastCreateRequest.model_fields
)


def _given(value: Any) -> bool:
    return value is not None and not isinstance(value, Omit)


def _overrides_wire(overrides: Mapping[str, Mapping[str, Any]], field: str = "parameter_overrides") -> dict[str, dict[str, Any]]:
    # A complete replacement map: a null language here would otherwise become a destructive
    # {} clear, so both levels must already be mappings. Scalar None inside one stays null.
    if not isinstance(overrides, Mapping) or not all(isinstance(values, Mapping) for values in overrides.values()):
        raise BirdError(f"template.{field} must map each language to a JSON object")
    return {language: dict(values) for language, values in overrides.items()}


def _create_template(
    template: str | None, language: str | None, parameters: Mapping[str, Any] | None | Omit,
    parameter_overrides: Mapping[str, Mapping[str, Any]] | None | Omit = omit,
    parameter_bindings: Mapping[str, str] | None | Omit = omit,
    parameter_binding_overrides: Mapping[str, Mapping[str, str]] | None | Omit = omit,
) -> dict[str, Any] | None:
    # The language is one of the template's own languages, so it travels inside
    # the template reference rather than beside it.
    if template is None:
        if _given(parameters):
            raise ValueError("parameters needs a template: the values fill the template they belong to")
        if _given(parameter_overrides):
            raise ValueError(
                "parameter_overrides needs a template: the overrides fill the languages of the template they belong to"
            )
        if _given(parameter_bindings):
            raise ValueError("parameter_bindings needs a template: the values fill the template they belong to")
        if _given(parameter_binding_overrides):
            raise ValueError(
                "parameter_binding_overrides needs a template: the overrides fill the languages of the template they belong to"
            )
        if language is not None:
            raise ValueError("language needs a template: the language is chosen from the template it belongs to")
        return None
    nested: dict[str, Any] = {"id": template}
    if language is not None:
        nested["language"] = language
    return nested


def _create_body(
    from_: EmailAddressInput | None,
    audience_id: str | None,
    template: str | None,
    reply_to: Sequence[EmailAddressInput] | None,
    headers: Mapping[str, str] | None,
    tags: Sequence[Mapping[str, str]] | None,
    metadata: Mapping[str, Any] | None,
    track_opens: bool | None,
    track_clicks: bool | None,
    ip_pool_id: str | None,
    category: str | None,
    send: bool | None,
    scheduled_at: str | datetime | None,
    defaults: EmailDefaults | None = None,
    language: str | None = None,
    parameters: Mapping[str, Any] | None | Omit = omit,
    parameter_overrides: Mapping[str, Mapping[str, Any]] | None | Omit = omit,
    brand_id: str | None | Omit = omit,
    automatic_seeding: Mapping[str, Any] | None | Omit = omit,
    parameter_bindings: Mapping[str, str] | None | Omit = omit,
    parameter_binding_overrides: Mapping[str, Mapping[str, str]] | None | Omit = omit,
    topic_id: str | None | Omit = omit,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "from": from_,
        "audience_id": audience_id,
        "template": _create_template(
            template, language, parameters, parameter_overrides, parameter_bindings, parameter_binding_overrides
        ),
        "reply_to": reply_to,
        "headers": headers,
        "tags": tags,
        "metadata": metadata,
        "track_opens": track_opens,
        "track_clicks": track_clicks,
        "ip_pool_id": ip_pool_id,
        "category": category,
        "send": send,
        "scheduled_at": _scheduled_at_wire(scheduled_at),
    }
    # A per-call value always wins; an unset field falls back to the client
    # default. Create only -- an update leaves an unset field at whatever the
    # draft holds, so a default filled there would overwrite a stored value the
    # caller never named.
    if defaults:
        for key in _BROADCAST_DEFAULT_KEYS:
            wire = "from" if key == "from_" else key
            if fields.get(wire) is None and (value := defaults.get(key)) is not None:
                fields[wire] = value
    if not isinstance(brand_id, Omit):
        fields["brand_id"] = brand_id
    if not isinstance(topic_id, Omit):
        fields["topic_id"] = topic_id
    fields["automatic_seeding"] = automatic_seeding
    body = to_wire(EmailBroadcastCreateRequest, fields)
    if parameters is not None and not isinstance(parameters, Omit):
        body["template"]["parameters"] = dict(parameters)
    if parameter_overrides is not None and not isinstance(parameter_overrides, Omit):
        body["template"]["parameter_overrides"] = _overrides_wire(parameter_overrides)
    if parameter_bindings is not None and not isinstance(parameter_bindings, Omit):
        if not isinstance(parameter_bindings, Mapping):
            raise BirdError("template.parameter_bindings must be a JSON object")
        body["template"]["parameter_bindings"] = dict(parameter_bindings)
    if parameter_binding_overrides is not None and not isinstance(parameter_binding_overrides, Omit):
        body["template"]["parameter_binding_overrides"] = _overrides_wire(
            parameter_binding_overrides, "parameter_binding_overrides"
        )
    return body


def _update_body(
    from_: EmailAddressInput | None,
    audience_id: str | None,
    template: EmailBroadcastTemplateUpdate | None | Omit,
    reply_to: Sequence[EmailAddressInput] | None | Omit,
    headers: Mapping[str, str] | None,
    tags: Sequence[Mapping[str, str]] | None,
    metadata: Mapping[str, Any] | None,
    track_opens: bool | None,
    track_clicks: bool | None,
    ip_pool_id: str | None | Omit,
    category: str | None,
    brand_id: str | None | Omit = omit,
    automatic_seeding: Mapping[str, Any] | None | Omit = omit,
    topic_id: str | None | Omit = omit,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if from_ is not None:
        body["from"] = from_
    if audience_id is not None:
        body["audience_id"] = audience_id
    if not isinstance(template, Omit):
        if template is not None and not isinstance(template, EmailBroadcastTemplateUpdate):
            raise BirdError("template must be an EmailBroadcastTemplateUpdate model, None, or omit")
        body["template"] = template
    if not isinstance(reply_to, Omit):
        body["reply_to"] = reply_to
    if headers is not None:
        body["headers"] = headers
    if tags is not None:
        body["tags"] = tags
    if metadata is not None:
        body["metadata"] = metadata
    if track_opens is not None:
        body["track_opens"] = track_opens
    if track_clicks is not None:
        body["track_clicks"] = track_clicks
    if not isinstance(ip_pool_id, Omit):
        body["ip_pool_id"] = ip_pool_id
    if category is not None:
        body["category"] = category
    if not isinstance(brand_id, Omit):
        body["brand_id"] = brand_id
    if not isinstance(topic_id, Omit):
        body["topic_id"] = topic_id
    body["automatic_seeding"] = automatic_seeding
    return to_wire(EmailBroadcastUpdateRequest, body)


def _send_body(scheduled_at: str | datetime | None) -> dict[str, Any]:
    return to_wire(
        EmailBroadcastSendNowRequest, {"scheduled_at": _scheduled_at_wire(scheduled_at)}
    )



def _parameter_operation_body(
    template: Mapping[str, Any] | None | Omit,
    from_: EmailAddressInput | Omit,
    reply_to: Sequence[EmailAddressInput] | None | Omit,
    headers: Mapping[str, str] | Omit,
    contact_id: str | Omit = omit,
    brand_id: str | None | Omit = omit,
) -> dict[str, Any]:
    for field in ("parameters", "parameter_bindings"):
        if isinstance(template, Mapping) and field in template and not isinstance(template[field], Mapping):
            raise BirdError(f"template.{field} must be a non-null JSON object")
    for field in ("parameter_overrides", "parameter_binding_overrides"):
        if isinstance(template, Mapping) and field in template:
            overrides = template[field]
            if not isinstance(overrides, Mapping) or not all(isinstance(v, Mapping) for v in overrides.values()):
                raise BirdError(f"template.{field} must map each language to a JSON object")
    body: dict[str, Any] = {}
    for key, value in (("template", template), ("from", from_), ("reply_to", reply_to), ("headers", headers), ("contact_id", contact_id), ("brand_id", brand_id)):
        if not isinstance(value, Omit):
            body[key] = value
    return body

class Broadcasts(BroadcastsBase):
    """Broadcasts: draft, update, send, cancel, and read how one landed. Reach
    it via ``client.broadcasts``."""

    def __init__(self, client: SyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        super().__init__(client)
        self._defaults = defaults

    def create(
        self,
        *,
        from_: EmailAddressInput | None = None,
        audience_id: str | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        template: str | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None = None,
        category: str | None = None,
        language: str | None = None,
        parameters: Mapping[str, Any] | None | Omit = omit,
        parameter_overrides: Mapping[str, Mapping[str, Any]] | None | Omit = omit,
        parameter_bindings: Mapping[str, str] | None | Omit = omit,
        parameter_binding_overrides: Mapping[str, Mapping[str, str]] | None | Omit = omit,
        send: bool | None = None,
        scheduled_at: str | datetime | None = None,
        automatic_seeding: Mapping[str, Any] | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Create a broadcast. It is a draft unless ``send`` is set, in which
        case it goes out immediately, or at ``scheduled_at`` when one is given.
        A send needs a ``from_`` on a verified domain, an ``audience_id``, and a
        ``template`` with a published version; without them the call is refused
        with a ``422`` rather than saved as a draft. ``language`` selects one of
        the template's languages for the whole audience and needs ``template``;
        it has to be an exact match for a language on the published version, so
        ``fr-CA`` does not select ``fr``.

        ``parameter_bindings`` fills inputs for each recipient from their
        contact fields, such as ``"{{ bird.contact.first_name }}"``, instead of
        a fixed value in ``parameters``; ``parameter_binding_overrides`` does
        the same per language. Both need ``template``, and ``{}`` sends an
        empty object. A non-empty ``parameter_binding_overrides`` entry for the
        template's default language is kept but not used.

        ``brand_id`` selects the Brand. Omitted or ``None`` uses
        the workspace default Brand at first scheduling or sending.

        ``automatic_seeding`` sends seed copies with the broadcast for an
        automatic seed test: ``{"enabled": True}`` fills personal fields with
        their fallback values, and an ``example_contact_id`` fills them from a
        test contact instead. ``{"enabled": False}`` sends no seed copies.

        ```python
        broadcast = client.broadcasts.create(
            from_="newsletter@example.com",
            audience_id="adn_01krdgeqcxet5s7t44vh8rt9mg",
            template="emt_01krdgeqcxet5s7t44vh8rt9mg",
        )
        print(broadcast.id, broadcast.status)
        ```
        """
        body = _create_body(
            from_, audience_id, template, reply_to, headers, tags, metadata,
            track_opens, track_clicks, ip_pool_id, category, send, scheduled_at,
            self._defaults, language, parameters, parameter_overrides, brand_id,
            automatic_seeding, parameter_bindings, parameter_binding_overrides, topic_id,
        )
        return self._write("POST", "/v1/email/broadcasts", body, EmailBroadcast, options)

    def update(
        self,
        broadcast_id: str,
        *,
        from_: EmailAddressInput | None = None,
        audience_id: str | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        template: EmailBroadcastTemplateUpdate | None | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None | Omit = omit,
        category: str | None = None,
        automatic_seeding: Mapping[str, Any] | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Change a broadcast that is still a draft or is scheduled, and return
        it as it now stands. Omitted arguments keep their current value;
        ``template``, ``reply_to`` and ``ip_pool_id`` take
        ``None`` to clear. A broadcast that has started sending can no longer be edited
        and raises a ``409``. ``brand_id`` can change only while draft;
        ``None`` clears the selection and omission retains it.
        ``automatic_seeding`` replaces the saved seeding choice; ``None`` seeds
        only when the audience contains a contact at the trigger address.

        ```python
        from bird import EmailBroadcastTemplateUpdate

        broadcast = client.broadcasts.update(
            "eb_01krdgeqcxet5s7t44vh8rt9mg",
            template=EmailBroadcastTemplateUpdate(id="emt_01krdgeqcxet5s7t44vh8rt9mg"),
        )
        print(broadcast.status)
        ```
        """
        body = _update_body(
            from_, audience_id, template, reply_to, headers, tags, metadata,
            track_opens, track_clicks, ip_pool_id, category, brand_id,
            automatic_seeding, topic_id,
        )
        return self._write(
            "PATCH",
            f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}",
            body,
            EmailBroadcast,
            options,
        )

    def send(
        self,
        broadcast_id: str,
        *,
        scheduled_at: str | datetime | None = None,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Send a draft broadcast, immediately or at ``scheduled_at``. The
        broadcast needs a ``from_`` on a verified domain, an ``audience_id``,
        and a ``template`` with a published version. One that has already
        started sending or has reached a final state raises a ``409``.

        ```python
        broadcast = client.broadcasts.send("eb_01krdgeqcxet5s7t44vh8rt9mg")
        print(broadcast.status)
        ```
        """
        return self._write(
            "POST",
            f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/send",
            _send_body(scheduled_at),
            EmailBroadcast,
            options,
        )

    def validate(
        self,
        broadcast_id: str,
        *,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcastValidationResult:
        """Check the broadcast's saved inputs, or the ones given here, against
        the template's current published version without saving anything or
        evaluating recipients. ``template`` takes the same ``language``,
        ``parameters``, ``parameter_overrides``, ``parameter_bindings`` and
        ``parameter_binding_overrides`` an update would; omitted
        arguments use what the broadcast already has. ``brand_id`` changes only
        this operation. ``None`` selects the workspace default Brand.
        After ``brand_unavailable``, preview again with an available ID or ``None``
        and use the same override and fresh fingerprint for the test.

        ```python
        result = client.broadcasts.validate(
            "eb_01krdgeqcxet5s7t44vh8rt9mg",
            template={"parameters": {"title": "Welcome", "discount": 20}},
        )
        print(result.ready_for_admission, result.problems)
        ```
        """
        body = _parameter_operation_body(template, from_, reply_to, headers, brand_id=brand_id)
        body = to_wire(EmailBroadcastValidationRequest, body)
        return self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/validate", body, EmailBroadcastValidationResult, options)

    def preview(
        self,
        broadcast_id: str,
        *,
        contact_id: str | Omit = omit,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        validation: Literal["strict", "relaxed"] | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcastPreviewResult:
        """Render the broadcast's current published content for one contact,
        using its actual values and the inputs given here, without sending
        mail. Pass ``contact_id`` when the template reads contact data; the
        returned ``preview_fingerprint`` is what ``test`` repeats. Contact
        property fallbacks apply first. A missing value (a parameter with no
        value or contact data with no ``contact_id``) raises the 422 unless
        ``validation="relaxed"``, which renders it blank and lists it in
        ``problems``.

        ```python
        preview = client.broadcasts.preview(
            "eb_01krdgeqcxet5s7t44vh8rt9mg",
            template={"parameters": {"title": "Welcome", "discount": 20}},
            contact_id="con_01krdgeqcxet5s7t44vh8rt9mg",
        )
        print(preview.subject, preview.preview_fingerprint)
        ```
        """
        body = _parameter_operation_body(template, from_, reply_to, headers, contact_id, brand_id)
        if not isinstance(validation, Omit):
            body["validation"] = validation
        body = to_wire(EmailBroadcastPreviewRequest, body)
        return self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/preview", body, EmailBroadcastPreviewResult, options)

    def test(
        self,
        broadcast_id: str,
        *,
        contact_id: str | Omit = omit,
        to: str,
        preview_fingerprint: str,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailMessage:
        """Send the exact content a fresh preview rendered to one authorized
        member of your organization, never to the broadcast's audience. Repeat
        the preview's inputs and its ``preview_fingerprint``; if the
        publication, inputs or contact changed since, it raises a ``409``.
        Reuse one ``idempotency_key`` per intent so a retry sends once.

        ```python
        template = {"parameters": {"title": "Welcome", "discount": 20}}
        contact_id = "con_01krdgeqcxet5s7t44vh8rt9mg"
        preview = client.broadcasts.preview(
            "eb_01krdgeqcxet5s7t44vh8rt9mg", template=template, contact_id=contact_id
        )
        accepted = client.broadcasts.test(
            "eb_01krdgeqcxet5s7t44vh8rt9mg",
            template=template,
            contact_id=contact_id,
            to="member@example.com",
            preview_fingerprint=preview.preview_fingerprint,
            options={"idempotency_key": "broadcast-preview-intent-1"},
        )
        print(accepted.id, accepted.status)
        ```
        """
        body = _parameter_operation_body(template, from_, reply_to, headers, contact_id, brand_id)
        body["to"] = to
        body["preview_fingerprint"] = preview_fingerprint
        body = to_wire(EmailBroadcastTestRequest, body)
        if not options or not options.get("idempotency_key"):
            raise BirdError("broadcasts.test requires a nonempty caller idempotency_key")
        return self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/test", body, EmailMessage, options)


class AsyncBroadcasts(AsyncBroadcastsBase):
    """Async mirror of `Broadcasts`."""

    def __init__(self, client: AsyncAPIClient, defaults: EmailDefaults | None = None) -> None:
        super().__init__(client)
        self._defaults = defaults

    async def create(
        self,
        *,
        from_: EmailAddressInput | None = None,
        audience_id: str | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        template: str | None = None,
        reply_to: Sequence[EmailAddressInput] | None = None,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None = None,
        category: str | None = None,
        language: str | None = None,
        parameters: Mapping[str, Any] | None | Omit = omit,
        parameter_overrides: Mapping[str, Mapping[str, Any]] | None | Omit = omit,
        parameter_bindings: Mapping[str, str] | None | Omit = omit,
        parameter_binding_overrides: Mapping[str, Mapping[str, str]] | None | Omit = omit,
        send: bool | None = None,
        scheduled_at: str | datetime | None = None,
        automatic_seeding: Mapping[str, Any] | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Create a broadcast. See `Broadcasts.create`."""
        body = _create_body(
            from_, audience_id, template, reply_to, headers, tags, metadata,
            track_opens, track_clicks, ip_pool_id, category, send, scheduled_at,
            self._defaults, language, parameters, parameter_overrides, brand_id,
            automatic_seeding, parameter_bindings, parameter_binding_overrides, topic_id,
        )
        return await self._write("POST", "/v1/email/broadcasts", body, EmailBroadcast, options)

    async def update(
        self,
        broadcast_id: str,
        *,
        from_: EmailAddressInput | None = None,
        audience_id: str | None = None,
        brand_id: str | None | Omit = omit,
        topic_id: str | None | Omit = omit,
        template: EmailBroadcastTemplateUpdate | None | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | None = None,
        tags: Sequence[Mapping[str, str]] | None = None,
        metadata: Mapping[str, Any] | None = None,
        track_opens: bool | None = None,
        track_clicks: bool | None = None,
        ip_pool_id: str | None | Omit = omit,
        category: str | None = None,
        automatic_seeding: Mapping[str, Any] | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Change a draft or scheduled broadcast. See `Broadcasts.update`."""
        body = _update_body(
            from_, audience_id, template, reply_to, headers, tags, metadata,
            track_opens, track_clicks, ip_pool_id, category, brand_id,
            automatic_seeding, topic_id,
        )
        return await self._write(
            "PATCH",
            f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}",
            body,
            EmailBroadcast,
            options,
        )

    async def send(
        self,
        broadcast_id: str,
        *,
        scheduled_at: str | datetime | None = None,
        options: RequestOptions | None = None,
    ) -> EmailBroadcast:
        """Send a draft broadcast. See `Broadcasts.send`."""
        return await self._write(
            "POST",
            f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/send",
            _send_body(scheduled_at),
            EmailBroadcast,
            options,
        )

    async def validate(
        self,
        broadcast_id: str,
        *,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcastValidationResult:
        """Check a broadcast's inputs without saving. See `Broadcasts.validate`."""
        body = _parameter_operation_body(template, from_, reply_to, headers, brand_id=brand_id)
        body = to_wire(EmailBroadcastValidationRequest, body)
        return await self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/validate", body, EmailBroadcastValidationResult, options)

    async def preview(
        self,
        broadcast_id: str,
        *,
        contact_id: str | Omit = omit,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        validation: Literal["strict", "relaxed"] | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailBroadcastPreviewResult:
        """Render a broadcast for one contact. See `Broadcasts.preview`."""
        body = _parameter_operation_body(template, from_, reply_to, headers, contact_id, brand_id)
        if not isinstance(validation, Omit):
            body["validation"] = validation
        body = to_wire(EmailBroadcastPreviewRequest, body)
        return await self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/preview", body, EmailBroadcastPreviewResult, options)

    async def test(
        self,
        broadcast_id: str,
        *,
        contact_id: str | Omit = omit,
        to: str,
        preview_fingerprint: str,
        template: Mapping[str, Any] | None | Omit = omit,
        from_: EmailAddressInput | Omit = omit,
        reply_to: Sequence[EmailAddressInput] | None | Omit = omit,
        headers: Mapping[str, str] | Omit = omit,
        brand_id: str | None | Omit = omit,
        options: RequestOptions | None = None,
    ) -> EmailMessage:
        """Send a rendered test to one member. See `Broadcasts.test`."""
        body = _parameter_operation_body(template, from_, reply_to, headers, contact_id, brand_id)
        body["to"] = to
        body["preview_fingerprint"] = preview_fingerprint
        body = to_wire(EmailBroadcastTestRequest, body)
        if not options or not options.get("idempotency_key"):
            raise BirdError("broadcasts.test requires a nonempty caller idempotency_key")
        return await self._write("POST", f"/v1/email/broadcasts/{quote(broadcast_id, safe='')}/test", body, EmailMessage, options)
