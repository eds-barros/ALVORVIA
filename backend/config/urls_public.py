"""Rotas do schema público: Console da Plataforma e autenticação.

``/healthz`` e ``/readyz`` são atendidas por ``apps.core.middleware.HealthCheckMiddleware``.
"""

from django.urls import URLPattern, URLResolver, include, path

from apps.platform.api.tls import tls_check

urlpatterns: list[URLPattern | URLResolver] = [
    path("api/v1/auth/", include("apps.identity.api.urls")),
    path("api/v1/platform/", include("apps.platform.api.urls")),
    # Chamada só pelo proxy, na rede interna (ADR-0058).
    path("internal/tls-check", tls_check),
]
