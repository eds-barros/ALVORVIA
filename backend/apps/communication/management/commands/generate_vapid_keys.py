"""Gera um par de chaves VAPID (P-256) para o Web Push."""

from __future__ import annotations

from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
from django.core.management.base import BaseCommand

from apps.communication.webpush import b64url_encode


class Command(BaseCommand):
    help = "Gera VAPID_PRIVATE_KEY (segredo) e mostra a chave pública correspondente."

    def handle(self, *args: Any, **options: Any) -> None:
        key = ec.generate_private_key(ec.SECP256R1())
        private = key.private_numbers().private_value.to_bytes(32, "big")
        from cryptography.hazmat.primitives import serialization

        public = key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        self.stdout.write(f"VAPID_PRIVATE_KEY={b64url_encode(private)}")
        self.stdout.write(f"Chave pública: {b64url_encode(public)}")
