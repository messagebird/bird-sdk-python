"""Direct-callback OAuth host allowlist namespace: ``client.webhook_callbacks.oauth_hosts``."""

from __future__ import annotations

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.webhook_callbacks_oauth_hosts_gen import (
    AsyncWebhookCallbacksOauthHosts,
    WebhookCallbacksOauthHosts,
)


class WebhookCallbacks:
    """Direct-callback settings namespace. Reach it via ``client.webhook_callbacks``."""

    def __init__(self, client: SyncAPIClient) -> None:
        self.oauth_hosts = WebhookCallbacksOauthHosts(client)


class AsyncWebhookCallbacks:
    """Async direct-callback settings namespace. Reach it via ``client.webhook_callbacks``."""

    def __init__(self, client: AsyncAPIClient) -> None:
        self.oauth_hosts = AsyncWebhookCallbacksOauthHosts(client)
