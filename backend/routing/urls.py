from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_check, name="health"),
    path("auth/register/", views.register_view, name="register"),
    path("auth/login/", views.login_view, name="login"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("auth/me/", views.profile_view, name="profile"),
    path("locations/search/", views.location_search_view, name="location-search"),
    path("locations/presets/", views.preset_hubs_view, name="location-presets"),
    path("routes/analyze/", views.analyze_route_view, name="routes-analyze"),
    path("routes/history/", views.history_list_view, name="routes-history"),
    path("routes/history/<int:analysis_id>/", views.history_detail_view, name="routes-history-detail"),
    path("alerts/", views.alerts_list_view, name="alerts-list"),
    path("alerts/send/", views.send_alert_view, name="alerts-send"),
]
