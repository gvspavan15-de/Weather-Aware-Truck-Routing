"""
Proactive Risk Alert Email Service.

Sends detailed weather & route safety alerts to the driver's registered email
address whenever upcoming High, Severe, or No Travel conditions are detected
or when the driver requests a prior risk check.

If SMTP credentials are configured in `.env`, sends real email via SMTP.
Otherwise safely uses Django's console backend AND logs the full HTML/text
email into `RiskAlertLog` so the user can inspect it in the Email Alerts UI
without any errors.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from .models import RiskAlertLog, RouteAnalysis
from .risk_engine import build_safety_precautions, risk_level_to_score


def should_send_alert(overall_max_risk: str, threshold: str = "High") -> bool:
    return risk_level_to_score(overall_max_risk) >= risk_level_to_score(threshold)


def send_proactive_risk_email(
    recipient_email: str,
    analysis_data: dict,
    user=None,
    analysis_obj: RouteAnalysis | None = None,
    trigger_type: str = "proactive_analysis",
    force: bool = False,
) -> RiskAlertLog | None:
    """Build and send a proactive safety alert email."""
    if not recipient_email:
        return None

    overall_risk = analysis_data.get("overall_max_risk", "Low")
    if not force and risk_level_to_score(overall_risk) < risk_level_to_score("High"):
        return None

    origin_name = analysis_data["origin"]["name"]
    dest_name = analysis_data["destination"]["name"]
    load_weight = analysis_data["load_weight_lbs"]
    departure_iso = analysis_data["departure_time_iso"]
    routes = analysis_data.get("routes", [])
    rec_idx = analysis_data.get("recommended_route_index", 0)
    short_idx = analysis_data.get("shortest_route_index", 0)
    rec_route = routes[rec_idx] if routes else None
    short_route = routes[short_idx] if routes else None
    worst_cp = analysis_data.get("worst_checkpoint")

    precautions = analysis_data.get("safety_precautions") or build_safety_precautions(
        overall_risk,
        rec_route["risk_summary"]["max_wind_mph"] if rec_route else 0.0,
        rec_route["risk_summary"]["max_rain_in_hr"] if rec_route else 0.0,
        rec_route["risk_summary"]["max_snow_in_hr"] if rec_route else 0.0,
        load_weight,
    )

    if rec_idx != short_idx and rec_route and short_route:
        recommended_action = (
            f"CHANGE ROUTE: Switch from {short_route['short_label']} "
            f"({short_route['distance_miles']} mi, max risk {short_route['risk_summary']['max_risk_level']}) "
            f"to {rec_route['name']} "
            f"({rec_route['distance_miles']} mi, max risk {rec_route['risk_summary']['max_risk_level']})."
        )
    elif rec_route and overall_risk == "No Travel":
        recommended_action = (
            "HOLD DISPATCH: Severe / No Travel conditions detected along all candidate routes. "
            "Wait for a safer weather window before departing."
        )
    elif rec_route:
        recommended_action = (
            f"Proceed with caution on {rec_route['name']} ({rec_route['distance_miles']} mi) "
            f"and monitor forecast updates before departure."
        )
    else:
        recommended_action = "Review route conditions before departure."

    subject = f"[{overall_risk.upper()} WEATHER ALERT] {origin_name.split(',')[0]} to {dest_name.split(',')[0]}"

    worst_line = ""
    if worst_cp:
        w = worst_cp.get("weather", {})
        worst_line = (
            f"Worst Checkpoint: {worst_cp.get('route_label', '')} at Mile {worst_cp.get('mile_marker', 0)} "
            f"({worst_cp.get('lat')}, {worst_cp.get('lng')}) | ETA: {worst_cp.get('eta_iso', '')} | "
            f"Wind: {w.get('wind_mph', 0)} mph, Rain: {w.get('rain_in_hr', 0)} in/hr, Snow: {w.get('snow_in_hr', 0)} in/hr"
        )

    route_lines = []
    for rt in routes:
        rs = rt["risk_summary"]
        tag = " [RECOMMENDED]" if rt["is_recommended"] else ""
        if rt["is_shortest"]:
            tag += " [SHORTEST]"
        route_lines.append(
            f"- {rt['name']}{tag}: {rt['distance_miles']} mi | {round(rt['duration_minutes'])} min | "
            f"Severe/NT: {rs['severe_plus_no_travel_miles']} mi | High: {rs['high_miles']} mi | "
            f"Avg Risk: {rs['average_risk_score']} | Safety Score: {rs['safety_score']}/100"
        )

    precaution_lines = [f"- {tip}" for tip in precautions]

    body_text = "\n".join(
        [
            "Spotter RouteGuard — Proactive Truck Weather & Route Risk Alert",
            "=" * 64,
            f"Alert Level: {overall_risk}",
            f"Trip: {origin_name} -> {dest_name}",
            f"Departure (UTC): {departure_iso}",
            f"Load Weight: {load_weight:,} lb",
            "",
            "RECOMMENDED ACTION:",
            recommended_action,
            "",
            worst_line,
            "",
            "ROUTE COMPARISON:",
            *route_lines,
            "",
            "SAFETY PRECAUTIONS:",
            *precaution_lines,
            "",
            "Stay safe on the road.",
            "— Spotter RouteGuard Automated Dispatch Monitor",
        ]
    )

    route_rows_html = "".join(
        f"""
        <tr style="border-bottom:1px solid #e2e8f0;{'background:#ecfdf5;' if rt['is_recommended'] else ''}">
          <td style="padding:8px 10px;font-weight:{'700' if rt['is_recommended'] else '500'};">
            {rt['name']}
            {'<span style="background:#059669;color:#fff;padding:2px 6px;border-radius:4px;font-size:11px;margin-left:6px;">SAFEST</span>' if rt['is_recommended'] else ''}
            {'<span style="background:#0284c7;color:#fff;padding:2px 6px;border-radius:4px;font-size:11px;margin-left:4px;">SHORTEST</span>' if rt['is_shortest'] else ''}
          </td>
          <td style="padding:8px 10px;text-align:right;">{rt['distance_miles']} mi</td>
          <td style="padding:8px 10px;text-align:right;">{round(rt['duration_minutes'])} min</td>
          <td style="padding:8px 10px;text-align:right;">{rt['risk_summary']['severe_plus_no_travel_miles']} mi</td>
          <td style="padding:8px 10px;text-align:right;">{rt['risk_summary']['high_miles']} mi</td>
          <td style="padding:8px 10px;text-align:right;font-weight:600;">{rt['risk_summary']['safety_score']}/100</td>
        </tr>
        """
        for rt in routes
    )

    precautions_html = "".join(f"<li style='margin-bottom:6px;'>{tip}</li>" for tip in precautions)
    banner_color = "#991b1b" if overall_risk == "No Travel" else "#dc2626" if overall_risk == "Severe" else "#ea580c"

    body_html = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:680px;margin:0 auto;color:#0f172a;border:1px solid #cbd5e1;border-radius:10px;overflow:hidden;">
      <div style="background:{banner_color};color:#fff;padding:18px 22px;">
        <div style="font-size:12px;letter-spacing:0.08em;text-transform:uppercase;opacity:0.9;">Spotter RouteGuard Proactive Safety Alert</div>
        <h2 style="margin:6px 0 0;font-size:20px;">{overall_risk} Weather Risk Detected</h2>
      </div>
      <div style="padding:20px 22px;">
        <p style="margin:0 0 12px;"><strong>Trip:</strong> {origin_name} &rarr; {dest_name}</p>
        <p style="margin:0 0 12px;"><strong>Departure:</strong> {departure_iso} &nbsp;|&nbsp; <strong>Load Weight:</strong> {load_weight:,} lb</p>
        <div style="background:#f8fafc;border-left:4px solid {banner_color};padding:12px 14px;border-radius:4px;margin:14px 0;">
          <strong>Recommended Action:</strong><br/>{recommended_action}
        </div>
        {f'<p style="font-size:13px;color:#334155;"><strong>{worst_line}</strong></p>' if worst_line else ''}
        <h3 style="font-size:15px;margin:18px 0 8px;">Route Comparison</h3>
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
          <thead>
            <tr style="background:#f1f5f9;text-align:left;">
              <th style="padding:8px 10px;">Route</th>
              <th style="padding:8px 10px;text-align:right;">Distance</th>
              <th style="padding:8px 10px;text-align:right;">Time</th>
              <th style="padding:8px 10px;text-align:right;">Severe/NT</th>
              <th style="padding:8px 10px;text-align:right;">High</th>
              <th style="padding:8px 10px;text-align:right;">Safety</th>
            </tr>
          </thead>
          <tbody>{route_rows_html}</tbody>
        </table>
        <h3 style="font-size:15px;margin:18px 0 8px;">Safety Precautions</h3>
        <ul style="padding-left:20px;margin:0;font-size:13px;color:#1e293b;">{precautions_html}</ul>
      </div>
      <div style="background:#f1f5f9;padding:12px 22px;font-size:12px;color:#64748b;">
        Sent to {recipient_email} by Spotter RouteGuard Weather-Aware Truck Routing.
      </div>
    </div>
    """

    delivery_mode = "smtp" if settings.SMTP_CONFIGURED else "in_app_and_console"
    delivery_status = "sent"
    error_message = ""

    try:
        email = EmailMultiAlternatives(
            subject=subject,
            body=body_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[recipient_email],
        )
        email.attach_alternative(body_html, "text/html")
        email.send(fail_silently=False)
    except Exception as exc:
        delivery_status = "logged_fallback"
        error_message = str(exc)

    return RiskAlertLog.objects.create(
        user=user,
        analysis=analysis_obj,
        recipient_email=recipient_email,
        subject=subject,
        risk_level=overall_risk,
        trigger_type=trigger_type,
        recommended_action=recommended_action,
        safety_precautions=precautions,
        body_text=body_text,
        body_html=body_html,
        delivery_status=delivery_status,
        delivery_mode=delivery_mode,
        error_message=error_message,
    )
