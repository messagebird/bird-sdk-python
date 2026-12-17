<!-- The hero is served from bird.com so PyPI, pkg.go.dev, Packagist, and GitHub load the same file. -->
<a href="https://bird.com/docs/sdks/python">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://bird.com/images/sdks/readme-hero/python-dark.png">
    <img alt="Send email, SMS, and WhatsApp from Python: a Bird SDK code sample that sends an email and prints its ID with the status accepted" src="https://bird.com/images/sdks/readme-hero/python-light.png" width="100%">
  </picture>
</a>

<p align="center">
  <a href="https://bird.com/docs/get-started/quickstarts/python/email"><b>Quickstart</b></a> ·
  <a href="https://bird.com/docs/sdks/python"><b>SDK docs</b></a> ·
  <a href="https://bird.com/docs/api"><b>API reference</b></a>
</p>

<p align="center">
  Framework guides:
  <a href="https://bird.com/docs/get-started/quickstarts/python/django/email">Django</a> ·
  <a href="https://bird.com/docs/get-started/quickstarts/python/fastapi/email">FastAPI</a> ·
  <a href="https://bird.com/docs/get-started/quickstarts/python/flask/email">Flask</a>
</p>

# Bird Python SDK

The official Python SDK for the [Bird](https://bird.com) API. Send email, SMS, and WhatsApp, reply to customers in Apple Messages for Business, place voice calls, verify customers, look up phone numbers and email addresses, and publish Realtime events from one typed client, with a sync and an async version. Responses are typed models, and failures raise exceptions you catch by type, such as `RateLimitError`. Automatic retries reuse one [idempotency key](https://bird.com/docs/guides/idempotency), so a retried send is accepted only once. `Bird()` reads `BIRD_API_KEY` and picks the region from the key's prefix.

Requires Python 3.10+. The PyPI package is `messagebird-sdk`; the import package is `bird`.

## Install

```bash
pip install messagebird-sdk      # or: uv add messagebird-sdk
```

> This repository is a read-only release mirror tracking tagged releases. Code generation runs upstream, so `make generate` does not run from a clone here. See [CONTRIBUTING.md](https://github.com/messagebird/bird-sdk-python/blob/main/CONTRIBUTING.md).

## Quickstart

<!-- bird:snippet quickstart-email -->

```python
from bird import APIError, Bird

with Bird() as client:
    try:
        message = client.email.send(
            from_={"email": "onboarding@messagebird.dev", "name": "Bird"},
            to=["delivered@messagebird.dev"],
            subject="Hello from Bird",
            html="<p>My first Bird email.</p>",
        )
        print(message.id, message.status)
    except APIError as err:
        print("send failed:", err)
```

`api_key` and `base_url` fall back to the `BIRD_API_KEY` / `BIRD_BASE_URL` environment variables, so `Bird()` with no arguments works when they are set. Use the client as a context manager (`with Bird(...) as client:`) to close the underlying HTTP connection pool.

## Email

```python
# Send
message = client.email.send(from_="hi@example.com", to=["customer@example.com"], subject="Hi", text="hello")

# Fetch
message = client.email.get("em_01krd…")

# List (iterating the page auto-paginates across cursors)
for message in client.email.list(status="delivered"):
    print(message.id, message.status)
```

### Client-wide email defaults

Defaults fill any unset `send` field; a per-send value takes precedence.

```python
from bird import Bird

client = Bird(
    api_key="bk_eu1_...",
    email_defaults={"from_": "noreply@example.com", "reply_to": ["support@example.com"]},
)
client.email.send(to=["customer@example.com"], subject="Receipt", text="…")  # uses noreply@example.com
```

## WhatsApp

A send carries one kind of content: a template, or free-form `text`, `image`, `video`, `audio`, `sticker`, `document`, `location`, `interactive`, or `contact_cards`. Free-form content is deliverable only inside an open 24-hour customer service window, and sends require `from_` except for a Bird-managed template or a send to a group (`wag_…`). A group accepts only workspace-authored, non-authentication templates and does not accept `interactive` content.

```python
# Send a template
message = client.whatsapp.send(
    to="+12025550143",
    template="bird_otp",
    language="en",
    parameters={"code": "123456"},
)

# Send free-form text
message = client.whatsapp.send(
    to="+12025550143",
    from_="+12025550199",
    text={"body": "Your order has shipped."},
)

# Fetch
message = client.whatsapp.get("wam_01krd…")

# List (iterating the page auto-paginates across cursors)
for message in client.whatsapp.list(status=["delivered"]):
    print(message.id, message.status)
```

## Lookup

Every answer is billed. A phone number lookup bills once for the base answer plus once per **delivered** property; an email lookup bills once per answered address. Nothing is billed for a failed lookup or an unanswered property, so read `status` before you read a value.

```python
# What is this number? The base answer is always present and always billed.
number = client.lookup.phone_number(phone_number="+12025550143", type=["porting", "score"])
print(number.country_code, number.line_type)

# Only a block whose status is "ok" carries a value, and only that one is billed.
if number.score is not None and number.score.status == "ok":
    print(number.score.value)

# Is this address worth sending to? `result` is an open vocabulary, so fall back
# on delivery_confidence (0-100, always present) for a verdict you don't know.
address = client.lookup.email(email="aisha.khan@example.com")
print(address.result, address.delivery_confidence)
```

Lookups are POSTs, so the SDK's own retries already reuse one idempotency key. To make your own retry replay the stored answer instead of buying a second one, pass the same key yourself: `client.lookup.email(email="aisha.khan@example.com", options={"idempotency_key": "lookup-42"})`.

## Realtime

Every Realtime call is scoped to one Realtime app and authenticated with that app's own key and secret (separate from your Bird API key), configured once on the client. Calling a Realtime method without them raises `BirdError` before any request is sent.

```python
from bird import Bird

client = Bird(api_key="bk_eu1_...", realtime_key="rk_...", realtime_secret="rs_...")

# Publish one event to up to 100 channels
client.realtime.publish(
    "rap_01krd…",
    event="order-updated",
    channels=["orders", "orders-42"],
    data={"id": 42, "status": "shipped"},
    exclude_connection_id="81721.1907241",  # don't echo back to the client that acted
)

# Publish up to 10 events at once (each targets a single channel)
client.realtime.publish_batch(
    "rap_01krd…",
    events=[
        {"event": "order-created", "channel": "orders", "data": {"id": 1}},
        {"event": "order-updated", "channel": "orders", "data": {"id": 2}},
    ],
)

# Live channel state (a snapshot, not a paginated collection)
for channel in client.realtime.channels.list("rap_01krd…", prefix="presence-").data:
    print(channel.name)

channel = client.realtime.channels.get("rap_01krd…", "presence-lobby", include=["member_count"])
members = client.realtime.channels.members("rap_01krd…", "presence-lobby")

# Close every connection authenticated as this member
client.realtime.members.disconnect("rap_01krd…", "member:42")
```

## Webhooks

```python
# A Django view: request.body is the raw body Bird signed
import os

from bird import Bird, WebhookVerificationError
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt

client = Bird(webhook_secret=os.environ["BIRD_WEBHOOK_SECRET"])

@csrf_exempt
def bird_webhook(request):
    # Pass the RAW request body (bytes) and the request headers
    try:
        event = client.webhooks.unwrap(request.body, request.headers)
    except WebhookVerificationError:
        return HttpResponse(status=400)

    if event.root.type == "email.delivered":
        print("delivered:", event.root.data.email_id)
    return HttpResponse(status=200)
```

Manage endpoints with `client.webhooks.create(url=..., events=[...])`, `list`, `get`, `update`, `delete`, `test`, `replay`, `attempts`, and `rotate_secret`.

## Request fields

`client.broadcasts.update` accepts a typed `EmailBroadcastTemplateUpdate` object (imported from `bird`) in `template`, such as `template=EmailBroadcastTemplateUpdate(id="emt_…", language="en")`. Pass an empty `EmailBroadcastTemplateUpdate()` to send `{"template":{}}`, pass `None` to clear the template on a draft broadcast (scheduled broadcasts must keep a template), or omit the argument to keep the existing template.

`parameter_bindings` fills a template input for each recipient from their contact fields instead of a fixed value, and `parameter_binding_overrides` does the same per language. An empty `{}` clears that whole map. A non-empty `parameter_binding_overrides` entry for the template's default language is kept but not used.

```python
from bird import EmailBroadcastTemplateUpdate

client.broadcasts.update(
    "eb_01krdgeqcxet5s7t44vh8rt9mg",
    template=EmailBroadcastTemplateUpdate(
        parameter_bindings={"full_name": "{{ bird.contact.first_name }} {{ bird.contact.last_name }}"},
    ),
)
```

For nullable fields, `None` sends explicit JSON `null`, including inside objects and lists. Optional non-nullable keyword parameters treat `None` as omission. Import `omit` with `from bird import omit` to omit a nullable keyword argument; inside a dictionary, leave the key absent. Passing `None` for a non-nullable nested field raises `BirdError` before sending.

## Errors

Failures raise a typed exception rooted at `BirdError`. `APIError` covers request and transport failures, so a single `except APIError` handles both; `APIStatusError` carries the HTTP `status_code`. A successful response that does not match the SDK's model still returns: fields that fit keep their types, others keep the value the API sent, and missing fields read `None`. Pass `strict_response_validation=True` to the client to raise `APIResponseValidationError` instead, an `APIError` with `status_code` and `request_id`; a body that is not JSON, or not the JSON type the model needs, raises it in either mode, as does a page of results whose `data` list, rows or `next_cursor` cannot be read. A method that returns one page as a model, rather than iterating, also checks its `prev_cursor` and `refresh_cursor`. Only a `null` cursor means there is no page in that direction. When the Bird API sends the error, it also carries a readable `message`, a stable `code` such as `E01001`, and a `doc_url` to that code's page, which explains what went wrong and what to do. Every code is listed at [bird.com/docs/api/errors](https://bird.com/docs/api/errors). When a response has no code or docs link, such as one from a proxy, `code` and `doc_url` are `None`.

<!-- bird:snippet email.errors -->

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

Transient failures (timeouts, connection errors, 408, 429, and 5xx other than 501) retry automatically with jittered backoff that honors `Retry-After`; a mutation reuses one idempotency key across attempts. If a retryable response sets `Retry-After` to more than 8 seconds, the SDK raises that response's error immediately. `APIStatusError.retry_after` gives the requested wait in seconds for HTTP errors, including 429 and 503. See [Idempotency](https://bird.com/docs/guides/idempotency) for what a retry replays and when it runs again.

## Raw response

Reach the status, headers, and `request_id` alongside the parsed model:

```python
raw = client.email.with_raw_response.send(from_="hi@example.com", to=["customer@example.com"], subject="Hi", text="…")
print(raw.status_code, raw.request_id)
message = raw.parse()
```

## Async

`AsyncBird` mirrors `Bird` method-for-method: `await` each call and use `async for` over a list:

```python
import asyncio
from bird import AsyncBird

async def main() -> None:
    async with AsyncBird(api_key="bk_eu1_...") as client:
        await client.email.send(from_="hi@example.com", to=["customer@example.com"], subject="Hi", text="hello")
        async for message in client.email.list(status="delivered"):
            print(message.id)

asyncio.run(main())
```

## Configuration

| Option                             | Description                                                                                                                                                                                                             |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `api_key`                          | API key; falls back to `BIRD_API_KEY`.                                                                                                                                                                                  |
| `region` / `base_url`              | Region or explicit base URL. Precedence: `base_url`, then `BIRD_BASE_URL`, then `region`, then the region in the key prefix (`bk_eu1_…`).                                                                               |
| `timeout`, `max_retries`           | Request timeout and retry budget; overridable per call via `options`.                                                                                                                                                   |
| `webhook_secret`                   | Signing secret for `webhooks.unwrap`.                                                                                                                                                                                   |
| `realtime_key` / `realtime_secret` | Realtime app credentials, sent as `X-Realtime-Key` / `X-Realtime-Secret` on every `client.realtime` call.                                                                                                               |
| `email_defaults`                   | Client-wide `send` defaults.                                                                                                                                                                                            |
| `http_client`                      | Inject your own `httpx.Client` / `AsyncClient`.                                                                                                                                                                         |
| `client_cert` / `client_key`       | Paths of a PEM client certificate chain and its unencrypted key. Fall back to `BIRD_CLIENT_CERT` / `BIRD_CLIENT_KEY`. Presented on every request, and the region resolves to its mTLS endpoint. Not with `http_client`. |

`client.with_options(...)` derives a new client (reusing the connection pool); every method also takes a trailing `options` for per-call `timeout` / `max_retries` / `idempotency_key` / `extra_headers`.

## Escape hatch

Any endpoint outside the typed surface is reachable through the verb methods, with the same auth, retries, and idempotency:

<!-- bird:snippet client.verbs -->

```python
from bird import EmailMessage

message = client.get("/v1/email/messages/em_01krd...", cast_to=EmailMessage)
client.post("/v1/some/new/endpoint", body={"key": "value"})
```

## Design

The API request and response models are generated from the OpenAPI spec into `bird._generated`; this package is the hand-written idiomatic layer on top.

## Apple Messages quickstart

Use `client.amb.send` to reply to an open, customer-initiated conversation as a configured, connected business account. Set `BIRD_API_KEY` and `AMB_CONVERSATION_ID`, then run the [Apple Messages example](https://github.com/messagebird/bird-sdk-python/blob/main/examples/quickstart-amb.py). The key needs `amb:read`, `amb:write`, and `amb_management:read`.

The example sends a real reply. Verify the recipient and content before running it. `accepted` means queued; `sent` means Apple gateway acceptance, not device delivery or a read receipt. Request authentication with `client.amb.conversations.request_authentication` and read the result with `get_authentication`, or request Apple Pay with `request_payment` and inspect outcomes with `list_payments`. Invitation requests are not part of this public channel release.

## Client enrichment

Requests can include caller provenance and **configured model (self-reported)** for matched Claude Code and Gemini environments. Only known public model IDs/aliases or `other` are sent. Set `BIRD_CLIENT_ENRICHMENT=0` to opt out; `DO_NOT_TRACK` and `BIRD_TELEMETRY=0` also disable enrichment. Existing header options accept a per-request `Bird-Model` declaration or `Bird-Enrichment: 0` opt-out; model declarations are normalized before sending.

## Media library

Browse assets, organize folders, and inspect permitted references with the media-library resources. Upload files through the [HTTP API or CLI](https://bird.com/docs/guides/media-library), then use their IDs with the SDK. Deleting a library entry leaves its public URL serving.

See the [media-library example](https://github.com/messagebird/bird-sdk-python/blob/main/examples/quickstart-media-library.py).

## Flash Call

Flash Call verifies a phone number from the incoming caller number. Bird enables it per organization. Read Flash settings first, create one call, then check the recipient's digits. Preserve leading zeroes and keep the verification ID to recover a lost check response. Flash Call does not automatically switch to SMS or another passcode channel.

See [the Flash Call guide](https://bird.com/docs/guides/verify/flash-calls) for access, destination selection, spending limits, and the create/check flow.

Run the [Flash Call example](examples/quickstart-verify-flash-call.py) with `BIRD_API_KEY`, `BIRD_FLASH_PHONE` set to your own test number, and `BIRD_FLASH_IDEMPOTENCY_KEY` set to a unique key for this call. Retain that key and the time of the first creation request. Reuse the key with the same phone number only within three hours of that first request. Later retries or lost responses do not restart the window. After that deadline, even the same key can place another billable call: reconcile the original outcome by recipient and creation time before creating another call. Use a new key only for a deliberately requested new call. Run it again within the verification window with `BIRD_FLASH_CODE` set to the received caller number or suffix.
