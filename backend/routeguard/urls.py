from django.contrib import admin
from django.urls import include, path, re_path
from routing import views as routing_views

handler404 = "routing.views.api_not_found_view"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("routing.urls")),
    re_path(r"^api/.*$", routing_views.api_not_found_view),
    re_path(r"^(?P<path>.*)$", routing_views.spa_fallback_view),
]
