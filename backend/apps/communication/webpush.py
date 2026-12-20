"""Web Push (RFC 8030) com criptografia ``aes128gcm`` (RFC 8291) e VAPID (RFC 8292).

Implementado com ``cryptography`` e ``PyJWT``, que já são dependências do projeto. O endpoint vem
do navegador; para evitar SSRF, só são aceitos endpoints HTTPS de serviços de push conhecidos.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings

#: Serviços de push dos navegadores (Chrome/Edge via FCM e WNS, Firefox, Safari).
ALLOWED_PUSH_HOSTS = (
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "web.push.apple.com",
    ".notify.windows.com",
    ".push.apple.com",
)
RECORD_SIZE = 4096
PUBLIC_KEY_BYTES = 65
AUTH_SECRET_BYTES = 16
TTL_SECONDS = 24 * 60 * 60
TIMEOUT_SECONDS = 10.0


def b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def endpoint_allowed(endpoint: str) -> bool:
    """Endpoint HTTPS de um serviço de push conhecido?"""
    parts = urlsplit(endpoint)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host or parts.port not in (None, 443):
        return False
    return any(host == h or (h.startswith(".") and host.endswith(h)) for h in ALLOWED_PUSH_HOSTS)


def _hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()[:length]


def _public_bytes(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def encrypt(payload: bytes, p256dh: str, auth: str, *, salt: bytes | None = None) -> bytes:
    """Cifra a mensagem para a assinatura do navegador (um registro ``aes128gcm``)."""
    ua_public = b64url_decode(p256dh)
    auth_secret = b64url_decode(auth)
    if len(ua_public) != PUBLIC_KEY_BYTES or len(auth_secret) != AUTH_SECRET_BYTES:
        raise ValueError("Chaves da assinatura inválidas.")
    if len(payload) > RECORD_SIZE - 17 - 86:
        raise ValueError("Mensagem acima do limite do Web Push.")
    receiver = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    sender = ec.generate_private_key(ec.SECP256R1())
    as_public = _public_bytes(sender.public_key())
    shared = sender.exchange(ec.ECDH(), receiver)
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    salt = salt or os.urandom(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    ciphertext = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
    header = salt + struct.pack("!IB", RECORD_SIZE, len(as_public)) + as_public
    return header + ciphertext


@dataclass(frozen=True, slots=True)
class VapidKeys:
    public_key: str
    private_key: ec.EllipticCurvePrivateKey
    subject: str


def vapid_keys() -> VapidKeys | None:
    """Chaves VAPID configuradas (``VAPID_PRIVATE_KEY`` em base64url); ``None`` = push desligado."""
    raw = settings.VAPID_PRIVATE_KEY
    if not raw:
        return None
    private = ec.derive_private_key(int.from_bytes(b64url_decode(raw), "big"), ec.SECP256R1())
    return VapidKeys(b64url_encode(_public_bytes(private.public_key())), private, settings.VAPID_SUBJECT)


def vapid_header(endpoint: str, keys: VapidKeys) -> str:
    parts = urlsplit(endpoint)
    claims = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": keys.subject}
    token = jwt.encode(claims, keys.private_key, algorithm="ES256")
    return f"vapid t={token}, k={keys.public_key}"


class PushGoneError(Exception):
    """A assinatura expirou ou foi cancelada (404/410): deve ser removida."""


class PushProvider(Protocol):
    def send(self, endpoint: str, p256dh: str, auth: str, payload: bytes) -> None: ...


class WebPushProvider:
    """Envio direto ao serviço de push do navegador."""

    def __init__(self, keys: VapidKeys) -> None:
        self.keys = keys

    def send(self, endpoint: str, p256dh: str, auth: str, payload: bytes) -> None:
        if not endpoint_allowed(endpoint):
            raise PushGoneError("Endpoint fora da lista de serviços de push.")
        body = encrypt(payload, p256dh, auth)
        request = urllib.request.Request(  # noqa: S310 (endpoint validado por endpoint_allowed)
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": vapid_header(endpoint, self.keys),
                "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream",
                "TTL": str(TTL_SECONDS),
                "Urgency": "normal",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):  # noqa: S310
                return
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                raise PushGoneError(str(exc.code)) from None
            raise


def push_provider() -> PushProvider | None:
    """Provedor de push em uso; ``None`` quando as chaves VAPID não estão configuradas."""
    keys = vapid_keys()
    return WebPushProvider(keys) if keys else None


def keys_valid(p256dh: str, auth: str) -> bool:
    """As chaves da assinatura têm o tamanho esperado (65 e 16 bytes)?"""
    try:
        return len(b64url_decode(p256dh)) == PUBLIC_KEY_BYTES and len(b64url_decode(auth)) == AUTH_SECRET_BYTES
    except ValueError:
        return False
