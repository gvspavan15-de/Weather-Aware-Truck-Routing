from django.contrib.auth.models import User
from django.db import models


class DriverProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="driver_profile")
    company_name = models.CharField(max_length=120, blank=True, default="Spotter Fleet")
    phone = models.CharField(max_length=40, blank=True, default="")
    default_load_weight_lbs = models.PositiveIntegerField(default=32000)
    email_alerts_enabled = models.BooleanField(default=True)
    alert_threshold = models.CharField(
        max_length=20,
        default="High",
        choices=[
            ("Moderate", "Moderate"),
            ("High", "High"),
            ("Severe", "Severe"),
            ("No Travel", "No Travel"),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.user.username} ({self.user.email})"


class RouteAnalysis(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="route_analyses")
    origin_name = models.CharField(max_length=255)
    origin_lat = models.FloatField()
    origin_lng = models.FloatField()
    destination_name = models.CharField(max_length=255)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()
    departure_time = models.DateTimeField()
    load_weight_lbs = models.PositiveIntegerField()
    sample_interval_miles = models.PositiveIntegerField(default=25)
    recommended_route_index = models.PositiveIntegerField(default=0)
    shortest_route_index = models.PositiveIntegerField(default=0)
    overall_max_risk = models.CharField(max_length=20, default="Low")
    data_source_summary = models.CharField(max_length=255, default="OSRM + Open-Meteo")
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.origin_name} -> {self.destination_name} ({self.load_weight_lbs} lb)"


class RiskAlertLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="risk_alerts")
    analysis = models.ForeignKey(RouteAnalysis, on_delete=models.SET_NULL, null=True, blank=True, related_name="alerts")
    recipient_email = models.EmailField()
    subject = models.CharField(max_length=255)
    risk_level = models.CharField(max_length=20)
    trigger_type = models.CharField(max_length=40, default="proactive_analysis")
    recommended_action = models.TextField(blank=True, default="")
    safety_precautions = models.JSONField(default=list)
    body_text = models.TextField()
    body_html = models.TextField(blank=True, default="")
    delivery_status = models.CharField(max_length=32, default="delivered")
    delivery_mode = models.CharField(max_length=32, default="smtp")
    error_message = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self) -> str:
        return f"[{self.risk_level}] {self.recipient_email} - {self.subject}"
