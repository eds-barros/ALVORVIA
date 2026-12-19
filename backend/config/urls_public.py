"""Rotas do schema público: Console da Plataforma e autenticação.

``/healthz`` e ``/readyz`` são atendidas por ``apps.core.middleware.HealthCheckMiddleware``.
"""

from django.urls import URLPattern, URLResolver, include, path

urlpatterns: list[URLPattern | URLResolver] = [
    path("api/v1/auth/", include("apps.identity.api.urls")),
    path("api/v1/platform/", include("apps.platform.api.urls")),
]
