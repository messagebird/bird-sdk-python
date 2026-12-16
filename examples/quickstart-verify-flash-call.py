import os

from bird import Bird

phone = os.environ["BIRD_FLASH_PHONE"]
with Bird() as client:
    code = os.environ.get("BIRD_FLASH_CODE")
    if code:
        result = client.verify.flash_calls.check(to={"phone_number": phone}, code=code)
        print(result.success, result.reason)
    else:
        settings = client.verify.flash_calls.settings.get()
        print(settings.enabled, settings.countries, settings.spend_limit)
        if not settings.enabled:
            raise RuntimeError("Ask Bird to enable Flash Call for this organization.")
        idempotency_key = os.environ.get("BIRD_FLASH_IDEMPOTENCY_KEY")
        if not idempotency_key:
            raise RuntimeError(
                "Set BIRD_FLASH_IDEMPOTENCY_KEY to a unique key for this call and retain it for retries."
            )
        # Save the first request time with the key. Retry only within three hours
        # of that first request. Later retries or lost responses do not restart
        # the window. An expired key can place another billable call.
        # After the deadline, reconcile by recipient and creation time before creating again.
        verification = client.verify.flash_calls.create(
            to={"phone_number": phone}, options={"idempotency_key": idempotency_key}
        )
        print(verification.id, verification.flash_call)
        # Save the ID to recover status after a lost check response. Run again with
        # BIRD_FLASH_CODE set to the caller number or suffix, preserving leading zeroes.
