"""Entrega local de arquivos por token assinado (somente com ``DOCUMENTS_STORAGE=local``).

Em produção, o download vai direto ao S3 pela URL pré-assinada; esta rota responde 404.
"""

from __future__ import annotations

from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.core.exceptions import NotFoundError
from apps.documents.storage import LocalStorage


class LocalFileView(APIView):
    """O token (≤ 5 min) só é emitido depois da autorização do módulo dono."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["documents"], responses={200: bytes}, operation_id="documents_local_file")
    def get(self, request: Request, token: str) -> HttpResponse:
        if settings.DOCUMENTS_STORAGE != "local":
            raise NotFoundError("Recurso não encontrado.")
        try:
            data, filename, content_type = LocalStorage().read_token(token)
        except (signing.BadSignature, FileNotFoundError, ValueError):
            raise NotFoundError("Link vencido ou inválido.", code="download_link_invalid") from None
        response = HttpResponse(data, content_type=content_type)
        response["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(filename)}"
        response["X-Content-Type-Options"] = "nosniff"
        return response
