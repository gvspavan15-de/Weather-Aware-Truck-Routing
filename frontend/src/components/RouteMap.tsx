import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Pause, Play, Layers } from "lucide-react";
import type { AnalysisData, Checkpoint } from "../types";

interface RouteMapProps {
  analysis: AnalysisData | null;
  selectedRouteIndex: number;
  onSelectRoute: (idx: number) => void;
}

type HeatMetric = "risk" | "wind" | "rain" | "snow";

const RISK_HEX = ["#10b981", "#f59e0b", "#f97316", "#ef4444", "#991b1b"];

function heatColorForValue(metric: HeatMetric, entry: [number, number, number, number, number, number]): {
  color: string;
  opacity: number;
  radius: number;
} {
  const [, , riskScore, wind, rain, snow] = entry;
  if (metric === "risk") {
    const idx = Math.max(0, Math.min(4, Math.round(riskScore)));
    return { color: RISK_HEX[idx], opacity: idx === 0 ? 0.14 : 0.22 + idx * 0.08, radius: 42000 + idx * 14000 };
  }
  if (metric === "wind") {
    const norm = Math.min(1, wind / 60);
    const color = wind >= 55 ? "#991b1b" : wind >= 45 ? "#ef4444" : wind >= 35 ? "#f97316" : wind >= 25 ? "#f59e0b" : "#38bdf8";
    return { color, opacity: 0.12 + norm * 0.36, radius: 36000 + norm * 32000 };
  }
  if (metric === "rain") {
    if (rain < 0.02) return { color: "#93c5fd", opacity: 0.04, radius: 24000 };
    const norm = Math.min(1, rain / 1.0);
    const color = rain > 1.0 ? "#581c87" : rain >= 0.5 ? "#1d4ed8" : rain >= 0.25 ? "#0284c7" : "#38bdf8";
    return { color, opacity: 0.18 + norm * 0.42, radius: 38000 + norm * 34000 };
  }
  // snow
  if (snow < 0.05) return { color: "#e2e8f0", opacity: 0.03, radius: 22000 };
  const norm = Math.min(1, snow / 3.0);
  const color = snow > 3.0 ? "#4c1d95" : snow >= 2.0 ? "#7c3aed" : snow >= 1.0 ? "#6366f1" : "#a5b4fc";
  return { color, opacity: 0.2 + norm * 0.42, radius: 38000 + norm * 34000 };
}

function formatPopupHtml(routeLabel: string, cp: Checkpoint): string {
  const etaStr = new Date(cp.eta_iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
  return `
    <div style="font-family:Inter,Arial,sans-serif;min-width:210px;font-size:12px;line-height:1.45;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
        <strong>${routeLabel} &bull; Mile ${cp.mile_marker}</strong>
        <span style="background:${cp.color};color:#fff;padding:1px 7px;border-radius:999px;font-size:10px;font-weight:700;">
          ${cp.risk_level}
        </span>
      </div>
      <div style="color:#475569;margin-bottom:6px;">ETA: <strong>${etaStr}</strong> (+${cp.eta_hour_offset} hr)</div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;background:#f8fafc;padding:6px;border-radius:6px;margin-bottom:6px;text-align:center;">
        <div><div style="color:#64748b;font-size:10px;">Wind</div><strong>${cp.weather.wind_mph} mph</strong></div>
        <div><div style="color:#64748b;font-size:10px;">Rain</div><strong>${cp.weather.rain_in_hr} in/h</strong></div>
        <div><div style="color:#64748b;font-size:10px;">Snow</div><strong>${cp.weather.snow_in_hr} in/h</strong></div>
      </div>
      ${
        cp.load_rule_triggered
          ? `<div style="background:#fef2f2;color:#991b1b;padding:4px 6px;border-radius:4px;font-size:11px;font-weight:600;margin-bottom:4px;">${cp.load_rule_triggered}</div>`
          : ""
      }
      <div style="color:#334155;font-size:11px;">${cp.reasons.join(" &bull; ")}</div>
    </div>
  `;
}

export const RouteMap: React.FC<RouteMapProps> = ({ analysis, selectedRouteIndex, onSelectRoute }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const routeLayerRef = useRef<L.LayerGroup | null>(null);
  const heatLayerRef = useRef<L.LayerGroup | null>(null);
  const markerLayerRef = useRef<L.LayerGroup | null>(null);

  const [forecastHour, setForecastHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [heatMetric, setHeatMetric] = useState<HeatMetric>("risk");

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [39.5, -96.5],
      zoom: 4,
      zoomControl: true,
      preferCanvas: true,
    });

    L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      maxZoom: 18,
    }).addTo(map);

    heatLayerRef.current = L.layerGroup().addTo(map);
    routeLayerRef.current = L.layerGroup().addTo(map);
    markerLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Reset slider when new analysis arrives
  useEffect(() => {
    setForecastHour(0);
    setPlaying(false);
  }, [analysis?.generated_at_iso]);

  // Smooth playback timer for 0-48h slider
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => {
      setForecastHour((h) => (h >= 48 ? 0 : h + 1));
    }, 450);
    return () => clearInterval(id);
  }, [playing]);

  // Draw routes, origin/destination markers, and checkpoints
  useEffect(() => {
    const map = mapRef.current;
    const routeLayer = routeLayerRef.current;
    const markerLayer = markerLayerRef.current;
    if (!map || !routeLayer || !markerLayer) return;

    routeLayer.clearLayers();
    markerLayer.clearLayers();

    if (!analysis) return;

    const allBounds: L.LatLngExpression[] = [];

    // Draw non-selected routes first, selected route on top
    const orderedRoutes = [...analysis.routes].sort((a, b) =>
      a.index === selectedRouteIndex ? 1 : b.index === selectedRouteIndex ? -1 : 0
    );

    orderedRoutes.forEach((rt) => {
      const isSelected = rt.index === selectedRouteIndex;
      rt.coordinates.forEach((c) => allBounds.push(c));

      const poly = L.polyline(rt.coordinates, {
        color: rt.is_recommended ? "#059669" : rt.line_color,
        weight: isSelected ? 6 : 4,
        opacity: isSelected ? 0.92 : 0.45,
        dashArray: isSelected ? undefined : "6,6",
      });

      poly.on("click", () => onSelectRoute(rt.index));
      poly.bindTooltip(
        `${rt.name} — ${rt.distance_miles} mi (${rt.risk_summary.max_risk_level} max risk)`,
        { sticky: true }
      );
      poly.addTo(routeLayer);
    });

    // Checkpoints for selected route
    const activeRoute = analysis.routes[selectedRouteIndex];
    if (activeRoute) {
      activeRoute.checkpoints.forEach((cp) => {
        const dot = L.circleMarker([cp.lat, cp.lng], {
          radius: cp.risk_score >= 3 ? 7 : cp.risk_score === 2 ? 6 : 5,
          fillColor: cp.color,
          color: "#ffffff",
          weight: 1.5,
          opacity: 1,
          fillOpacity: 0.95,
        });
        dot.bindPopup(formatPopupHtml(activeRoute.short_label, cp));
        dot.addTo(markerLayer);
      });
    }

    // Origin & Destination markers
    const originIcon = L.divIcon({
      className: "",
      html: `<div style="background:#052d36;color:#fff;width:24px;height:24px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:11px;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,0.3);">A</div>`,
      iconSize: [24, 24],
      iconAnchor: [12, 12],
    });
    const destIcon = L.divIcon({
      className: "",
      html: `<div style="background:#dc2626;color:#fff;width:24px;height:24px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:11px;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,0.3);">B</div>`,
      iconSize: [24, 24],
      iconAnchor: [12, 12],
    });

    L.marker([analysis.origin.lat, analysis.origin.lng], { icon: originIcon })
      .bindPopup(`<strong>Origin</strong><br/>${analysis.origin.name}`)
      .addTo(markerLayer);
    L.marker([analysis.destination.lat, analysis.destination.lng], { icon: destIcon })
      .bindPopup(`<strong>Destination</strong><br/>${analysis.destination.name}`)
      .addTo(markerLayer);

    if (allBounds.length > 0) {
      map.fitBounds(L.latLngBounds(allBounds), { padding: [50, 50], maxZoom: 10 });
    }
  }, [analysis, selectedRouteIndex, onSelectRoute]);

  // Draw 0-48h Weather Heatmap Layer
  useEffect(() => {
    const heatLayer = heatLayerRef.current;
    if (!heatLayer) return;
    heatLayer.clearLayers();

    if (!analysis || !showHeatmap) return;
    const frame = analysis.heatmap_frames[String(forecastHour)] || [];

    frame.forEach((entry) => {
      const [lat, lng] = entry;
      const style = heatColorForValue(heatMetric, entry);
      if (style.opacity <= 0.05) return;

      L.circle([lat, lng], {
        radius: style.radius,
        color: style.color,
        fillColor: style.color,
        fillOpacity: style.opacity,
        weight: 0,
        interactive: false,
      }).addTo(heatLayer);
    });
  }, [analysis, showHeatmap, heatMetric, forecastHour]);

  const sliderTimestamp = useMemo(() => {
    if (!analysis) return "";
    const dt = new Date(new Date(analysis.departure_time_iso).getTime() + forecastHour * 3600 * 1000);
    return dt.toLocaleString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }, [analysis, forecastHour]);

  return (
    <div className="map-shell">
      <div ref={containerRef} style={{ width: "100%", height: "100%" }} />

      {/* Legend */}
      <div className="map-legend">
        <div style={{ fontWeight: 700, fontSize: 10.5, color: "#475569", marginBottom: 2 }}>
          Risk Thresholds
        </div>
        {[
          { label: "Low", color: "#10b981" },
          { label: "Moderate", color: "#f59e0b" },
          { label: "High", color: "#f97316" },
          { label: "Severe", color: "#ef4444" },
          { label: "No Travel", color: "#991b1b" },
        ].map((item) => (
          <div key={item.label} className="legend-item">
            <span className="legend-dot" style={{ background: item.color }} />
            <span>{item.label}</span>
          </div>
        ))}
      </div>

      {/* 0-48 Hour Corridor Weather Heatmap Slider */}
      {analysis && (
        <div className="heatmap-bar">
          <div className="heatmap-row">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => setPlaying((p) => !p)}
              >
                {playing ? <Pause size={13} /> : <Play size={13} />}
                {playing ? "Pause" : "Play 48h"}
              </button>
              <span style={{ fontSize: 12.5, fontWeight: 700, color: "#052d36" }}>
                +{forecastHour} hr Forecast
              </span>
              <span style={{ fontSize: 12, color: "#64748b" }}>{sliderTimestamp}</span>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <button
                type="button"
                className={`btn btn-sm ${showHeatmap ? "btn-accent" : "btn-outline"}`}
                onClick={() => setShowHeatmap((v) => !v)}
              >
                <Layers size={13} />
                Heatmap {showHeatmap ? "On" : "Off"}
              </button>
              {(["risk", "wind", "rain", "snow"] as HeatMetric[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  className={`btn btn-sm ${heatMetric === m ? "btn-primary" : "btn-outline"}`}
                  onClick={() => {
                    setHeatMetric(m);
                    setShowHeatmap(true);
                  }}
                  style={{ textTransform: "capitalize" }}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 11, fontWeight: 600, color: "#64748b", minWidth: 24 }}>0h</span>
            <input
              type="range"
              min={0}
              max={48}
              step={1}
              value={forecastHour}
              onChange={(e) => {
                setPlaying(false);
                setForecastHour(Number(e.target.value));
              }}
              style={{ width: "100%" }}
              aria-label="0 to 48 hour weather forecast slider"
            />
            <span style={{ fontSize: 11, fontWeight: 600, color: "#64748b", minWidth: 30 }}>48h</span>
          </div>
        </div>
      )}
    </div>
  );
};
