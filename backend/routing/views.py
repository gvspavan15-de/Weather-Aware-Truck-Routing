from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.http import FileResponse, JsonResponse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .email_service import send_proactive_risk_email, should_send_alert
from .models import DriverProfile, RiskAlertLog, RouteAnalysis
from .serializers import (
    RegisterSerializer,
    RiskAlertLogSerializer,
    RouteAnalysisSummarySerializer,
    RouteAnalyzeRequestSerializer,
    UserProfileSerializer,
)
from .services import PRESET_HUBS, analyze_corridor, search_locations


def _get_or_create_profile(user: User) -> DriverProfile:
    profile, _ = DriverProfile.objects.get_or_create(user=user)
    return profile


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "ok": True,
            "service": "Spotter RouteGuard Weather-Aware Truck Routing API",
            "version": "1.0.0",
            "smtp_configured": settings.SMTP_CONFIGURED,
            "email_mode": "smtp" if settings.SMTP_CONFIGURED else "in_app_and_console",
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def register_view(request):
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"ok": False, "error": "Please review your registration details.", "fields": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    email = data["email"]
    full_name = (data.get("full_name") or "").strip()
    parts = full_name.split(" ", 1) if full_name else ["", ""]
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ""

    base_username = (data.get("username") or email.split("@")[0]).strip().replace(" ", "_")[:80] or "driver"
    username = base_username
    counter = 1
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base_username}_{counter}"
        counter += 1

    user = User.objects.create_user(
        username=username,
        email=email,
        password=data["password"],
        first_name=first_name,
        last_name=last_name,
    )
    DriverProfile.objects.create(
        user=user,
        company_name=data.get("company_name") or "Spotter Fleet",
        phone=data.get("phone") or "",
        default_load_weight_lbs=data.get("default_load_weight_lbs", 32000),
        email_alerts_enabled=data.get("email_alerts_enabled", True),
        alert_threshold=data.get("alert_threshold", "High"),
    )
    token, _ = Token.objects.get_or_create(user=user)
    return Response(
        {"ok": True, "token": token.key, "user": UserProfileSerializer(user).data},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    identifier = (request.data.get("email") or request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    if not identifier or not password:
        return Response(
            {"ok": False, "error": "Email/username and password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = None
    if "@" in identifier:
        matched = User.objects.filter(email__iexact=identifier).first()
        if matched:
            user = authenticate(username=matched.username, password=password)
    if user is None:
        user = authenticate(username=identifier, password=password)

    if user is None:
        return Response(
            {"ok": False, "error": "Invalid email or password. Please try again."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    _get_or_create_profile(user)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"ok": True, "token": token.key, "user": UserProfileSerializer(user).data})


@api_view(["POST"])
@permission_classes([AllowAny])
def logout_view(request):
    if request.user and request.user.is_authenticated:
        Token.objects.filter(user=request.user).delete()
    return Response({"ok": True, "message": "Signed out successfully."})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def profile_view(request):
    user = request.user
    profile = _get_or_create_profile(user)

    if request.method == "PATCH":
        data = request.data
        if "first_name" in data:
            user.first_name = str(data["first_name"])[:150]
        if "last_name" in data:
            user.last_name = str(data["last_name"])[:150]
        if "email" in data and str(data["email"]).strip():
            new_email = str(data["email"]).strip().lower()
            if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
                return Response(
                    {"ok": False, "error": "That email address is already registered to another account."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.email = new_email
        user.save()

        if "company_name" in data:
            profile.company_name = str(data["company_name"])[:120]
        if "phone" in data:
            profile.phone = str(data["phone"])[:40]
        if "default_load_weight_lbs" in data:
            try:
                profile.default_load_weight_lbs = max(0, min(150000, int(data["default_load_weight_lbs"])))
            except (TypeError, ValueError):
                pass
        if "email_alerts_enabled" in data:
            profile.email_alerts_enabled = bool(data["email_alerts_enabled"])
        if data.get("alert_threshold") in ("Moderate", "High", "Severe", "No Travel"):
            profile.alert_threshold = data["alert_threshold"]
        profile.save()

    return Response({"ok": True, "user": UserProfileSerializer(user).data})


@api_view(["GET"])
@permission_classes([AllowAny])
def location_search_view(request):
    query = request.GET.get("q", "")
    results = search_locations(query, limit=8)
    return Response({"ok": True, "results": results})


@api_view(["GET"])
@permission_classes([AllowAny])
def preset_hubs_view(request):
    return Response({"ok": True, "results": PRESET_HUBS})


@api_view(["POST"])
@permission_classes([AllowAny])
def analyze_route_view(request):
    serializer = RouteAnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"ok": False, "error": "Invalid trip parameters. Please verify origin, destination, date, and load weight.", "fields": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    params = serializer.validated_data
    try:
        analysis_data = analyze_corridor(
            origin_input=params["origin"],
            destination_input=params["destination"],
            departure_dt=params["departure_time"],
            load_weight_lbs=params["load_weight_lbs"],
            sample_interval_miles=int(params["sample_interval_miles"]),
            origin_lat=params.get("origin_lat"),
            origin_lng=params.get("origin_lng"),
            destination_lat=params.get("destination_lat"),
            destination_lng=params.get("destination_lng"),
        )
    except ValueError as exc:
        return Response({"ok": False, "error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response(
            {"ok": False, "error": f"Unable to compute routes right now: {exc}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    user = request.user if request.user and request.user.is_authenticated else None
    analysis_obj = RouteAnalysis.objects.create(
        user=user,
        origin_name=analysis_data["origin"]["name"],
        origin_lat=analysis_data["origin"]["lat"],
        origin_lng=analysis_data["origin"]["lng"],
        destination_name=analysis_data["destination"]["name"],
        destination_lat=analysis_data["destination"]["lat"],
        destination_lng=analysis_data["destination"]["lng"],
        departure_time=params["departure_time"],
        load_weight_lbs=params["load_weight_lbs"],
        sample_interval_miles=int(params["sample_interval_miles"]),
        recommended_route_index=analysis_data["recommended_route_index"],
        shortest_route_index=analysis_data["shortest_route_index"],
        overall_max_risk=analysis_data["overall_max_risk"],
        data_source_summary=", ".join(analysis_data["data_sources"]),
        payload=analysis_data,
    )

    alert_info = None
    explicit_email = (params.get("alert_email") or "").strip()
    recipient_email = explicit_email or (user.email if user else "")
    auto_send = params.get("auto_send_alert", True)
    threshold = "High"
    alerts_enabled = True
    if user:
        profile = _get_or_create_profile(user)
        threshold = profile.alert_threshold
        alerts_enabled = profile.email_alerts_enabled

    if auto_send and recipient_email and alerts_enabled and should_send_alert(analysis_data["overall_max_risk"], threshold):
        alert_log = send_proactive_risk_email(
            recipient_email=recipient_email,
            analysis_data=analysis_data,
            user=user,
            analysis_obj=analysis_obj,
            trigger_type="proactive_analysis",
            force=False,
        )
        if alert_log:
            alert_info = RiskAlertLogSerializer(alert_log).data

    return Response(
        {
            "ok": True,
            "analysis_id": analysis_obj.id,
            "data": analysis_data,
            "alert_triggered": alert_info,
        }
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def history_list_view(request):
    if request.user and request.user.is_authenticated:
        qs = RouteAnalysis.objects.filter(user=request.user)[:30]
    else:
        qs = RouteAnalysis.objects.filter(user__isnull=True)[:15]
    return Response({"ok": True, "results": RouteAnalysisSummarySerializer(qs, many=True).data})


@api_view(["GET", "DELETE"])
@permission_classes([AllowAny])
def history_detail_view(request, analysis_id: int):
    qs = RouteAnalysis.objects.filter(pk=analysis_id)
    if request.user and request.user.is_authenticated:
        obj = qs.filter(user=request.user).first() or qs.filter(user__isnull=True).first()
    else:
        obj = qs.filter(user__isnull=True).first()

    if obj is None:
        return Response(
            {"ok": False, "error": "Saved route analysis not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "DELETE":
        obj.delete()
        return Response({"ok": True, "message": "Route analysis removed."})

    return Response({"ok": True, "analysis_id": obj.id, "data": obj.payload})


@api_view(["GET"])
@permission_classes([AllowAny])
def alerts_list_view(request):
    if request.user and request.user.is_authenticated:
        qs = RiskAlertLog.objects.filter(user=request.user)[:40]
    else:
        qs = RiskAlertLog.objects.filter(user__isnull=True)[:20]
    return Response(
        {
            "ok": True,
            "smtp_configured": settings.SMTP_CONFIGURED,
            "results": RiskAlertLogSerializer(qs, many=True).data,
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def send_alert_view(request):
    analysis_id = request.data.get("analysis_id")
    recipient = (request.data.get("email") or "").strip()
    user = request.user if request.user and request.user.is_authenticated else None

    if not recipient and user:
        recipient = user.email
    if not recipient:
        return Response(
            {"ok": False, "error": "Please sign in or enter a recipient email address to send a safety alert."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not analysis_id:
        return Response(
            {"ok": False, "error": "Please run a route analysis first before sending a risk alert email."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    analysis_obj = RouteAnalysis.objects.filter(pk=analysis_id).first()
    if not analysis_obj:
        return Response(
            {"ok": False, "error": "Selected route analysis could not be found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    alert_log = send_proactive_risk_email(
        recipient_email=recipient,
        analysis_data=analysis_obj.payload,
        user=user,
        analysis_obj=analysis_obj,
        trigger_type="manual_prior_check",
        force=True,
    )
    return Response(
        {
            "ok": True,
            "message": f"Safety alert email processed for {recipient}.",
            "alert": RiskAlertLogSerializer(alert_log).data,
        }
    )


def api_not_found_view(request, exception=None):
    return JsonResponse(
        {"ok": False, "error": f"Endpoint '{request.path}' was not found.", "status_code": 404},
        status=404,
    )


def spa_fallback_view(request, path: str = ""):
    import mimetypes

    dist_dir = settings.FRONTEND_DIST_DIR.resolve()
    if path:
        candidate = (dist_dir / path).resolve()
        try:
            if candidate.is_relative_to(dist_dir) and candidate.is_file():
                content_type, _ = mimetypes.guess_type(str(candidate))
                return FileResponse(open(candidate, "rb"), content_type=content_type or "application/octet-stream")
        except ValueError:
            pass
    index_file = dist_dir / "index.html"
    if index_file.is_file():
        return FileResponse(open(index_file, "rb"), content_type="text/html; charset=utf-8")
    return JsonResponse(
        {
            "ok": True,
            "service": "Spotter RouteGuard API",
            "message": "Backend is running. Start the React frontend on http://localhost:5173 or build frontend/dist.",
        }
    )
