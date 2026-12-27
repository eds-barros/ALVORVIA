"""Rotas de ``/api/v1/people/`` (somente nos hosts dos tenants)."""

from django.urls import path

from apps.people.api import my_data_views as my
from apps.people.api import search, views

app_name = "people"

urlpatterns = [
    path("", views.PersonListView.as_view(), name="people"),
    path("search/", search.GlobalSearchView.as_view(), name="search"),
    path("duplicates/", views.PersonDuplicatesView.as_view(), name="duplicates"),
    path("address-lookup/<str:postal_code>/", views.AddressLookupView.as_view(), name="address-lookup"),
    path("students/", views.StudentListView.as_view(), name="students"),
    path("students/<uuid:student_id>/", views.StudentDetailView.as_view(), name="student-detail"),
    path("students/<uuid:student_id>/guardians/", views.StudentGuardiansView.as_view(), name="student-guardians"),
    path(
        "students/<uuid:student_id>/accommodations/",
        views.StudentAccommodationsView.as_view(),
        name="student-accommodations",
    ),
    path("students/<uuid:student_id>/pickups/", views.StudentPickupsView.as_view(), name="student-pickups"),
    path("guardianships/<uuid:link_id>/", views.GuardianshipDetailView.as_view(), name="guardianship-detail"),
    path("accommodations/<uuid:item_id>/", views.AccommodationDetailView.as_view(), name="accommodation-detail"),
    path("pickups/<uuid:item_id>/", views.PickupDetailView.as_view(), name="pickup-detail"),
    path("special-needs/<uuid:need_id>/", views.SpecialNeedDetailView.as_view(), name="special-need-detail"),
    path("teachers/", views.TeacherListView.as_view(), name="teachers"),
    path("teachers/<uuid:teacher_id>/", views.TeacherDetailView.as_view(), name="teacher-detail"),
    path("staff/", views.StaffListView.as_view(), name="staff"),
    path("staff/<uuid:staff_id>/", views.StaffDetailView.as_view(), name="staff-detail"),
    path("change-requests/", my.ChangeRequestListView.as_view(), name="change-requests"),
    path("change-requests/summary/", my.ChangeRequestSummaryView.as_view(), name="change-requests-summary"),
    path("change-requests/<uuid:request_id>/", my.ChangeRequestDetailView.as_view(), name="change-request"),
    path(
        "change-requests/<uuid:request_id>/approve/",
        my.ChangeRequestApproveView.as_view(),
        name="change-request-approve",
    ),
    path(
        "change-requests/<uuid:request_id>/reject/", my.ChangeRequestRejectView.as_view(), name="change-request-reject"
    ),
    path("portal/", my.MyDataListView.as_view(), name="my-data-list"),
    path("portal/address-lookup/<str:postal_code>/", my.MyAddressLookupView.as_view(), name="my-address-lookup"),
    path("portal/changes/<uuid:request_id>/cancel/", my.MyChangeCancelView.as_view(), name="my-change-cancel"),
    path("portal/<uuid:person_id>/", my.MyDataDetailView.as_view(), name="my-data"),
    path("portal/<uuid:person_id>/contacts/", my.MyContactsView.as_view(), name="my-contacts"),
    path("portal/<uuid:person_id>/address/", my.MyAddressView.as_view(), name="my-address"),
    path(
        "portal/<uuid:person_id>/emergency-contacts/",
        my.MyEmergencyContactsView.as_view(),
        name="my-emergency-contacts",
    ),
    path("portal/<uuid:person_id>/changes/", my.MyChangeView.as_view(), name="my-change"),
    path("<uuid:person_id>/", views.PersonDetailView.as_view(), name="person-detail"),
    path("<uuid:person_id>/contacts/", views.PersonContactsView.as_view(), name="person-contacts"),
    path("<uuid:person_id>/addresses/", views.PersonAddressesView.as_view(), name="person-addresses"),
    path(
        "<uuid:person_id>/emergency-contacts/",
        views.PersonEmergencyContactsView.as_view(),
        name="person-emergency-contacts",
    ),
    path("<uuid:person_id>/wards/", views.PersonWardsView.as_view(), name="person-wards"),
    path("<uuid:person_id>/student/", views.PersonStudentView.as_view(), name="person-student"),
    path("<uuid:person_id>/teacher/", views.PersonTeacherView.as_view(), name="person-teacher"),
    path("<uuid:person_id>/staff/", views.PersonStaffView.as_view(), name="person-staff"),
    path("<uuid:person_id>/health/", views.PersonHealthView.as_view(), name="person-health"),
    path("<uuid:person_id>/health/read/", views.PersonHealthReadView.as_view(), name="person-health-read"),
    path("<uuid:person_id>/special-needs/", views.PersonSpecialNeedsView.as_view(), name="person-special-needs"),
    path("<uuid:person_id>/documents/", views.PersonDocumentsView.as_view(), name="person-documents"),
    path("<uuid:person_id>/photo/", views.PersonPhotoView.as_view(), name="person-photo"),
    path("documents/<uuid:item_id>/", views.PersonDocumentDetailView.as_view(), name="document-detail"),
    path("documents/<uuid:item_id>/versions/", views.PersonDocumentVersionsView.as_view(), name="document-versions"),
    path("documents/<uuid:item_id>/review/", views.PersonDocumentReviewView.as_view(), name="document-review"),
    path("documents/<uuid:item_id>/download/", views.PersonDocumentDownloadView.as_view(), name="document-download"),
    path("<uuid:person_id>/anonymize/", views.PersonAnonymizeView.as_view(), name="person-anonymize"),
]
