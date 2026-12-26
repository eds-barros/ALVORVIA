"""Armazenamento de arquivos (ADR-0012): S3 em produção, disco local em desenvolvimento e testes.

Em ambos, o download é por URL temporária (≤ 5 min). No S3, é a URL pré-assinada do bucket. No disco
local, é uma URL da própria API com token assinado (``LocalStorage.read_token``).
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

from django.conf import settings
from django.core import signing

DOWNLOAD_TTL_SECONDS = 300
_SALT = "documents.local-download"


class FileStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def read(self, key: str) -> bytes: ...

    def download_url(self, key: str, filename: str, content_type: str) -> str: ...

    def delete(self, key: str) -> None: ...

    def scan_verdict(self, key: str) -> str | None:
        """Resultado da varredura antimalware: ``clean``, ``infected`` ou ``None`` (ainda não)."""
        ...


class S3Storage:
    """Bucket privado com SSE-KMS; a varredura é a do GuardDuty Malware Protection for S3 (tag no objeto)."""

    def __init__(self) -> None:
        import boto3

        self.bucket = settings.DOCUMENTS_BUCKET
        self.client: Any = boto3.client("s3", region_name=settings.DOCUMENTS_REGION)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        extra: dict[str, Any] = {"ServerSideEncryption": "aws:kms"}
        if settings.DOCUMENTS_KMS_KEY_ID:
            extra["SSEKMSKeyId"] = settings.DOCUMENTS_KMS_KEY_ID
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, **extra)

    def read(self, key: str) -> bytes:
        data: bytes = self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        return data

    def download_url(self, key: str, filename: str, content_type: str) -> str:
        url: str = self.client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ResponseContentType": content_type,
                "ResponseContentDisposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            },
            ExpiresIn=DOWNLOAD_TTL_SECONDS,
        )
        return url

    def delete(self, key: str) -> None:
        # O bucket é versionado: a versão anterior some pela regra de ciclo de vida (infra/storage).
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def scan_verdict(self, key: str) -> str | None:
        tags = self.client.get_object_tagging(Bucket=self.bucket, Key=key).get("TagSet", [])
        status = {t["Key"]: t["Value"] for t in tags}.get("GuardDutyMalwareScanStatus")
        if status == "NO_THREATS_FOUND":
            return "clean"
        if status == "THREATS_FOUND":
            return "infected"
        return None


class LocalStorage:
    """Disco local (desenvolvimento e testes). Sem varredura real: todo arquivo é liberado."""

    def __init__(self) -> None:
        self.root = Path(settings.DOCUMENTS_LOCAL_ROOT)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("Chave de armazenamento inválida.")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def download_url(self, key: str, filename: str, content_type: str) -> str:
        signed = signing.dumps({"k": key, "f": filename, "t": content_type}, salt=_SALT)
        # Base64url: o token vira um único segmento de URL aceito pelo BFF (sem ``:``).
        token = base64.urlsafe_b64encode(signed.encode()).decode().rstrip("=")
        return f"/api/v1/documents/files/{token}/"

    def read_token(self, token: str) -> tuple[bytes, str, str]:
        """Conteúdo, nome e tipo de um token válido; ``signing.BadSignature`` se inválido ou vencido."""
        try:
            signed = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
        except (ValueError, UnicodeDecodeError):
            raise signing.BadSignature("Token inválido.") from None
        data = signing.loads(signed, salt=_SALT, max_age=DOWNLOAD_TTL_SECONDS)
        return self._path(data["k"]).read_bytes(), data["f"], data["t"]

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def scan_verdict(self, key: str) -> str | None:
        return "clean"


def get_storage() -> FileStorage:
    if settings.DOCUMENTS_STORAGE == "s3":
        return S3Storage()
    return LocalStorage()
