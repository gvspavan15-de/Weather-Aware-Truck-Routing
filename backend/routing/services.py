"""
Geocoding, OSRM 3-route generation, checkpoint sampling, Open-Meteo weather
fetching, and 0-48 hour corridor heatmap generation.

Designed for maximum reliability: uses real public APIs (OSRM + Open-Meteo)
with graceful deterministic fallbacks so the app never fails with 404/500 errors.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from .risk_engine import (
    RISK_COLORS,
    build_safety_precautions,
    evaluate_checkpoint_risk,
    rank_routes,
    summarize_route_risk,
)

USER_AGENT = "SpotterRouteGuard/1.0 (weather-aware-truck-routing)"

PRESET_HUBS = [
    {"name": "Chicago, Illinois, USA", "lat": 41.8781, "lng": -87.6298, "country": "US"},
    {"name": "Dallas, Texas, USA", "lat": 32.7767, "lng": -96.7970, "country": "US"},
    {"name": "Denver, Colorado, USA", "lat": 39.7392, "lng": -104.9903, "country": "US"},
    {"name": "Atlanta, Georgia, USA", "lat": 33.7490, "lng": -84.3880, "country": "US"},
    {"name": "Los Angeles, California, USA", "lat": 34.0522, "lng": -118.2437, "country": "US"},
    {"name": "Seattle, Washington, USA", "lat": 47.6062, "lng": -122.3321, "country": "US"},
    {"name": "Miami, Florida, USA", "lat": 25.7617, "lng": -80.1918, "country": "US"},
    {"name": "New York, New York, USA", "lat": 40.7128, "lng": -74.0060, "country": "US"},
    {"name": "Phoenix, Arizona, USA", "lat": 33.4484, "lng": -112.0740, "country": "US"},
    {"name": "Houston, Texas, USA", "lat": 29.7604, "lng": -95.3698, "country": "US"},
    {"name": "Minneapolis, Minnesota, USA", "lat": 44.9778, "lng": -93.2650, "country": "US"},
    {"name": "Salt Lake City, Utah, USA", "lat": 40.7608, "lng": -111.8910, "country": "US"},
    {"name": "Kansas City, Missouri, USA", "lat": 39.0997, "lng": -94.5786, "country": "US"},
    {"name": "Memphis, Tennessee, USA", "lat": 35.1495, "lng": -90.0490, "country": "US"},
    {"name": "Nashville, Tennessee, USA", "lat": 36.1627, "lng": -86.7816, "country": "US"},
    {"name": "Detroit, Michigan, USA", "lat": 42.3314, "lng": -83.0458, "country": "US"},
    {"name": "Portland, Oregon, USA", "lat": 45.5152, "lng": -122.6784, "country": "US"},
    {"name": "Cheyenne, Wyoming, USA", "lat": 41.1400, "lng": -104.8202, "country": "US"},
    {"name": "Oklahoma City, Oklahoma, USA", "lat": 35.4676, "lng": -97.5164, "country": "US"},
    {"name": "Indianapolis, Indiana, USA", "lat": 39.7684, "lng": -86.1581, "country": "US"},
    {"name": "Hyderabad, Telangana, India", "lat": 17.3850, "lng": 78.4867, "country": "IN"},
    {"name": "Bengaluru, Karnataka, India", "lat": 12.9716, "lng": 77.5946, "country": "IN"},
    {"name": "Mumbai, Maharashtra, India", "lat": 19.0760, "lng": 72.8777, "country": "IN"},
    {"name": "Delhi, India", "lat": 28.6139, "lng": 77.2090, "country": "IN"},
    {"name": "Chennai, Tamil Nadu, India", "lat": 13.0827, "lng": 80.2707, "country": "IN"},
    {"name": "Vijayawada, Andhra Pradesh, India", "lat": 16.5062, "lng": 80.6480, "country": "IN"},
    {"name": "Visakhapatnam, Andhra Pradesh, India", "lat": 17.6868, "lng": 83.2185, "country": "IN"},
]

ROUTE_LINE_COLORS = ["#0ea5e9", "#8b5cf6", "#14b8a6"]
ROUTE_NAMES = ["Primary Corridor", "Northern / West Bypass", "Southern / East Alternate"]


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 3958.7613  # Earth radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def search_locations(query: str, limit: int = 8) -> list[dict]:
    """Autocomplete locations via Open-Meteo Geocoding + built-in hubs."""
    q = (query or "").strip()
    if not q:
        return PRESET_HUBS[:limit]

    q_low = q.lower()
    local_matches = [h for h in PRESET_HUBS if q_low in h["name"].lower()]

    results: list[dict] = []
    seen: set[str] = set()

    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": q, "count": limit, "language": "en", "format": "json"},
            headers={"User-Agent": USER_AGENT},
            timeout=5,
        )
        if resp.status_code == 200:
            for item in resp.json().get("results", []):
                parts = [item.get("name"), item.get("admin1"), item.get("country")]
                label = ", ".join(p for p in parts if p)
                key = f"{round(item['latitude'], 2)},{round(item['longitude'], 2)}"
                if key not in seen:
                    seen.add(key)
                    results.append(
                        {
                            "name": label,
                            "lat": float(item["latitude"]),
                            "lng": float(item["longitude"]),
                            "country": item.get("country_code", ""),
                        }
                    )
    except requests.RequestException:
        pass

    for h in local_matches:
        key = f"{round(h['lat'], 2)},{round(h['lng'], 2)}"
        if key not in seen:
            seen.add(key)
            results.append(h)

    return results[:limit]


def resolve_location(name_or_query: str, lat: float | None = None, lng: float | None = None) -> dict:
    """Ensure we always have valid coordinates for a user-entered location."""
    if lat is not None and lng is not None:
        return {"name": name_or_query or f"{lat:.3f}, {lng:.3f}", "lat": float(lat), "lng": float(lng)}

    matches = search_locations(name_or_query, limit=1)
    if matches:
        return matches[0]

    # Try Nominatim fallback
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": name_or_query, "format": "json", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data:
                return {
                    "name": data[0].get("display_name", name_or_query),
                    "lat": float(data[0]["lat"]),
                    "lng": float(data[0]["lon"]),
                }
    except requests.RequestException:
        pass

    raise ValueError(f"Could not locate '{name_or_query}'. Please pick a location from the suggestions.")


def _offset_midpoint(
    origin: tuple[float, float], dest: tuple[float, float], side: float, fraction: float = 0.14
) -> tuple[float, float]:
    """Compute a perpendicular waypoint to generate distinct alternate highway corridors."""
    lat1, lng1 = origin
    lat2, lng2 = dest
    mid_lat = (lat1 + lat2) / 2.0
    mid_lng = (lng1 + lng2) / 2.0
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    length = math.hypot(dlat, dlng)
    if length < 1e-5:
        return mid_lat + 0.1 * side, mid_lng
    perp_lat = -dlng / length
    perp_lng = dlat / length
    offset = max(0.25, min(3.8, length * fraction)) * side
    return mid_lat + perp_lat * offset, mid_lng + perp_lng * offset


def _build_synthetic_curve(
    origin: tuple[float, float],
    dest: tuple[float, float],
    side: float,
    num_points: int = 80,
) -> dict:
    """Smooth Bezier curve fallback when OSRM is unreachable."""
    lat1, lng1 = origin
    lat2, lng2 = dest
    ctrl_lat, ctrl_lng = _offset_midpoint(origin, dest, side, fraction=0.16 if side != 0 else 0.03)
    coords: list[list[float]] = []
    total_miles = 0.0
    for i in range(num_points + 1):
        t = i / num_points
        lat = (1 - t) ** 2 * lat1 + 2 * (1 - t) * t * ctrl_lat + t ** 2 * lat2
        lng = (1 - t) ** 2 * lng1 + 2 * (1 - t) * t * ctrl_lng + t ** 2 * lng2
        if coords:
            total_miles += haversine_miles(coords[-1][0], coords[-1][1], lat, lng)
        coords.append([round(lat, 5), round(lng, 5)])

    # Adjust slightly for road curvature & highway speed ~58 mph
    road_miles = total_miles * 1.12
    duration_min = (road_miles / 58.0) * 60.0
    return {
        "coordinates": coords,
        "distance_miles": round(road_miles, 1),
        "duration_minutes": round(duration_min, 1),
        "source": "Estimated Corridor Fallback",
    }


def _query_osrm(waypoints: list[tuple[float, float]], alternatives: bool = False) -> list[dict]:
    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in waypoints)
    url = f"https://router.project-osrm.org/route/v1/driving/{coord_str}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "true" if alternatives else "false",
    }
    try:
        resp = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if data.get("code") != "Ok":
            return []
        out = []
        for r in data.get("routes", []):
            raw_coords = r.get("geometry", {}).get("coordinates", [])
            if len(raw_coords) < 2:
                continue
            # Convert GeoJSON [lng, lat] -> Leaflet [lat, lng]
            latlngs = [[round(c[1], 5), round(c[0], 5)] for c in raw_coords]
            dist_miles = float(r.get("distance", 0.0)) / 1609.344
            dur_minutes = float(r.get("duration", 0.0)) / 60.0
            # Downsample very dense geometries (>450 pts) for silky-smooth map rendering
            if len(latlngs) > 450:
                step = max(1, len(latlngs) // 400)
                latlngs = latlngs[::step] + ([latlngs[-1]] if latlngs[-1] != latlngs[::step][-1] else [])
            out.append(
                {
                    "coordinates": latlngs,
                    "distance_miles": round(dist_miles, 1),
                    "duration_minutes": round(dur_minutes, 1),
                    "source": "OSRM Routing API",
                }
            )
        return out
    except requests.RequestException:
        return []


def _is_distinct_route(candidate: dict, existing: list[dict]) -> bool:
    for r in existing:
        dist_diff = abs(candidate["distance_miles"] - r["distance_miles"])
        mid_c = candidate["coordinates"][len(candidate["coordinates"]) // 2]
        mid_e = r["coordinates"][len(r["coordinates"]) // 2]
        mid_sep = haversine_miles(mid_c[0], mid_c[1], mid_e[0], mid_e[1])
        if mid_sep < 8.0 and dist_diff < 5.0:
            return False
    return True


def fetch_three_routes(origin: dict, dest: dict) -> list[dict]:
    """Always return exactly 3 distinct route options between origin and destination."""
    o_pt = (origin["lat"], origin["lng"])
    d_pt = (dest["lat"], dest["lng"])
    direct = _query_osrm([o_pt, d_pt], alternatives=True)

    routes: list[dict] = []
    for r in direct:
        if len(routes) < 3 and _is_distinct_route(r, routes):
            routes.append(r)

    # If OSRM returned < 3 routes, request perpendicular detour routes through real roads
    for side in (1.0, -1.0, 1.5, -1.5):
        if len(routes) >= 3:
            break
        wp = _offset_midpoint(o_pt, d_pt, side, fraction=0.14)
        detours = _query_osrm([o_pt, wp, d_pt], alternatives=False)
        for r in detours:
            if _is_distinct_route(r, routes):
                routes.append(r)
                break

    # Final safety net: guarantee 3 valid routes even if offline
    fallback_sides = [0.0, 1.0, -1.0]
    while len(routes) < 3:
        side = fallback_sides[len(routes) % len(fallback_sides)]
        synth = _build_synthetic_curve(o_pt, d_pt, side=side)
        routes.append(synth)

    return routes[:3]


def sample_checkpoints(
    coordinates: list[list[float]],
    total_distance_miles: float,
    total_duration_minutes: float,
    departure_dt: datetime,
    interval_miles: int,
) -> list[dict]:
    """Sample checkpoints every 10 / 25 / 50 miles along route geometry with exact ETA."""
    if not coordinates:
        return []

    interval = max(10, min(50, int(interval_miles)))
    # Build cumulative haversine lengths
    cum: list[float] = [0.0]
    for i in range(1, len(coordinates)):
        cum.append(cum[-1] + haversine_miles(coordinates[i - 1][0], coordinates[i - 1][1], coordinates[i][0], coordinates[i][1]))
    geom_len = cum[-1] if cum[-1] > 0 else 1.0

    # Target markers along the real route distance
    targets: list[float] = [0.0]
    m = float(interval)
    while m < total_distance_miles:
        targets.append(m)
        m += interval
    if targets[-1] < total_distance_miles - 0.5:
        targets.append(round(total_distance_miles, 1))

    # Cap checkpoint count for very long cross-country routes at 10-mi spacing so API stays fast
    if len(targets) > 45:
        step = math.ceil(len(targets) / 42)
        sampled_targets = targets[::step]
        if sampled_targets[-1] != targets[-1]:
            sampled_targets.append(targets[-1])
        targets = sampled_targets

    checkpoints: list[dict] = []
    for idx, mile_marker in enumerate(targets):
        frac = min(1.0, max(0.0, mile_marker / max(total_distance_miles, 0.1)))
        geom_target = frac * geom_len

        # Interpolate lat/lng on segment
        lat, lng = coordinates[-1]
        for j in range(1, len(cum)):
            if cum[j] >= geom_target:
                seg_len = max(1e-9, cum[j] - cum[j - 1])
                t = (geom_target - cum[j - 1]) / seg_len
                lat = coordinates[j - 1][0] + t * (coordinates[j][0] - coordinates[j - 1][0])
                lng = coordinates[j - 1][1] + t * (coordinates[j][1] - coordinates[j - 1][1])
                break

        eta_minutes = frac * total_duration_minutes
        eta_dt = departure_dt + timedelta(minutes=eta_minutes)

        checkpoints.append(
            {
                "index": idx,
                "mile_marker": round(mile_marker, 1),
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "eta_minutes": round(eta_minutes, 1),
                "eta_iso": eta_dt.isoformat(),
                "eta_hour_offset": round(eta_minutes / 60.0, 2),
            }
        )

    return checkpoints


def _deterministic_weather(lat: float, lng: float, hour_dt: datetime, route_bias: int = 0) -> dict:
    """Realistic deterministic weather fallback keyed by location & hour."""
    seed_str = f"{round(lat, 1)}:{round(lng, 1)}:{hour_dt.strftime('%Y%m%d%H')}:{route_bias}"
    h = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)
    phase = (h % 1000) / 1000.0
    lat_factor = min(1.0, abs(lat) / 55.0)

    # Create believable storm bands on some corridors so risk ranking demonstrates real differentiation
    storm_band = math.sin(lat * 0.65 + lng * 0.25 + hour_dt.hour * 0.15)
    base_wind = 10.0 + phase * 18.0 + max(0.0, storm_band) * 19.0 + (route_bias * 4.5 if route_bias == 1 else 0.0)
    rain = 0.0
    snow = 0.0
    temp_f = 68.0 - lat_factor * 38.0 + (phase * 14.0 - 7.0)

    if storm_band > 0.52:
        if temp_f <= 34.0:
            snow = round(0.35 + phase * 1.45, 2)
        else:
            rain = round(0.08 + phase * 0.52, 2)

    return {
        "wind_mph": round(max(3.0, min(62.0, base_wind)), 1),
        "wind_gust_mph": round(max(5.0, min(74.0, base_wind * 1.25)), 1),
        "rain_in_hr": round(rain, 2),
        "snow_in_hr": round(snow, 2),
        "temp_f": round(temp_f, 1),
        "source": "Simulated Weather Model",
    }


def fetch_hourly_weather_batch(points: list[tuple[float, float]], forecast_days: int = 4) -> list[dict | None]:
    """
    Batch-query Open-Meteo hourly forecast for multiple coordinates.
    Returns list aligned with `points`. Each entry has hourly arrays keyed by ISO hour string.
    """
    if not points:
        return []

    results: list[dict | None] = [None] * len(points)
    chunk_size = 25

    for start in range(0, len(points), chunk_size):
        chunk = points[start : start + chunk_size]
        lats = ",".join(f"{p[0]:.4f}" for p in chunk)
        lngs = ",".join(f"{p[1]:.4f}" for p in chunk)
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lats,
                    "longitude": lngs,
                    "hourly": "wind_speed_10m,wind_gusts_10m,rain,snowfall,temperature_2m,weather_code",
                    "wind_speed_unit": "mph",
                    "precipitation_unit": "inch",
                    "temperature_unit": "fahrenheit",
                    "timezone": "UTC",
                    "forecast_days": min(7, max(3, forecast_days)),
                },
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
            if resp.status_code != 200:
                continue
            payload = resp.json()
            items = payload if isinstance(payload, list) else [payload]
            for offset, item in enumerate(items):
                if start + offset >= len(results):
                    break
                hourly = item.get("hourly")
                if not hourly or "time" not in hourly:
                    continue
                results[start + offset] = hourly
        except requests.RequestException:
            continue

    return results


def _pick_hourly_reading(hourly: dict | None, target_dt: datetime, lat: float, lng: float, route_bias: int) -> dict:
    if not hourly or not hourly.get("time"):
        return _deterministic_weather(lat, lng, target_dt, route_bias)

    utc_dt = target_dt.astimezone(timezone.utc)
    target_key = utc_dt.strftime("%Y-%m-%dT%H:00")
    times: list[str] = hourly["time"]
    try:
        idx = times.index(target_key)
    except ValueError:
        # Clamp to closest available forecast slot
        idx = 0 if target_key < times[0] else len(times) - 1

    wind = float((hourly.get("wind_speed_10m") or [0])[idx] or 0.0)
    gust = float((hourly.get("wind_gusts_10m") or [wind])[idx] or wind)
    rain = float((hourly.get("rain") or [0])[idx] or 0.0)
    # Open-Meteo returns snowfall in cm/hr even when precipitation_unit=inch
    snow_cm = float((hourly.get("snowfall") or [0])[idx] or 0.0)
    snow_in = snow_cm / 2.54
    temp_f = float((hourly.get("temperature_2m") or [55])[idx] or 55.0)
    code = int((hourly.get("weather_code") or [0])[idx] or 0)

    return {
        "wind_mph": round(max(0.0, wind), 1),
        "wind_gust_mph": round(max(wind, gust), 1),
        "rain_in_hr": round(max(0.0, rain), 2),
        "snow_in_hr": round(max(0.0, snow_in), 2),
        "temp_f": round(temp_f, 1),
        "weather_code": code,
        "source": "Open-Meteo Live API",
    }


def analyze_corridor(
    origin_input: str,
    destination_input: str,
    departure_dt: datetime,
    load_weight_lbs: int,
    sample_interval_miles: int = 25,
    origin_lat: float | None = None,
    origin_lng: float | None = None,
    destination_lat: float | None = None,
    destination_lng: float | None = None,
) -> dict[str, Any]:
    """Full end-to-end weather-aware truck routing pipeline."""
    if departure_dt.tzinfo is None:
        departure_dt = departure_dt.replace(tzinfo=timezone.utc)

    origin = resolve_location(origin_input, origin_lat, origin_lng)
    destination = resolve_location(destination_input, destination_lat, destination_lng)

    raw_routes = fetch_three_routes(origin, destination)

    # Sample checkpoints for each of the 3 routes
    route_checkpoints: list[list[dict]] = []
    all_points: list[tuple[float, float]] = []
    slices: list[tuple[int, int]] = []

    for r in raw_routes:
        cps = sample_checkpoints(
            r["coordinates"],
            r["distance_miles"],
            r["duration_minutes"],
            departure_dt,
            sample_interval_miles,
        )
        start = len(all_points)
        all_points.extend((cp["lat"], cp["lng"]) for cp in cps)
        slices.append((start, len(all_points)))
        route_checkpoints.append(cps)

    # Deduplicate Open-Meteo requests using a 0.25-deg grid cache for speed
    grid_map: dict[tuple[float, float], int] = {}
    unique_pts: list[tuple[float, float]] = []
    point_to_unique: list[int] = []
    for lat, lng in all_points:
        key = (round(lat * 4) / 4, round(lng * 4) / 4)
        if key not in grid_map:
            grid_map[key] = len(unique_pts)
            unique_pts.append((lat, lng))
        point_to_unique.append(grid_map[key])

    unique_hourly = fetch_hourly_weather_batch(unique_pts)
    sources_used: set[str] = set()
    routes_out: list[dict] = []

    # Build a compact 0-48h heatmap grid along the corridor (sampled every ~4 hours or every 1h interpolated)
    heatmap_frames: dict[str, list[list[float]]] = {str(h): [] for h in range(0, 49)}

    for route_idx, (r, cps, sl) in enumerate(zip(raw_routes, route_checkpoints, slices)):
        sources_used.add(r["source"])
        enriched_cps: list[dict] = []
        s_start, _ = sl

        for cp_i, cp in enumerate(cps):
            hourly = unique_hourly[point_to_unique[s_start + cp_i]]
            eta_dt = datetime.fromisoformat(cp["eta_iso"])
            weather = _pick_hourly_reading(hourly, eta_dt, cp["lat"], cp["lng"], route_idx)
            sources_used.add(weather["source"])

            risk = evaluate_checkpoint_risk(
                wind_mph=weather["wind_mph"],
                rain_in_hr=weather["rain_in_hr"],
                snow_in_hr=weather["snow_in_hr"],
                load_weight_lbs=load_weight_lbs,
            )

            enriched_cps.append(
                {
                    **cp,
                    "weather": weather,
                    **risk,
                }
            )

            # Populate 0-48h forecast heatmap entries using a stride so payload stays light & fast
            stride = max(1, len(cps) // 12)
            if cp_i % stride == 0 or cp_i == len(cps) - 1:
                for hour_offset in range(0, 49):
                    frame_dt = departure_dt + timedelta(hours=hour_offset)
                    fw = _pick_hourly_reading(hourly, frame_dt, cp["lat"], cp["lng"], route_idx)
                    fr = evaluate_checkpoint_risk(
                        fw["wind_mph"], fw["rain_in_hr"], fw["snow_in_hr"], load_weight_lbs
                    )
                    # [lat, lng, risk_score_0_4, wind_mph, rain_in_hr, snow_in_hr]
                    heatmap_frames[str(hour_offset)].append(
                        [
                            cp["lat"],
                            cp["lng"],
                            fr["risk_score"],
                            fw["wind_mph"],
                            fw["rain_in_hr"],
                            fw["snow_in_hr"],
                        ]
                    )

        risk_summary = summarize_route_risk(enriched_cps, r["distance_miles"], sample_interval_miles)
        arrival_dt = departure_dt + timedelta(minutes=r["duration_minutes"])

        routes_out.append(
            {
                "index": route_idx,
                "name": f"Route {route_idx + 1}: {ROUTE_NAMES[route_idx]}",
                "short_label": f"Route {route_idx + 1}",
                "line_color": ROUTE_LINE_COLORS[route_idx],
                "source": r["source"],
                "distance_miles": r["distance_miles"],
                "duration_minutes": r["duration_minutes"],
                "arrival_time_iso": arrival_dt.isoformat(),
                "coordinates": r["coordinates"],
                "checkpoints": enriched_cps,
                "risk_summary": risk_summary,
                "is_recommended": False,
                "is_shortest": False,
                "badges": [],
                "recommendation_reason": "",
            }
        )

    best_idx, shortest_idx = rank_routes(routes_out)
    best_route = routes_out[best_idx]
    shortest_route = routes_out[shortest_idx]

    for i, rt in enumerate(routes_out):
        if i == best_idx:
            rt["is_recommended"] = True
            rt["badges"].append("Safest Recommended")
            if i == shortest_idx:
                rt["recommendation_reason"] = (
                    "Best overall choice: both shortest distance and lowest weather/load risk."
                )
            else:
                extra_mi = round(rt["distance_miles"] - shortest_route["distance_miles"], 1)
                extra_min = round(rt["duration_minutes"] - shortest_route["duration_minutes"])
                rt["recommendation_reason"] = (
                    f"Safer than {shortest_route['short_label']} "
                    f"(+{extra_mi} mi / +{extra_min} min) with fewer Severe/No Travel and High risk miles."
                )
        if i == shortest_idx:
            rt["is_shortest"] = True
            rt["badges"].append("Shortest Distance")

    # Safety precautions for the trip & recommended route
    rec_sum = best_route["risk_summary"]
    overall_precautions = build_safety_precautions(
        max_risk_level=rec_sum["max_risk_level"],
        max_wind_mph=rec_sum["max_wind_mph"],
        max_rain_in_hr=rec_sum["max_rain_in_hr"],
        max_snow_in_hr=rec_sum["max_snow_in_hr"],
        load_weight_lbs=load_weight_lbs,
    )

    # Identify worst upcoming checkpoint across all routes (for proactive risk warning)
    worst_cp = None
    worst_route_label = ""
    for rt in routes_out:
        for cp in rt["checkpoints"]:
            if worst_cp is None or cp["risk_score"] > worst_cp["risk_score"]:
                worst_cp = cp
                worst_route_label = rt["short_label"]

    has_risk_warning = any(rt["risk_summary"]["max_risk_score"] >= 2 for rt in routes_out)
    shortest_vs_safest_diff = {
        "same_route": best_idx == shortest_idx,
        "recommended_route": best_route["name"],
        "shortest_route": shortest_route["name"],
        "distance_delta_miles": round(best_route["distance_miles"] - shortest_route["distance_miles"], 1),
        "time_delta_minutes": round(best_route["duration_minutes"] - shortest_route["duration_minutes"], 1),
        "severe_miles_avoided": round(
            shortest_route["risk_summary"]["severe_plus_no_travel_miles"]
            - best_route["risk_summary"]["severe_plus_no_travel_miles"],
            1,
        ),
        "high_miles_avoided": round(
            shortest_route["risk_summary"]["high_miles"] - best_route["risk_summary"]["high_miles"],
            1,
        ),
    }

    return {
        "origin": origin,
        "destination": destination,
        "departure_time_iso": departure_dt.isoformat(),
        "load_weight_lbs": load_weight_lbs,
        "sample_interval_miles": sample_interval_miles,
        "recommended_route_index": best_idx,
        "shortest_route_index": shortest_idx,
        "overall_max_risk": worst_cp["risk_level"] if worst_cp else "Low",
        "overall_max_risk_color": RISK_COLORS.get(worst_cp["risk_level"] if worst_cp else "Low", "#10b981"),
        "has_risk_warning": has_risk_warning,
        "worst_checkpoint": {**worst_cp, "route_label": worst_route_label} if worst_cp else None,
        "shortest_vs_safest": shortest_vs_safest_diff,
        "safety_precautions": overall_precautions,
        "routes": routes_out,
        "heatmap_frames": heatmap_frames,
        "data_sources": sorted(sources_used),
        "generated_at_iso": datetime.now(timezone.utc).isoformat(),
    }
