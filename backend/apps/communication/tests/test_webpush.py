"""Web Push: criptografia aes128gcm (RFC 8291), VAPID (RFC 8292) e lista de serviços permitidos."""

from __future__ import annotations

import json
import struct

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.test import override_settings

from apps.communication import webpush
from apps.communication.webpush import _hkdf, _public_bytes, b64url_decode, b64url_encode

PRIVATE = b64url_encode((0x1234567890ABCDEF).to_bytes(32, "big"))


def _browser() -> tuple[ec.EllipticCurvePrivateKey, str, bytes, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    auth = b"0123456789abcdef"
    return key, b64url_encode(_public_bytes(key.public_key())), auth, b64url_encode(auth)


def _decrypt(body: bytes, key: ec.EllipticCurvePrivateKey, auth: bytes) -> bytes:
    """Decifra como o navegador faria (RFC 8291 §3.4), para conferir a cifragem."""
    salt, (record_size, id_len) = body[:16], struct.unpack("!IB", body[16:21])
    assert record_size == webpush.RECORD_SIZE
    as_public = body[21 : 21 + id_len]
    ua_public = _public_bytes(key.public_key())
    sender = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public)
    shared = key.exchange(ec.ECDH(), sender)
    ikm = _hkdf(auth, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    plain = AESGCM(cek).decrypt(nonce, body[21 + id_len :], None)
    assert plain.endswith(b"\x02")
    return plain[:-1]


def test_encrypt_roundtrip_and_validation() -> None:
    key, p256dh, auth, auth_b64 = _browser()
    payload = json.dumps({"title": "Reunião", "body": "Sexta"}).encode()
    body = webpush.encrypt(payload, p256dh, auth_b64)
    assert _decrypt(body, key, auth) == payload
    assert webpush.encrypt(payload, p256dh, auth_b64) != body  # chave efêmera e sal novos a cada envio
    with pytest.raises(ValueError, match="Chaves"):
        webpush.encrypt(payload, p256dh[:20], auth_b64)
    with pytest.raises(ValueError, match="limite"):
        webpush.encrypt(b"x" * 4000, p256dh, auth_b64)
    assert webpush.keys_valid(p256dh, auth_b64)
    assert not webpush.keys_valid(p256dh, "curto")
    assert not webpush.keys_valid("@@@", auth_b64)


@pytest.mark.parametrize(
    ("endpoint", "allowed"),
    [
        ("https://fcm.googleapis.com/fcm/send/abc", True),
        ("https://updates.push.services.mozilla.com/wpush/v2/abc", True),
        ("https://web.push.apple.com/abc", True),
        ("https://wns2-bl2p.notify.windows.com/w/?token=abc", True),
        ("http://fcm.googleapis.com/fcm/send/abc", False),
        ("https://fcm.googleapis.com:8443/x", False),
        ("https://evil.example.com/fcm.googleapis.com", False),
        ("https://notify.windows.com.evil.com/x", False),
        ("https://169.254.169.254/latest/meta-data", False),
    ],
)
def test_endpoint_allowlist(endpoint: str, allowed: bool) -> None:
    assert webpush.endpoint_allowed(endpoint) is allowed


@override_settings(VAPID_PRIVATE_KEY=PRIVATE, VAPID_SUBJECT="mailto:teste@example.com")
def test_vapid_header_is_signed_for_the_push_service_origin() -> None:
    keys = webpush.vapid_keys()
    assert keys is not None
    header = webpush.vapid_header("https://fcm.googleapis.com/fcm/send/abc", keys)
    token = header.split("t=")[1].split(",")[0]
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b64url_decode(keys.public_key))
    claims = jwt.decode(token, public, algorithms=["ES256"], audience="https://fcm.googleapis.com")
    assert claims["sub"] == "mailto:teste@example.com"
    assert header.endswith(f"k={keys.public_key}")
    assert isinstance(webpush.push_provider(), webpush.WebPushProvider)


@override_settings(VAPID_PRIVATE_KEY="")
def test_push_is_disabled_without_keys() -> None:
    assert webpush.vapid_keys() is None
    assert webpush.push_provider() is None


@override_settings(VAPID_PRIVATE_KEY=PRIVATE)
def test_provider_posts_encrypted_payload_and_maps_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error

    _, p256dh, _, auth_b64 = _browser()
    sent: list[object] = []

    class _Response:
        def __enter__(self) -> _Response:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def fake_urlopen(request: object, timeout: float) -> _Response:
        sent.append(request)
        return _Response()

    monkeypatch.setattr(webpush.urllib.request, "urlopen", fake_urlopen)
    provider = webpush.push_provider()
    assert provider is not None
    provider.send("https://fcm.googleapis.com/fcm/send/abc", p256dh, auth_b64, b"{}")
    request = sent[0]
    assert request.get_header("Content-encoding") == "aes128gcm"  # type: ignore[attr-defined]
    assert request.get_header("Authorization").startswith("vapid t=")  # type: ignore[attr-defined]

    with pytest.raises(webpush.PushGoneError):
        provider.send("https://evil.example.com/x", p256dh, auth_b64, b"{}")

    def gone(request: object, timeout: float) -> _Response:
        raise urllib.error.HTTPError("https://fcm.googleapis.com", 410, "Gone", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(webpush.urllib.request, "urlopen", gone)
    with pytest.raises(webpush.PushGoneError):
        provider.send("https://fcm.googleapis.com/fcm/send/abc", p256dh, auth_b64, b"{}")

    def boom(request: object, timeout: float) -> _Response:
        raise urllib.error.HTTPError("https://fcm.googleapis.com", 500, "Erro", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(webpush.urllib.request, "urlopen", boom)
    with pytest.raises(urllib.error.HTTPError):
        provider.send("https://fcm.googleapis.com/fcm/send/abc", p256dh, auth_b64, b"{}")
