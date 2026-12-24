"""
Spotter Weather-Aware Truck Routing Risk Engine.

Implements the exact weather risk thresholds, load weight rules,
and route recommendation ranking rules specified in the assessment PDF.

Weather Thresholds:
  Condition | Low        | Moderate   | High       | Severe     | No Travel
  Wind      | <25 mph    | 25-34 mph  | 35-44 mph  | 45-54 mph  | >=55 mph
  Rain      | <0.10 in/h | 0.10-0.25  | 0.25-0.50  | 0.50-1.00  | >1.00 in/h
  Snow      | <0.5 in/h  | 0.5-1.0    | 1.0-2.0    | 2.0-3.0    | >3.0 in/h

Load Rules:
  - >=55 mph wind -> No Travel for any load
  - 45-54 mph wind + >30,000 lb -> No Travel
  - 35-44 mph wind + >40,000 lb -> Severe

Route Recommendation Priority:
  1. Fewest Severe / No Travel miles
  2. Fewest High miles
  3. Lowest average risk
  4. Shortest travel time
"""

from __future__ import annotations

RISK_LABELS = ["Low", "Moderate", "High", "Severe", "No Travel"]
RISK_COLORS = {
    "Low": "#10b981",       # Emerald
    "Moderate": "#f59e0b",  # Amber
    "High": "#f97316",      # Orange
    "Severe": "#ef4444",    # Red
    "No Travel": "#991b1b", # Dark crimson
}


def risk_level_to_score(level: str) -> int:
    try:
        return RISK_LABELS.index(level)
    except ValueError:
        return 0


def score_to_risk_level(score: int) -> str:
    clamped = max(0, min(4, int(score)))
    return RISK_LABELS[clamped]


def classify_wind(wind_mph: float) -> tuple[int, str]:
    if wind_mph >= 55:
        return 4, "No Travel"
    if wind_mph >= 45:
        return 3, "Severe"
    if wind_mph >= 35:
        return 2, "High"
    if wind_mph >= 25:
        return 1, "Moderate"
    return 0, "Low"


def classify_rain(rain_in_hr: float) -> tuple[int, str]:
    if rain_in_hr > 1.00:
        return 4, "No Travel"
    if rain_in_hr >= 0.50:
        return 3, "Severe"
    if rain_in_hr >= 0.25:
        return 2, "High"
    if rain_in_hr >= 0.10:
        return 1, "Moderate"
    return 0, "Low"


def classify_snow(snow_in_hr: float) -> tuple[int, str]:
    if snow_in_hr > 3.0:
        return 4, "No Travel"
    if snow_in_hr >= 2.0:
        return 3, "Severe"
    if snow_in_hr >= 1.0:
        return 2, "High"
    if snow_in_hr >= 0.5:
        return 1, "Moderate"
    return 0, "Low"


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: int,
) -> dict:
    """Evaluate combined weather + load risk for a single checkpoint."""
    wind_score, wind_level = classify_wind(wind_mph)
    rain_score, rain_level = classify_rain(rain_in_hr)
    snow_score, snow_level = classify_snow(snow_in_hr)

    reasons: list[str] = []
    if wind_score > 0:
        reasons.append(f"Wind {wind_mph:.1f} mph ({wind_level})")
    if rain_score > 0:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr ({rain_level})")
    if snow_score > 0:
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr ({snow_level})")

    load_rule_triggered: str | None = None
    effective_wind_score = wind_score

    # Exact load rules from the PDF
    if wind_mph >= 55:
        effective_wind_score = 4
        load_rule_triggered = "Wind >= 55 mph -> No Travel for any load"
    elif 45 <= wind_mph < 55 and load_weight_lbs > 30000:
        effective_wind_score = 4
        load_rule_triggered = (
            f"Wind 45-54 mph with load {load_weight_lbs:,} lb (>30,000 lb) -> No Travel"
        )
    elif 35 <= wind_mph < 45 and load_weight_lbs > 40000:
        effective_wind_score = max(effective_wind_score, 3)
        load_rule_triggered = (
            f"Wind 35-44 mph with load {load_weight_lbs:,} lb (>40,000 lb) -> Severe"
        )

    if load_rule_triggered:
        reasons.append(load_rule_triggered)

    final_score = max(effective_wind_score, rain_score, snow_score)
    final_level = score_to_risk_level(final_score)

    if not reasons:
        reasons.append("Clear corridor conditions within safe operating limits")

    return {
        "risk_score": final_score,
        "risk_level": final_level,
        "color": RISK_COLORS[final_level],
        "wind_risk": wind_level,
        "rain_risk": rain_level,
        "snow_risk": snow_level,
        "load_rule_triggered": load_rule_triggered,
        "reasons": reasons,
    }


def summarize_route_risk(checkpoints: list[dict], total_distance_miles: float, sample_interval_miles: int) -> dict:
    """Aggregate checkpoint risk into route-level mileage buckets and metrics."""
    if not checkpoints:
        return {
            "low_miles": round(total_distance_miles, 1),
            "moderate_miles": 0.0,
            "high_miles": 0.0,
            "severe_miles": 0.0,
            "no_travel_miles": 0.0,
            "severe_plus_no_travel_miles": 0.0,
            "average_risk_score": 0.0,
            "max_risk_score": 0,
            "max_risk_level": "Low",
            "max_wind_mph": 0.0,
            "max_rain_in_hr": 0.0,
            "max_snow_in_hr": 0.0,
            "safety_score": 100,
            "risk_counts": {label: 0 for label in RISK_LABELS},
        }

    buckets = {label: 0.0 for label in RISK_LABELS}
    counts = {label: 0 for label in RISK_LABELS}

    # Attribute each checkpoint its segment length so total sums accurately to route distance
    for i, cp in enumerate(checkpoints):
        if i == 0 and len(checkpoints) > 1:
            seg = max(0.0, (checkpoints[1]["mile_marker"] - cp["mile_marker"]) / 2.0)
        elif i == len(checkpoints) - 1 and len(checkpoints) > 1:
            seg = max(0.0, total_distance_miles - (cp["mile_marker"] + checkpoints[i - 1]["mile_marker"]) / 2.0)
        elif len(checkpoints) > 1:
            prev_mid = (checkpoints[i - 1]["mile_marker"] + cp["mile_marker"]) / 2.0
            next_mid = (cp["mile_marker"] + checkpoints[i + 1]["mile_marker"]) / 2.0
            seg = max(0.0, next_mid - prev_mid)
        else:
            seg = total_distance_miles

        level = cp["risk_level"]
        buckets[level] += seg
        counts[level] += 1

    scores = [cp["risk_score"] for cp in checkpoints]
    avg_score = sum(scores) / len(scores)
    max_score = max(scores)
    max_level = score_to_risk_level(max_score)
    severe_plus_nt = buckets["Severe"] + buckets["No Travel"]

    # Intuitive 0-100 safety score (100 = completely clear)
    penalty = (
        (buckets["No Travel"] / max(total_distance_miles, 1)) * 100
        + (buckets["Severe"] / max(total_distance_miles, 1)) * 75
        + (buckets["High"] / max(total_distance_miles, 1)) * 45
        + (buckets["Moderate"] / max(total_distance_miles, 1)) * 20
    )
    safety_score = int(round(max(0.0, min(100.0, 100.0 - penalty))))

    return {
        "low_miles": round(buckets["Low"], 1),
        "moderate_miles": round(buckets["Moderate"], 1),
        "high_miles": round(buckets["High"], 1),
        "severe_miles": round(buckets["Severe"], 1),
        "no_travel_miles": round(buckets["No Travel"], 1),
        "severe_plus_no_travel_miles": round(severe_plus_nt, 1),
        "average_risk_score": round(avg_score, 2),
        "max_risk_score": max_score,
        "max_risk_level": max_level,
        "max_wind_mph": round(max(cp["weather"]["wind_mph"] for cp in checkpoints), 1),
        "max_rain_in_hr": round(max(cp["weather"]["rain_in_hr"] for cp in checkpoints), 2),
        "max_snow_in_hr": round(max(cp["weather"]["snow_in_hr"] for cp in checkpoints), 2),
        "safety_score": safety_score,
        "risk_counts": counts,
    }


def rank_routes(routes: list[dict]) -> tuple[int, int]:
    """
    Rank routes using exact assessment priority:
      1. Fewest No Travel miles, then fewest Severe miles
      2. Fewest High miles
      3. Lowest average risk score
      4. Shortest travel time (minutes)

    Returns (recommended_index, shortest_index).
    """
    if not routes:
        return 0, 0

    best_idx = min(
        range(len(routes)),
        key=lambda i: (
            routes[i]["risk_summary"]["no_travel_miles"],
            routes[i]["risk_summary"]["severe_miles"],
            routes[i]["risk_summary"]["high_miles"],
            routes[i]["risk_summary"]["average_risk_score"],
            routes[i]["duration_minutes"],
        ),
    )

    shortest_idx = min(
        range(len(routes)),
        key=lambda i: (routes[i]["distance_miles"], routes[i]["duration_minutes"]),
    )

    return best_idx, shortest_idx


def build_safety_precautions(
    max_risk_level: str,
    max_wind_mph: float,
    max_rain_in_hr: float,
    max_snow_in_hr: float,
    load_weight_lbs: int,
) -> list[str]:
    """Generate actionable truck driver safety precautions for alerts & UI."""
    tips: list[str] = []

    if max_risk_level == "No Travel":
        tips.append("HOLD DISPATCH: Do not enter No Travel segments. Wait for the weather window to clear or reroute via the safest corridor.")
    elif max_risk_level == "Severe":
        tips.append("HIGH ALERT: Delay departure or divert to the recommended route to avoid Severe hazard miles.")

    if max_wind_mph >= 45:
        tips.append(f"Extreme crosswinds ({max_wind_mph:.0f} mph): High rollover risk for trailers. Park facing into the wind at the nearest safe truck stop.")
    elif max_wind_mph >= 35:
        tips.append(f"Strong crosswinds ({max_wind_mph:.0f} mph): Reduce speed by 10-15 mph, keep both hands on the wheel, and avoid high-profile bridges.")
    elif max_wind_mph >= 25:
        tips.append(f"Moderate winds ({max_wind_mph:.0f} mph): Watch for gusts around overpasses and open plains.")

    if load_weight_lbs > 40000:
        tips.append(f"Heavy load ({load_weight_lbs:,} lb): Increase following distance to 6-8 seconds and anticipate longer braking distances on wet or icy grades.")
    elif load_weight_lbs > 30000:
        tips.append(f"Elevated load weight ({load_weight_lbs:,} lb): Verify load securement before departure and respect 45-54 mph wind No Travel restrictions.")

    if max_rain_in_hr >= 0.50:
        tips.append(f"Heavy rainfall ({max_rain_in_hr:.2f} in/hr): Severe hydroplaning and low-visibility risk. Avoid standing water and use low beams.")
    elif max_rain_in_hr >= 0.10:
        tips.append(f"Wet pavement ({max_rain_in_hr:.2f} in/hr): Check wiper blades, reduce speed on curves, and monitor brake heat on descents.")

    if max_snow_in_hr >= 1.0:
        tips.append(f"Heavy snow ({max_snow_in_hr:.2f} in/hr): Carry tire chains, keep fuel above half tank, and monitor DOT chain-law advisories.")
    elif max_snow_in_hr >= 0.5:
        tips.append(f"Accumulating snow ({max_snow_in_hr:.2f} in/hr): Drive smoothly without sudden braking or lane changes; watch bridges for black ice.")

    if not tips:
        tips.append("Conditions look favorable across your corridor. Perform standard pre-trip inspection and re-check forecast 2 hours before departure.")

    return tips
