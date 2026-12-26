"""Paginação padrão da API (estrutura-apps §6)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiParameter, inline_serializer
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

PAGE_PARAMS = [
    OpenApiParameter("page", int, required=False),
    OpenApiParameter("page_size", int, required=False, description="Padrão 25, máximo 100"),
]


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


def paged(view: APIView, request: Request, items: Any, body: Callable[[list[Any]], Any], **extra: Any) -> Response:
    """Resposta paginada de uma consulta ou lista. ``body`` monta as linhas só da página pedida."""
    paginator = StandardPagination()
    page = paginator.paginate_queryset(items, request, view=view) or []
    response = paginator.get_paginated_response(body(page))
    response.data |= extra
    return response


class MappedQuery[M, T]:
    """Consulta de outro módulo, paginável sem expor o model: converte só as linhas da fatia pedida."""

    ordered = True

    def __init__(self, queryset: QuerySet[Any], convert: Callable[[M], T]) -> None:
        self._queryset, self._convert = queryset, convert

    def count(self) -> int:
        return self._queryset.count()

    def __getitem__(self, index: slice) -> list[T]:
        return [self._convert(row) for row in self._queryset[index]]
