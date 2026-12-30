"""``client.whatsapp.numbers`` — the WhatsApp numbers this workspace can send from.

The generated base carries the number operations; this wrapper exists to nest
the business profile and the calling settings under them, so a caller reaches
them at ``client.whatsapp.numbers.profile`` and ``client.whatsapp.numbers.calling``
rather than more top-level resources.
"""

from __future__ import annotations

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.whatsapp_numbers_calling_gen import (
    AsyncWhatsappNumbersCalling,
    WhatsappNumbersCalling,
)
from bird.resources.whatsapp_numbers_gen import AsyncWhatsappNumbersBase, WhatsappNumbersBase
from bird.resources.whatsapp_numbers_profile_gen import (
    AsyncWhatsappNumbersProfile,
    WhatsappNumbersProfile,
)


class WhatsappNumbers(WhatsappNumbersBase):
    def __init__(self, client: SyncAPIClient) -> None:
        super().__init__(client)
        self.profile = WhatsappNumbersProfile(client)
        self.calling = WhatsappNumbersCalling(client)


class AsyncWhatsappNumbers(AsyncWhatsappNumbersBase):
    def __init__(self, client: AsyncAPIClient) -> None:
        super().__init__(client)
        self.profile = AsyncWhatsappNumbersProfile(client)
        self.calling = AsyncWhatsappNumbersCalling(client)
