from django.urls import include, path

urlpatterns = [path("", include("frontend.web.urls"))]
