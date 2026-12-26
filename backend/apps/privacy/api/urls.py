"""Rotas de ``/api/v1/privacy/``."""

from django.urls import path, re_path

from apps.privacy.api import views as v

R = "requests/<uuid:request_id>"
FILE = r"(?P<request_id>[0-9a-f-]{36})/files/(?P<extension>pdf|json)/$"

urlpatterns = [
    path("requests/", v.RequestListView.as_view(), name="privacy-requests"),
    path("requests/summary/", v.RequestSummaryView.as_view(), name="privacy-requests-summary"),
    path(f"{R}/", v.RequestDetailView.as_view(), name="privacy-request"),
    path(f"{R}/start/", v.RequestStartView.as_view(), name="privacy-request-start"),
    path(f"{R}/report/", v.RequestReportView.as_view(), name="privacy-request-report"),
    path(f"{R}/erase/", v.RequestEraseView.as_view(), name="privacy-request-erase"),
    path(f"{R}/answer/", v.RequestAnswerView.as_view(), name="privacy-request-answer"),
    path(f"{R}/reject/", v.RequestRejectView.as_view(), name="privacy-request-reject"),
    re_path(rf"^requests/{FILE}", v.RequestFileView.as_view(), name="privacy-request-file"),
    path("terms/", v.TermListView.as_view(), name="privacy-terms"),
    path("terms/<uuid:term_id>/retire/", v.TermRetireView.as_view(), name="privacy-term-retire"),
    path("terms/<uuid:term_id>/consents/", v.TermConsentsView.as_view(), name="privacy-term-consents"),
    path("consents/<uuid:consent_id>/revoke/", v.ConsentRevokeView.as_view(), name="privacy-consent-revoke"),
    path("portal/", v.PortalPrivacyView.as_view(), name="privacy-portal"),
    path("portal/requests/", v.PortalRequestView.as_view(), name="privacy-portal-requests"),
    re_path(rf"^portal/requests/{FILE}", v.PortalFileView.as_view(), name="privacy-portal-file"),
    path("portal/consents/", v.PortalConsentView.as_view(), name="privacy-portal-consents"),
    path(
        "portal/consents/<uuid:consent_id>/revoke/",
        v.PortalConsentRevokeView.as_view(),
        name="privacy-portal-consent-revoke",
    ),
]
