from __future__ import annotations

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.voice_verified_numbers_gen import AsyncVoiceVerifiedNumbers, VoiceVerifiedNumbers
from bird.resources.voice_destinations_gen import AsyncVoiceDestinations, VoiceDestinations
from bird.resources.voice_calls import AsyncVoiceCalls, VoiceCalls
from bird.resources.voice_legs import AsyncVoiceLegs, VoiceLegs
from bird.resources.voice_numbers_gen import AsyncVoiceNumbers, VoiceNumbers
from bird.resources.voice_ring_groups import AsyncVoiceRingGroups, VoiceRingGroups
from bird.resources.voice_settings_gen import AsyncVoiceSettingsResource, VoiceSettingsResource
from bird.resources.voice_session_credentials_gen import (
    AsyncVoiceSessionCredentials,
    VoiceSessionCredentials,
)
from bird.resources.voice_trunks import AsyncVoiceTrunks, VoiceTrunks
from bird.resources.voice_sip_users_gen import AsyncVoiceSipUsers, VoiceSipUsers
from bird.resources.voice_registrations_gen import AsyncVoiceRegistrations, VoiceRegistrations


class Voice:
    def __init__(self, client: SyncAPIClient) -> None:
        self.legs = VoiceLegs(client)
        self.trunks = VoiceTrunks(client)
        self.numbers = VoiceNumbers(client)
        self.settings = VoiceSettingsResource(client)
        self.verified_numbers = VoiceVerifiedNumbers(client)
        self.destinations = VoiceDestinations(client)
        self.session_credentials = VoiceSessionCredentials(client)
        self.calls = VoiceCalls(client)
        self.ring_groups = VoiceRingGroups(client)
        self.sip_users = VoiceSipUsers(client)
        self.registrations = VoiceRegistrations(client)


class AsyncVoice:
    def __init__(self, client: AsyncAPIClient) -> None:
        self.legs = AsyncVoiceLegs(client)
        self.trunks = AsyncVoiceTrunks(client)
        self.numbers = AsyncVoiceNumbers(client)
        self.settings = AsyncVoiceSettingsResource(client)
        self.verified_numbers = AsyncVoiceVerifiedNumbers(client)
        self.destinations = AsyncVoiceDestinations(client)
        self.session_credentials = AsyncVoiceSessionCredentials(client)
        self.calls = AsyncVoiceCalls(client)
        self.ring_groups = AsyncVoiceRingGroups(client)
        self.sip_users = AsyncVoiceSipUsers(client)
        self.registrations = AsyncVoiceRegistrations(client)
