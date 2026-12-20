"""Rotas da comunicação (``/api/v1/communication/``)."""

from django.urls import path

from apps.communication.api import views

urlpatterns = [
    path("announcements/", views.AnnouncementListView.as_view()),
    path("announcements/<uuid:announcement_id>/", views.AnnouncementDetailView.as_view()),
    path("announcements/<uuid:announcement_id>/publish/", views.AnnouncementPublishView.as_view()),
    path("announcements/<uuid:announcement_id>/archive/", views.AnnouncementArchiveView.as_view()),
    path("announcements/<uuid:announcement_id>/recipients/", views.AnnouncementRecipientsView.as_view()),
    path("audience-preview/", views.AudiencePreviewView.as_view()),
    path("audience-options/", views.AudienceOptionsView.as_view()),
    path("inbox/", views.InboxView.as_view()),
    path("inbox/summary/", views.InboxSummaryView.as_view()),
    path("inbox/<uuid:announcement_id>/read/", views.InboxReadView.as_view()),
    path("inbox/<uuid:announcement_id>/acknowledge/", views.InboxAcknowledgeView.as_view()),
    path("preferences/", views.PreferencesView.as_view()),
    path("push/config/", views.PushConfigView.as_view()),
    path("push/subscriptions/", views.PushSubscriptionView.as_view()),
    path("templates/", views.TemplateListView.as_view()),
    path("templates/<uuid:template_id>/", views.TemplateDetailView.as_view()),
]
