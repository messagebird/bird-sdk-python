from __future__ import annotations

import subprocess
import sys

import enum
import re
import traceback
from typing import Literal, Optional, Union

import httpx
import pytest
import pydantic
import pydantic_core
import respx

from bird import APIError, APIResponseValidationError, AsyncBird, Bird, BirdError
from bird._generated import EmailMessage, EmailStatsBySendingDomainResponse, EsimCountryRequirements, WhatsAppMessage, WhatsAppMessageStatus

BASE = "https://eu1.platform.bird.com"
ID1 = "em_01krdgeqcxet5s7t44vh8rt9mg"


def _client(*, strict: bool = False) -> Bird:
    return Bird(api_key="bk_eu1_secret", max_retries=0, strict_response_validation=strict)


# `subject` arrives with the wrong type, so its value could appear in the message.
MISMATCH = {"id": ID1, "subject": ["secret-subject"]}


def _assert_mismatch(err: APIResponseValidationError, model: str) -> None:
    assert isinstance(err, APIError) and isinstance(err, BirdError)
    assert err.status_code == 200
    assert err.request_id == "req_7"
    assert f"response does not match {model}" in str(err)
    assert "subject: string_type" in str(err)
    assert "secret-subject" not in str(err)


@respx.mock
def test_strict_get_with_a_mismatched_body_raises_an_api_error() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(
        return_value=httpx.Response(200, json=MISMATCH, headers={"x-request-id": "req_7"})
    )
    with pytest.raises(APIResponseValidationError) as exc:
        _client(strict=True).email.get(ID1)
    _assert_mismatch(exc.value, "EmailMessage")


@respx.mock
def test_strict_a_mismatched_list_row_raises_an_api_error() -> None:
    respx.get(f"{BASE}/v1/email/messages").mock(
        return_value=httpx.Response(200, json={"data": [MISMATCH], "next_cursor": None}, headers={"x-request-id": "req_7"})
    )
    with pytest.raises(APIResponseValidationError) as exc:
        list(_client(strict=True).email.list())
    _assert_mismatch(exc.value, "EmailMessage")


@pytest.mark.parametrize("body", [b"[]", b"null", b"{}", b'{"data": null}', b'{"data": []}', b'{"data": [], "next_cursor": ""}', b'{"data": [], "next_cursor": 7}'])
@respx.mock
def test_a_list_body_that_is_not_a_page_raises_an_api_error(body: bytes) -> None:
    respx.get(f"{BASE}/v1/whatsapp/messages").mock(return_value=httpx.Response(200, content=body))
    with pytest.raises(APIResponseValidationError, match="not a page"):
        list(_client().whatsapp.list())


@respx.mock
async def test_strict_async_list_with_a_mismatched_row_raises_an_api_error() -> None:
    respx.get(f"{BASE}/v1/email/messages").mock(
        return_value=httpx.Response(200, json={"data": [MISMATCH], "next_cursor": None}, headers={"x-request-id": "req_7"})
    )
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0, strict_response_validation=True) as client:
        with pytest.raises(APIResponseValidationError) as exc:
            [row async for row in client.email.list()]
    _assert_mismatch(exc.value, "EmailMessage")


@respx.mock
def test_strict_raw_response_parse_raises_an_api_error() -> None:
    respx.post(f"{BASE}/v1/email/messages").mock(
        return_value=httpx.Response(200, json=MISMATCH, headers={"x-request-id": "req_7"})
    )
    raw = _client(strict=True).email.with_raw_response.send(from_="a@b.com", to=["c@d.com"], subject="Hi", text="x")
    with pytest.raises(APIResponseValidationError) as exc:
        raw.parse()
    _assert_mismatch(exc.value, "EmailMessage")


@respx.mock
def test_a_body_that_is_not_json_raises_an_api_error() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(
        return_value=httpx.Response(200, text="<html>gateway</html>", headers={"x-request-id": "req_7"})
    )
    with pytest.raises(APIResponseValidationError, match="not valid JSON"):
        _client().email.get(ID1)


@respx.mock
async def test_strict_async_get_with_a_mismatched_body_raises_an_api_error() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(
        return_value=httpx.Response(200, json=MISMATCH, headers={"x-request-id": "req_7"})
    )
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0, strict_response_validation=True) as client:
        with pytest.raises(APIResponseValidationError) as exc:
            await client.email.get(ID1)
    _assert_mismatch(exc.value, "EmailMessage")


def test_import_emits_no_warning() -> None:
    # A fresh interpreter, so the models load here rather than reusing this process's import.
    result = subprocess.run([sys.executable, "-W", "error::UserWarning", "-c", "import bird"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_a_field_named_like_a_pydantic_method_still_reads_its_value() -> None:
    doc = {"type": "object", "required": ["first_name"]}
    row = EsimCountryRequirements.model_validate({"country_code": "US", "schema_revision": "a" * 64, "schema": doc})
    assert row.schema == doc


@respx.mock
def test_strict_a_custom_validator_message_stays_out_of_the_error() -> None:
    class Strict(pydantic.BaseModel):
        token: str

        @pydantic.field_validator("token")
        @classmethod
        def _check(cls, value: str) -> str:
            raise pydantic_core.PydanticCustomError("token_rejected", "rejected {value}", {"value": value})

    respx.get(f"{BASE}/v1/things/1").mock(
        return_value=httpx.Response(200, json={"token": "secret-token"}, headers={"x-request-id": "req_7"})
    )
    with pytest.raises(APIResponseValidationError) as exc:
        _client(strict=True).get("/v1/things/1", cast_to=Strict)
    assert "token: token_rejected" in str(exc.value)
    assert "secret-token" not in str(exc.value)
    assert exc.value.request_id == "req_7"


@respx.mock
def test_an_empty_success_body_raises_when_a_model_is_requested() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(return_value=httpx.Response(200))
    with pytest.raises(APIResponseValidationError, match="not valid JSON"):
        _client().get(f"/v1/email/messages/{ID1}", cast_to=EsimCountryRequirements)


@respx.mock
def test_a_no_content_response_still_returns_none() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(204))
    assert _client().get("/v1/things/1", cast_to=EsimCountryRequirements) is None


WHATSAPP_ID = "wam_01krdgeqcxet5s7t44vh8rt9mg"


def _whatsapp_message(**fields: object) -> dict[str, object]:
    return {
        "id": WHATSAPP_ID,
        "direction": "outbound",
        "from": {"phone_number": "+14155552672"},
        "to": {"phone_number": "+14155552671"},
        "status": "failed",
        "created_at": "2026-07-08T12:00:00Z",
        **fields,
    }


@respx.mock
def test_a_list_with_one_malformed_row_still_returns_every_row() -> None:
    # The server once sent last_error without its required description and occurred_at.
    broken = _whatsapp_message(last_error={"code": "undeliverable"})
    respx.get(f"{BASE}/v1/whatsapp/messages").mock(
        return_value=httpx.Response(200, json={"data": [_whatsapp_message(), broken], "next_cursor": None})
    )
    rows = list(_client().whatsapp.list())
    assert [type(row) for row in rows] == [WhatsAppMessage, WhatsAppMessage]
    assert rows[1].status is WhatsAppMessageStatus.failed
    assert rows[1].from_.phone_number == "+14155552672"
    assert rows[1].last_error is not None
    assert rows[1].last_error.code == "undeliverable"
    assert rows[1].last_error.description is None


@respx.mock
def test_a_mismatched_body_keeps_valid_fields_typed_and_the_rest_as_sent() -> None:
    respx.get(f"{BASE}/v1/whatsapp/messages/{WHATSAPP_ID}").mock(
        return_value=httpx.Response(200, json=_whatsapp_message(status="read_by_everyone", note="new field"))
    )
    message = _client().whatsapp.get(WHATSAPP_ID)
    assert isinstance(message, WhatsAppMessage)
    assert message.status == "read_by_everyone"  # a status this SDK does not list
    assert message.direction == "outbound"
    assert message.model_extra == {"note": "new field"}
    assert message.model_dump(mode="json", by_alias=True, exclude_none=True, warnings=False)["from"] == {"phone_number": "+14155552672"}


@respx.mock
def test_a_missing_required_field_reads_none() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(return_value=httpx.Response(200, json={"id": ID1}))
    message = _client().email.get(ID1)
    assert isinstance(message, EmailMessage)
    assert message.id == ID1
    assert message.subject is None


@respx.mock
async def test_async_raw_response_parse_is_lenient_too() -> None:
    respx.post(f"{BASE}/v1/email/messages").mock(return_value=httpx.Response(202, json={"id": ID1}))
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0) as client:
        raw = await client.email.with_raw_response.send(from_="a@b.com", to=["c@d.com"], subject="Hi", text="x")
    assert raw.parse().id == ID1


@respx.mock
def test_a_body_of_the_wrong_json_type_still_raises() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(
        return_value=httpx.Response(200, json=["not", "a", "message"], headers={"x-request-id": "req_7"})
    )
    with pytest.raises(APIResponseValidationError) as exc:
        _client().email.get(ID1)
    assert exc.value.request_id == "req_7"


@respx.mock
def test_with_options_carries_and_overrides_strictness() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(return_value=httpx.Response(200, json={"id": ID1}))
    strict = _client(strict=True)
    with pytest.raises(APIResponseValidationError):
        strict.with_options(max_retries=0).email.get(ID1)
    assert strict.with_options(strict_response_validation=False).email.get(ID1).id == ID1


@respx.mock
def test_a_bad_list_entry_leaves_its_neighbours_typed() -> None:
    reactions = [{"emoji": "👍", "from": {"phone_number": "+14155552671"}}, {"emoji": 7}]
    respx.get(f"{BASE}/v1/whatsapp/messages/{WHATSAPP_ID}").mock(
        return_value=httpx.Response(200, json=_whatsapp_message(reactions=reactions))
    )
    message = _client().whatsapp.get(WHATSAPP_ID)
    assert message.reactions is not None
    good, bad = message.reactions
    assert type(good).__name__ == "WhatsAppReaction"
    assert type(bad).__name__ == "WhatsAppReaction"
    assert bad.emoji == 7


@respx.mock
def test_a_loose_model_keeps_extras_out_of_fields_and_records_what_was_sent() -> None:
    respx.get(f"{BASE}/v1/whatsapp/messages/{WHATSAPP_ID}").mock(
        return_value=httpx.Response(200, json=_whatsapp_message(status=None, from_="not the sender"))
    )
    message = _client().whatsapp.get(WHATSAPP_ID)
    assert message.from_.phone_number == "+14155552672"
    assert message.model_extra == {"from_": "not the sender"}
    assert "status" in message.model_fields_set and message.status is None
    assert "last_error" not in message.model_fields_set


class _Rows(pydantic.RootModel[list[EmailMessage]]):
    pass


@pytest.mark.parametrize("body", [b'"oops"', b"null", b"{}"])
@respx.mock
def test_a_root_model_body_of_the_wrong_json_type_still_raises(body: bytes) -> None:
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, content=body))
    with pytest.raises(APIResponseValidationError):
        _client().get("/v1/things", cast_to=_Rows)


@respx.mock
def test_a_root_model_list_is_built_loosely() -> None:
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, json=[{"id": ID1}]))
    rows = _client().get("/v1/things", cast_to=_Rows)
    assert rows.root[0].id == ID1 and rows.root[0].subject is None


@respx.mock
async def test_async_with_options_carries_and_overrides_strictness() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(return_value=httpx.Response(200, json={"id": ID1}))
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0, strict_response_validation=True) as client:
        with pytest.raises(APIResponseValidationError):
            await client.with_options(max_retries=0).email.get(ID1)
        assert (await client.with_options(strict_response_validation=False).email.get(ID1)).id == ID1


class _EmailKind(str, enum.Enum):
    email = "email"


class _EmailSource(pydantic.BaseModel):
    kind: _EmailKind
    email_id: str


class _BroadcastSource(pydantic.BaseModel):
    kind: Literal["broadcast"]
    broadcast_id: str


class _Holder(pydantic.BaseModel):
    source: Union[_EmailSource, _BroadcastSource]
    ids: Union[list[int], str]
    count: int


@pytest.mark.parametrize(
    ("source", "variant"),
    [
        ({"kind": "email", "email_id": 7}, _EmailSource),  # one-value enum tag
        ({"kind": "broadcast", "broadcast_id": 7}, _BroadcastSource),  # literal tag
        ({"kind": "new_kind", "broadcast_id": 7}, _BroadcastSource),  # no tag matches: most shared keys
    ],
)
@respx.mock
def test_a_mismatched_union_member_keeps_its_variant(source: dict[str, object], variant: type) -> None:
    respx.get(f"{BASE}/v1/things/1").mock(
        return_value=httpx.Response(200, json={"source": source, "ids": [1, "x"], "count": 3})
    )
    holder = _client().get("/v1/things/1", cast_to=_Holder)
    assert type(holder.source) is variant
    assert holder.ids == [1, "x"]
    assert holder.count == 3


class _OptionalRows(pydantic.RootModel[Optional[list[EmailMessage]]]):
    pass


@respx.mock
def test_an_optional_list_root_is_built_loosely() -> None:
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, json=[{"id": ID1}]))
    rows = _client().get("/v1/things", cast_to=_OptionalRows)
    assert rows.root is not None and rows.root[0].id == ID1


def test_the_import_filter_matches_both_pydantic_wordings() -> None:
    from bird._import_warnings import SCHEMA_SHADOW_WARNING as _SCHEMA_SHADOW_WARNING

    for message in (
        'Field name "schema" in "EsimCountryRequirements" shadows an attribute in parent "BaseModel"',
        'Field name "schema" shadows an attribute in parent "BaseModel"; ',
    ):
        assert re.match(_SCHEMA_SHADOW_WARNING, message)


@respx.mock
def test_a_strict_error_traceback_does_not_quote_the_response() -> None:
    respx.get(f"{BASE}/v1/email/messages/{ID1}").mock(return_value=httpx.Response(200, json=MISMATCH))
    with pytest.raises(APIResponseValidationError) as exc:
        _client(strict=True).email.get(ID1)
    rendered = "".join(traceback.format_exception(exc.value))
    assert "subject" in rendered and "secret-subject" not in rendered


class _Existing(pydantic.BaseModel):
    esim_id: str
    order_id: Optional[str]
    status: Literal["active"]


class _New(pydantic.BaseModel):
    esim_id: Optional[str]
    order_id: str
    status: Literal["active"]


class _Subscription(pydantic.RootModel[Union[_Existing, _New]]):
    pass


@pytest.mark.parametrize(
    ("body", "variant"),
    [({"esim_id": "e1", "order_id": None, "status": "paused"}, _Existing), ({"esim_id": None, "order_id": "o1", "status": "paused"}, _New)],
)
@respx.mock
def test_an_untagged_union_picks_the_variant_its_nulls_allow(body: dict[str, object], variant: type) -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    subscription = _client().get("/v1/things/1", cast_to=_Subscription)
    assert type(subscription.root) is variant
    assert subscription.root.status == "paused"


class _Mailbox(pydantic.BaseModel):
    mailbox_id: str = pydantic.Field(validation_alias="mailboxId")
    status: Literal["active"]


@respx.mock
def test_a_validation_alias_is_read_in_a_loose_build() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={"mailboxId": "mb_1", "status": "gone"}))
    mailbox = _client().get("/v1/things/1", cast_to=_Mailbox)
    assert mailbox.mailbox_id == "mb_1" and mailbox.status == "gone"


@respx.mock
def test_api_response_still_takes_two_arguments() -> None:
    from bird import APIResponse

    raw = APIResponse(httpx.Response(200, json={"id": ID1}), EmailMessage)
    assert raw.parse().id == ID1


class _OpenKind(str, enum.Enum):
    card = "card"


class _CardPayment(pydantic.BaseModel):
    type: Literal["card"]
    kind: Union[_OpenKind, str]
    last4: str


class _BankPayment(pydantic.BaseModel):
    type: Literal["bank"]
    kind: Union[_OpenKind, str]
    iban: str


class _Payment(pydantic.RootModel[Union[_CardPayment, _BankPayment]]):
    pass


@respx.mock
def test_an_open_enum_is_not_read_as_a_union_tag() -> None:
    body = {"type": "bank", "kind": "new_kind", "iban": 7}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    assert type(_client().get("/v1/things/1", cast_to=_Payment).root) is _BankPayment


class _Full(pydantic.BaseModel):
    kind: str
    note: str
    size: int


class _Slim(pydantic.BaseModel):
    size: int


class _Either(pydantic.RootModel[Union[_Slim, _Full]]):
    pass


@respx.mock
def test_a_null_does_not_hand_an_object_to_a_variant_declaring_fewer_of_its_keys() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(
        return_value=httpx.Response(200, json={"kind": "a", "note": None, "size": "big"})
    )
    either = _client().get("/v1/things/1", cast_to=_Either)
    assert type(either.root) is _Full and either.root.kind == "a"


class _Totals(pydantic.BaseModel):
    total: int


class _Counts(pydantic.RootModel[Union[_Totals, dict[str, int]]]):
    pass


@respx.mock
def test_a_map_variant_keeps_entries_no_model_declares() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={"sent": 3, "failed": "n/a"}))
    counts = _client().get("/v1/things/1", cast_to=_Counts)
    assert counts.root == {"sent": 3, "failed": "n/a"}


class _Route(pydantic.BaseModel):
    type: Literal["trunk"]
    trunk_id: str


class _Leg(pydantic.BaseModel):
    route: Union[_Route, _Slim]


@pytest.mark.parametrize("tag", [["trunk"], {"kind": "trunk"}])
@respx.mock
def test_an_object_or_list_tag_is_kept_without_failing_the_page(tag: object) -> None:
    rows = [{"route": {"type": tag, "trunk_id": "tr_1"}}, {"route": {"type": "trunk", "trunk_id": "tr_2"}}]
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, json=rows))
    legs = _client().get("/v1/things", cast_to=pydantic.RootModel[list[_Leg]])
    assert legs.root[0].route.type == tag and legs.root[0].route.trunk_id == "tr_1"
    assert type(legs.root[1].route) is _Route
    with pytest.raises(APIResponseValidationError):
        _client(strict=True).get("/v1/things", cast_to=pydantic.RootModel[list[_Leg]])


class _RowList(pydantic.RootModel[list[_Totals]]):
    pass


class _RowsOrError(pydantic.RootModel[Union[_RowList, _Totals]]):
    pass


@respx.mock
def test_a_variant_wrapping_a_list_takes_a_list_body() -> None:
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, json=[{"total": "x"}, {"total": 2}]))
    result = _client().get("/v1/things", cast_to=_RowsOrError)
    assert type(result.root) is _RowList
    assert result.root.root[1] == _Totals(total=2)
    assert result.root.root[0].total == "x"


class _NamedCounts(pydantic.RootModel[dict[str, int]]):
    pass


class _WrappedTotals(pydantic.RootModel[_Totals]):
    pass


class _TotalsOrCounts(pydantic.RootModel[Union[_Totals, _NamedCounts]]):
    pass


class _WrappedOrMap(pydantic.RootModel[Union[dict[str, int], _WrappedTotals]]):
    pass


@respx.mock
def test_a_named_map_variant_is_judged_as_a_map() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={"sent": 3, "failed": "n/a"}))
    result = _client().get("/v1/things/1", cast_to=_TotalsOrCounts)
    assert type(result.root) is _NamedCounts and result.root.root == {"sent": 3, "failed": "n/a"}


@respx.mock
def test_a_wrapped_model_variant_is_judged_by_its_fields() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={"total": "many"}))
    result = _client().get("/v1/things/1", cast_to=_WrappedOrMap)
    assert type(result.root) is _WrappedTotals and result.root.root.total == "many"


class _CardOrBank(pydantic.RootModel[Union[_CardPayment, _BankPayment]]):
    pass


class _Settlement(pydantic.RootModel[Union[_Totals, _CardOrBank]]):
    pass


@respx.mock
def test_a_variant_wrapping_another_union_is_judged_by_its_members() -> None:
    body = {"type": "bank", "kind": "new_kind", "iban": 7}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    result = _client().get("/v1/things/1", cast_to=_Settlement)
    assert type(result.root) is _CardOrBank
    assert type(result.root.root) is _BankPayment and result.root.root.iban == 7


class _SubscriptionOrTotals(pydantic.RootModel[Union[_Subscription, _Totals]]):
    pass


@respx.mock
def test_a_named_union_variant_keeps_its_identifiable_branch() -> None:
    body = {"esim_id": "e1", "order_id": None, "status": "paused"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    result = _client().get("/v1/things/1", cast_to=_SubscriptionOrTotals)
    assert type(result.root) is _Subscription
    assert type(result.root.root) is _Existing and result.root.root.esim_id == "e1"


class _ExistingSim(pydantic.BaseModel):
    status: Literal["active"]
    esim_id: str
    order_id: Optional[str]
    size: int


class _NewSim(pydantic.BaseModel):
    status: Literal["active"]
    esim_id: Optional[str]
    order_id: str
    size: int


class _Sim(pydantic.RootModel[Union[_ExistingSim, _NewSim]]):
    pass


@respx.mock
def test_arms_sharing_a_tag_are_told_apart_by_their_nulls() -> None:
    # Both arms carry status "active"; the off-type size fails validation, and only
    # the nulls identify the second arm.
    body = {"status": "active", "esim_id": None, "order_id": "o1", "size": "big"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    result = _client().get("/v1/things/1", cast_to=_Sim)
    assert type(result.root) is _NewSim and result.root.order_id == "o1"


STATS_PATH = f"{BASE}/v1/email/stats/sending-domains"
LAST_PAGE = {"data": [], "next_cursor": None, "prev_cursor": None, "refresh_cursor": None}
MALFORMED_PAGES = [
    *({key: value for key, value in LAST_PAGE.items() if key != missing} for missing in LAST_PAGE),
    *({**LAST_PAGE, cursor: ""} for cursor in ("next_cursor", "prev_cursor", "refresh_cursor")),
    {**LAST_PAGE, "data": [None]},
    {**LAST_PAGE, "data": ["example.com"]},
]


@pytest.mark.parametrize("body", MALFORMED_PAGES)
@respx.mock
def test_a_single_page_read_without_its_page_shape_raises(body: dict[str, object]) -> None:
    respx.get(STATS_PATH).mock(return_value=httpx.Response(200, json=body, headers={"x-request-id": "req_7"}))
    with pytest.raises(APIResponseValidationError, match="not a page") as exc:
        _client().email.stats.by_sending_domain()
    assert exc.value.request_id == "req_7"


@pytest.mark.parametrize("body", MALFORMED_PAGES)
@respx.mock
async def test_an_async_single_page_read_without_its_page_shape_raises(body: dict[str, object]) -> None:
    respx.get(STATS_PATH).mock(return_value=httpx.Response(200, json=body))
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0) as client:
        with pytest.raises(APIResponseValidationError, match="not a page"):
            await client.email.stats.by_sending_domain()


@pytest.mark.parametrize("strict", [False, True])
@respx.mock
def test_a_page_model_read_through_cast_to_without_its_page_shape_raises(strict: bool) -> None:
    respx.get(STATS_PATH).mock(return_value=httpx.Response(200, json={"data": []}))
    with pytest.raises(APIResponseValidationError, match="not a page"):
        _client(strict=strict).get("/v1/email/stats/sending-domains", cast_to=EmailStatsBySendingDomainResponse)


@respx.mock
async def test_a_single_page_read_ending_with_null_cursors_is_a_complete_page() -> None:
    row = {"sending_domain": "example.com", "status": "unfamiliar"}
    respx.get(STATS_PATH).mock(return_value=httpx.Response(200, json={**LAST_PAGE, "data": [row]}))
    page = _client().email.stats.by_sending_domain()
    assert page.next_cursor is None and page.prev_cursor is None and page.refresh_cursor is None
    assert page.data[0].sending_domain == "example.com"
    async with AsyncBird(api_key="bk_eu1_secret", max_retries=0) as client:
        assert (await client.email.stats.by_sending_domain()).next_cursor is None


class _Series(pydantic.BaseModel):
    data: list[int]
    next_cursor: Optional[str]

    @pydantic.model_validator(mode="before")
    @classmethod
    def _bounded(cls, value: object) -> object:
        return {"next_cursor": None, **value} if isinstance(value, dict) else value


@respx.mock
def test_a_custom_page_shaped_cast_keeps_its_own_validation() -> None:
    respx.get(f"{BASE}/v1/things").mock(return_value=httpx.Response(200, json={"data": [1, 2]}))
    assert _client().get("/v1/things", cast_to=_Series).data == [1, 2]


class _NamedMailbox(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(populate_by_name=True, extra="allow")
    mailbox_id: str = pydantic.Field(alias="mailboxId")
    status: Literal["active"]


@pytest.mark.parametrize("key", ["mailboxId", "mailbox_id"])
@respx.mock
def test_a_loose_build_reads_every_spelling_the_model_accepts(key: str) -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={key: "mb_1", "status": "gone"}))
    mailbox = _client().get("/v1/things/1", cast_to=_NamedMailbox)
    assert mailbox.mailbox_id == "mb_1" and mailbox.status == "gone"
    assert not mailbox.model_extra


@respx.mock
def test_a_loose_build_prefers_the_alias_like_a_strict_parse() -> None:
    body = {"mailboxId": "mb_alias", "mailbox_id": "mb_name", "status": "gone"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    mailbox = _client().get("/v1/things/1", cast_to=_NamedMailbox)
    assert mailbox.mailbox_id == "mb_alias" and mailbox.model_extra == {"mailbox_id": "mb_name"}
    assert _NamedMailbox.model_validate({**body, "status": "active"}).mailbox_id == "mb_alias"


@respx.mock
def test_a_loose_build_does_not_read_a_field_name_the_model_refuses() -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={"mailbox_id": "mb_1", "status": "gone"}))
    mailbox = _client().get("/v1/things/1", cast_to=_Mailbox)
    assert mailbox.mailbox_id is None


class _ChoiceMailbox(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(populate_by_name=True, extra="allow")
    mailbox_id: str = pydantic.Field(validation_alias=pydantic.AliasChoices("mailboxId", "id"))
    status: Literal["active"]


@respx.mock
def test_a_loose_build_tries_alias_choices_in_order_like_a_strict_parse() -> None:
    body = {"id": "mb_second", "mailboxId": "mb_first", "mailbox_id": "mb_name"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={**body, "status": "gone"}))
    loose = _client().get("/v1/things/1", cast_to=_ChoiceMailbox)
    strict = _ChoiceMailbox.model_validate({**body, "status": "active"})
    assert loose.mailbox_id == strict.mailbox_id == "mb_first"


@pytest.mark.skipif(not hasattr(pydantic.ConfigDict, "__annotations__") or "validate_by_alias" not in pydantic.ConfigDict.__annotations__, reason="pydantic < 2.11")
@respx.mock
def test_a_loose_build_skips_an_alias_the_model_disables() -> None:
    class Mailbox(pydantic.BaseModel):
        model_config = pydantic.ConfigDict(validate_by_alias=False, validate_by_name=True, extra="allow")
        mailbox_id: str = pydantic.Field(alias="mailboxId")
        status: Literal["active"]

    body = {"mailboxId": "mb_alias", "mailbox_id": "mb_name"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={**body, "status": "gone"}))
    loose = _client().get("/v1/things/1", cast_to=Mailbox)
    assert loose.mailbox_id == Mailbox.model_validate({**body, "status": "active"}).mailbox_id == "mb_name"


class _ArmA(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(populate_by_name=True)
    kind_: Literal["a"] = pydantic.Field(alias="kind")
    status: int


class _ArmB(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(populate_by_name=True)
    kind_: Literal["b"] = pydantic.Field(alias="kind")
    status: int


class _ArmHolder(pydantic.BaseModel):
    item: Union[_ArmA, _ArmB]
    note: int


@respx.mock
def test_a_loose_union_reads_a_tag_sent_by_its_field_name() -> None:
    body = {"item": {"kind_": "b", "status": "unfamiliar"}, "note": "x"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json=body))
    holder = _client().get("/v1/things/1", cast_to=_ArmHolder)
    assert isinstance(holder.item, _ArmB) and holder.item.kind_ == "b"


class _PathMailbox(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="allow")
    mailbox_id: str = pydantic.Field(validation_alias=pydantic.AliasChoices(pydantic.AliasPath("mailbox", "id"), "id"))
    status: Literal["active"]


@pytest.mark.parametrize(
    "body",
    [{"mailbox": {"id": "mb_nested"}, "id": "mb_flat"}, {"mailbox": {"other": 1}, "id": "mb_flat"}, {"id": "mb_flat"}],
)
@respx.mock
def test_a_loose_build_follows_alias_paths_like_a_strict_parse(body: dict[str, object]) -> None:
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={**body, "status": "gone"}))
    loose = _client().get("/v1/things/1", cast_to=_PathMailbox)
    strict = _PathMailbox.model_validate({**body, "status": "active"})
    assert loose.mailbox_id == strict.mailbox_id
    assert loose.model_extra == strict.model_extra


@pytest.mark.skipif("validate_by_name" not in pydantic.ConfigDict.__annotations__, reason="pydantic < 2.11")
@respx.mock
def test_a_loose_build_honours_validate_by_name_over_populate_by_name() -> None:
    class Mailbox(pydantic.BaseModel):
        model_config = pydantic.ConfigDict(populate_by_name=True, validate_by_name=False, extra="allow")
        mailbox_id: Optional[str] = pydantic.Field(None, alias="mailboxId")
        status: Literal["active"]

    body = {"mailbox_id": "mb_name"}
    respx.get(f"{BASE}/v1/things/1").mock(return_value=httpx.Response(200, json={**body, "status": "gone"}))
    loose = _client().get("/v1/things/1", cast_to=Mailbox)
    assert loose.mailbox_id == Mailbox.model_validate({**body, "status": "active"}).mailbox_id is None


@pytest.mark.parametrize(
    ("extra", "expected_org", "expected_limit"),
    [({}, None, None), ({"organization_unlimited": True, "unlimited": False}, True, False)],
    ids=["pre-deploy-response", "with-flags"],
)
@respx.mock
def test_strict_workspace_quota_accepts_optional_unlimited_flags(
    extra: dict[str, bool], expected_org: bool | None, expected_limit: bool | None
) -> None:
    # During rollout or replay of a pre-deploy quota update, responses omit the new flags.
    quota: dict[str, object] = {
        "key": "email_mailboxes_max",
        "name": "Mailboxes",
        "description": "Maximum number of mailboxes.",
        "unit": "count",
        "label": "mailboxes",
        "type": "integer",
        "kind": "counted",
        "enforcement": "create",
        "maximum_value": 1000,
        "organization_limit": 5,
        "organization_source": "default",
        "workspace_limit": None,
        "limit": 5,
        "limit_source": "organization",
        "automatic_limit": None,
        "allocation_enabled": False,
        "usage": None,
        **extra,
    }
    respx.get(f"{BASE}/v1/workspace/quotas").mock(
        return_value=httpx.Response(200, json={"data": [quota], "configuration": "available"})
    )
    listed = _client(strict=True).workspace.quotas.list()
    assert len(listed.data) == 1
    assert listed.data[0].organization_unlimited is expected_org
    assert listed.data[0].unlimited is expected_limit
