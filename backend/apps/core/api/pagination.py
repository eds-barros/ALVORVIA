"""Paginação padrão da API (estrutura-apps §6)."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import inline_serializer
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Paginação por página: 25 itens por padrão, no máximo 100."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


def paginated_schema(name: str, item: type[serializers.BaseSerializer[Any]]) -> serializers.Serializer:  # type: ignore[type-arg]
    """Esquema OpenAPI da resposta de ``StandardPagination`` em ``APIView`` (sem ``GenericAPIView``)."""
    return inline_serializer(
        name=name,
        fields={
            "count": serializers.IntegerField(),
            "next": serializers.URLField(allow_null=True),
            "previous": serializers.URLField(allow_null=True),
            "results": item(many=True),
        },
    )
