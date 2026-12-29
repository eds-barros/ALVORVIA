"""Urlconf usado apenas para gerar o OpenAPI único (rotas do tenant + rotas do Console).

``python manage.py spectacular --urlconf config.urls_openapi --file ../docs/api/openapi.yaml``
"""

from django.urls import URLPattern, URLResolver, include, path

urlpatterns: list[URLPattern | URLResolver] = [
    path("api/v1/auth/", include("apps.identity.api.urls")),
    path("api/v1/access/", include("apps.access.api.urls")),
    path("api/v1/audit/", include("apps.audit.api.urls")),
    path("api/v1/institution/", include("apps.institution.api.urls")),
    path("api/v1/people/", include("apps.people.api.urls")),
    path("api/v1/documents/", include("apps.documents.api.urls")),
    path("api/v1/curriculum/", include("apps.curriculum.api.urls")),
    path("api/v1/communication/", include("apps.communication.api.urls")),
    path("api/v1/portal/", include("apps.portal.api.urls")),
    path("api/v1/imports/", include("apps.imports.api.urls")),
    path("api/v1/enrollment/", include("apps.enrollment.api.urls")),
    path("api/v1/academic/", include("apps.academic.api.urls")),
    path("api/v1/finance/", include("apps.finance.api.urls")),
    path("api/v1/privacy/", include("apps.privacy.api.urls")),
    path("api/v1/pedagogical/", include("apps.pedagogical.api.urls")),
    path("api/v1/scheduling/", include("apps.scheduling.api.urls")),
    path("api/v1/supplies/", include("apps.supplies.api.urls")),
    path("api/v1/webhooks/payments/", include("apps.finance.api.webhook_urls")),
    path("api/v1/webhooks/", include("apps.enrollment.api.webhook_urls")),
    path("api/v1/platform/", include("apps.platform.api.urls")),
]
