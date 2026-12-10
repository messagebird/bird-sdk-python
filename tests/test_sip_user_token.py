from __future__ import annotations

from typing import Any

import pytest

from bird import BirdError, sign_sip_user_token

# The test vector the SIP users guide published, which backend/internal/app/voice/sipusers/digest.go verifies.
KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"
VECTOR: dict[str, Any] = {
    "secret": "bsk_1_" + KEY,
    "trunk_domain": "01kxp5bb9qf878642atrf0xy5r.trunk.eu1.sip.bird.com",
    "external_id": "agent-1042",
}


def test_matches_the_published_vector(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("bird._sip_user_token.time.time", lambda: 1796115600.4)
    credential = sign_sip_user_token(
        **{
            **VECTOR,
            "trunk_domain": VECTOR["trunk_domain"].upper(),
            "external_id": VECTOR["external_id"].upper(),
        }
    )
    assert credential == {
        "wsUrl": "wss://webrtc.eu1.sip.bird.com/u",
        "sipUri": "sip:agent-1042@01kxp5bb9qf878642atrf0xy5r.trunk.eu1.sip.bird.com",
        "authId": "aiaac2yorsigwdu2ua",
        "password": "jEINv6Zx7rrz87_SW4mv",
        "expiresAt": "2026-12-01T10:00:00.000Z",
    }


@pytest.mark.parametrize(
    "override",
    [
        {"secret": "too-short"},
        {"secret": "bsk_1_" + "!" * 43},
        {"secret": KEY},
        {"secret": "bsk_65536_" + KEY},
        {"secret": "bsk__" + KEY},
        {"lifetime_seconds": 299},
        {"lifetime_seconds": 604801},
        {"trunk_domain": "sip.example.com"},
        {"external_id": ""},
        {"external_id": "agent 1042"},
        {"trunk_domain": VECTOR["trunk_domain"] + ":5061"},
        {"trunk_domain": "abc.trunk."},
        {"lifetime_seconds": 3600.0},
    ],
)
def test_refuses_invalid_params(override: dict[str, Any]) -> None:
    with pytest.raises(BirdError):
        sign_sip_user_token(**{**VECTOR, **override})
