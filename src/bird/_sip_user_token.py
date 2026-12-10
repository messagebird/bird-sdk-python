"""Sign SIP user token credentials for browsers and apps, with no request to Bird."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
import struct
import time
from datetime import datetime, timezone
from typing import TypedDict

from bird._exceptions import BirdError


class SipUserCredential(TypedDict):
    """What a browser or app connects to the WebRTC edge with: return it to the client as JSON."""

    wsUrl: str
    sipUri: str
    authId: str
    password: str
    expiresAt: str


_EXTERNAL_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_TRUNK_DOMAIN = re.compile(r"[a-z0-9-]+\.trunk\.([a-z0-9-]+(?:\.[a-z0-9-]+)+)")
_SIGNING_KEY = re.compile(r"bsk_([0-9]{1,5})_([A-Za-z0-9_-]{43})")


def sign_sip_user_token(
    *,
    secret: str,
    trunk_domain: str,
    external_id: str,
    lifetime_seconds: int = 3600,
) -> SipUserCredential:
    """Sign a SIP user token credential for a browser or app.

    It is pure crypto: no request is sent, so sign as many as you like. Sign only
    for an end user your backend has authenticated, with the external ID taken
    from your own session, because anyone holding the secret can sign for any
    external ID::

        credential = bird.sign_sip_user_token(
            secret=os.environ["BIRD_SIP_SIGNING_KEY"],
            trunk_domain="01kxp5bb9qf878642atrf0xy5r.trunk.eu1.sip.bird.com",
            external_id="agent-1042",
            lifetime_seconds=3600,
        )
        return JSONResponse(credential)

    ``secret`` is the signing key's secret as shown when the key was created,
    ``bsk_<key number>_<key>``, and ``lifetime_seconds`` is from 300 to 604800.
    Bird creates the SIP user on its first registration. ``external_id`` is signed
    in lowercase, so IDs that differ only by case are one SIP user: name it in
    lowercase everywhere else, such as in routing data.
    """
    if not isinstance(lifetime_seconds, int) or not 300 <= lifetime_seconds <= 604800:
        raise BirdError("lifetime_seconds must be an integer from 300 to 604800.")
    # Bird lowercases the SIP username before checking the password, so sign the lowercase form.
    external_id = external_id.lower() if isinstance(external_id, str) else ""
    if not _EXTERNAL_ID.fullmatch(external_id):
        raise BirdError(
            "external_id must be 1 to 64 letters, digits, '.', '_' or '-', "
            "starting with a letter or digit."
        )
    domain = trunk_domain.lower() if isinstance(trunk_domain, str) else ""
    match = _TRUNK_DOMAIN.fullmatch(domain)
    if not match:
        raise BirdError(
            "trunk_domain must be a trunk's SIP domain, like <id>.trunk.eu1.sip.bird.com."
        )
    datacenter = match[1]
    parsed = _SIGNING_KEY.fullmatch(secret) if isinstance(secret, str) else None
    key_number = int(parsed[1]) if parsed else -1
    try:
        key = base64.urlsafe_b64decode(parsed[2] + "=") if parsed else b""
    except (binascii.Error, ValueError):
        key = b""
    if len(key) != 32 or not 0 <= key_number <= 65535:
        raise BirdError(
            "secret must be the signing key's secret as shown when it was created: "
            "bsk_<key number>_<key>."
        )

    issued_at = int(time.time())
    expires_at = issued_at + lifetime_seconds
    claims = struct.pack(">BHII", 2, key_number, issued_at, expires_at)
    auth_id = base64.b32encode(claims).decode().rstrip("=").lower()
    mac = hmac.new(key, f"{domain}:{external_id}:{auth_id}".encode(), hashlib.sha256).digest()
    return {
        # The trunk's datacenter is the label after ".trunk."; its edge is webrtc.<datacenter>.
        "wsUrl": f"wss://webrtc.{datacenter}/u",
        "sipUri": f"sip:{external_id}@{domain}",
        "authId": auth_id,
        "password": base64.urlsafe_b64encode(mac[:15]).decode().rstrip("="),
        "expiresAt": datetime.fromtimestamp(expires_at, timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.000Z"
        ),
    }
