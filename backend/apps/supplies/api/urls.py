"""Rotas do almoxarifado."""

from django.urls import path

from apps.supplies.api import views

urlpatterns = [
    path("items/", views.StockItemListView.as_view()),
    path("items/<uuid:item_id>/", views.StockItemView.as_view()),
    path("locations/", views.StockLocationListView.as_view()),
    path("locations/<uuid:location_id>/", views.StockLocationView.as_view()),
    path("stock/", views.StockView.as_view()),
    path("stock/minimum/", views.StockMinimumView.as_view()),
    path("movements/", views.StockMovementListView.as_view()),
    path("requests/", views.SupplyRequestListView.as_view()),
    path("requests/<uuid:request_id>/deliver/", views.SupplyDeliveryView.as_view()),
    path("requests/<uuid:request_id>/reject/", views.SupplyRejectionView.as_view()),
    path("my-requests/", views.MySupplyRequestListView.as_view()),
    path("my-requests/options/", views.MySupplyRequestOptionsView.as_view()),
    path("my-requests/<uuid:request_id>/cancel/", views.MySupplyRequestCancelView.as_view()),
]
