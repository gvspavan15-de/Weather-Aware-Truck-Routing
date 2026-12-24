from django.contrib import admin
from .models import DriverProfile, RiskAlertLog, RouteAnalysis


@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "company_name", "default_load_weight_lbs", "email_alerts_enabled", "alert_threshold")


@admin.register(RouteAnalysis)
class RouteAnalysisAdmin(admin.ModelAdmin):
    list_display = ("origin_name", "destination_name", "load_weight_lbs", "overall_max_risk", "created_at")
    list_filter = ("overall_max_risk", "sample_interval_miles")


@admin.register(RiskAlertLog)
class RiskAlertLogAdmin(admin.ModelAdmin):
    list_display = ("recipient_email", "risk_level", "subject", "delivery_status", "delivery_mode", "sent_at")
    list_filter = ("risk_level", "delivery_status", "delivery_mode")
