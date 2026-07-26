from django.urls import path

from frontend.web import views

app_name = "web"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("compare/", views.compare, name="compare"),
    path("vehicle/", views.vehicle, name="vehicle"),
    path("purchases/new/", views.add_purchase, name="add_purchase"),
    path("data-management/", views.data_management, name="data_management"),
    path("health/", views.health, name="health")
]
