from django.contrib.auth.models import User
from rest_framework import serializers

from .models import DriverProfile, RiskAlertLog, RouteAnalysis


class UserProfileSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="driver_profile.company_name", default="Spotter Fleet")
    phone = serializers.CharField(source="driver_profile.phone", default="", allow_blank=True)
    default_load_weight_lbs = serializers.IntegerField(source="driver_profile.default_load_weight_lbs", default=32000)
    email_alerts_enabled = serializers.BooleanField(source="driver_profile.email_alerts_enabled", default=True)
    alert_threshold = serializers.CharField(source="driver_profile.alert_threshold", default="High")

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "company_name",
            "phone",
            "default_load_weight_lbs",
            "email_alerts_enabled",
            "alert_threshold",
        ]


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    username = serializers.CharField(max_length=100, required=False, allow_blank=True)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=6, write_only=True)
    company_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="Spotter Fleet")
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    default_load_weight_lbs = serializers.IntegerField(min_value=0, max_value=120000, required=False, default=32000)
    email_alerts_enabled = serializers.BooleanField(required=False, default=True)
    alert_threshold = serializers.ChoiceField(
        choices=["Moderate", "High", "Severe", "No Travel"], required=False, default="High"
    )

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with this email already exists. Please sign in.")
        return email


class RouteAnalyzeRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=255)
    destination = serializers.CharField(max_length=255)
    origin_lat = serializers.FloatField(required=False, allow_null=True)
    origin_lng = serializers.FloatField(required=False, allow_null=True)
    destination_lat = serializers.FloatField(required=False, allow_null=True)
    destination_lng = serializers.FloatField(required=False, allow_null=True)
    departure_time = serializers.DateTimeField()
    load_weight_lbs = serializers.IntegerField(min_value=0, max_value=150000)
    sample_interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)
    alert_email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    auto_send_alert = serializers.BooleanField(required=False, default=True)


class RouteAnalysisSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = RouteAnalysis
        fields = [
            "id",
            "origin_name",
            "destination_name",
            "departure_time",
            "load_weight_lbs",
            "sample_interval_miles",
            "recommended_route_index",
            "shortest_route_index",
            "overall_max_risk",
            "data_source_summary",
            "created_at",
        ]


class RiskAlertLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskAlertLog
        fields = [
            "id",
            "analysis",
            "recipient_email",
            "subject",
            "risk_level",
            "trigger_type",
            "recommended_action",
            "safety_precautions",
            "body_text",
            "body_html",
            "delivery_status",
            "delivery_mode",
            "error_message",
            "sent_at",
        ]
