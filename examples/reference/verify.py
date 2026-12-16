"""Example source for the generated verify methods.

Each bird:snippet region is harvested for the docs site + README; the keys match
the surface catalog (verify.verifications.<leaf>). Hand-written and type-checked
(pyright includes examples/); nothing regenerates over it.
"""

from bird import Bird

client = Bird()


def verify_verifications_create() -> None:
    verification = client.verify.verifications.create(to={"phone_number": "+15551234567"})
    print(verification.id, verification.status)


def verify_verifications_check() -> None:
    result = client.verify.verifications.check(
        to={"phone_number": "+15551234567"}, code="123456"
    )
    print(result.success)


def verify_verifications_next_channel() -> None:
    verification = client.verify.verifications.next_channel(
        to={"phone_number": "+15551234567"}
    )
    print(verification.last_channel)


def verify_flash_calls_create() -> None:
    # Save a unique key and the first request time. Reuse the key for retries
    # within three hours of that first request. Later retries or lost responses
    # do not restart the window. An expired key can place another billable call.
    verification = client.verify.flash_calls.create(
        to={"phone_number": "+14155552671"}, options={"idempotency_key": "signup-flash-123"}
    )
    print(verification.id, verification.flash_call)


def verify_flash_calls_check() -> None:
    result = client.verify.flash_calls.check(to={"phone_number": "+14155552671"}, code="0042")
    print(result.success, result.reason)


def verify_flash_calls_settings_get() -> None:
    settings = client.verify.flash_calls.settings.get()
    print(settings.enabled, settings.countries, settings.spend_limit)


def verify_verifications_get() -> None:
    verification = client.verify.verifications.get("vrf_01krdgeqcxet5s7t44vh8rt9mg")
    print(verification.status, verification.flash_call)


def verify_verifications_list() -> None:
    # For an uncertain request at 10:00 UTC, include the preceding 120 seconds.
    # Iteration follows pagination. Do not filter by the last-used channel.
    for verification in client.verify.verifications.list(
        phone_number="+14155552671",
        created_after="2026-12-15T09:58:00Z",
        created_before="2026-12-15T10:01:00Z",
        limit=100,
    ):
        if any(entry.channel == "flash_call" for entry in verification.channels or []):
            print(verification.id, verification.status, verification.metadata)
    # Correlate candidates with saved metadata or events. An empty or ambiguous
    # result does not prove no call occurred. Reads can lag recent changes.


def verify_flash_calls_settings_update() -> None:
    # Use a key with verify_management:write. Omit the limit to keep it.
    settings = client.verify.flash_calls.settings.update(allowed_countries=["US"])
    print(settings.allowed_countries, settings.workspace_spend_limit)
