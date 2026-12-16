"""The Verify product namespace: ``client.verify.verifications`` starts a
verification (sending a one-time passcode) and checks the passcode a recipient
submits.
"""

from __future__ import annotations

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.verify_flash_calls_gen import (
    AsyncVerifyFlashCallsBase,
    VerifyFlashCallsBase,
)
from bird.resources.verify_flash_calls_settings_gen import (
    AsyncVerifyFlashCallsSettings,
    VerifyFlashCallsSettings,
)
from bird.resources.verify_verifications_gen import (
    AsyncVerifyVerifications,
    VerifyVerifications,
)


class VerifyFlashCalls(VerifyFlashCallsBase):
    def __init__(self, client: SyncAPIClient) -> None:
        super().__init__(client)
        self.settings = VerifyFlashCallsSettings(client)


class AsyncVerifyFlashCalls(AsyncVerifyFlashCallsBase):
    def __init__(self, client: AsyncAPIClient) -> None:
        super().__init__(client)
        self.settings = AsyncVerifyFlashCallsSettings(client)


class Verify:
    """The Verify product namespace. Reach it via ``client.verify``."""

    def __init__(self, client: SyncAPIClient) -> None:
        self.verifications = VerifyVerifications(client)
        self.flash_calls = VerifyFlashCalls(client)


class AsyncVerify:
    """Async Verify namespace. Reach it via ``client.verify``."""

    def __init__(self, client: AsyncAPIClient) -> None:
        self.verifications = AsyncVerifyVerifications(client)
        self.flash_calls = AsyncVerifyFlashCalls(client)
