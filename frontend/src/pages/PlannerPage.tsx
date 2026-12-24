import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRightLeft,
  CheckCircle2,
  Clock,
  Loader2,
  Mail,
  Navigation,
  Route,
  ShieldCheck,
  Snowflake,
  CloudRain,
  Wind,
} from "lucide-react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import { LocationInput } from "../components/LocationInput";
import { RouteMap } from "../components/RouteMap";
import type { AnalysisData, RouteOption } from "../types";

const QUICK_CORRIDORS = [
  {
    label: "Chicago → Denver",
    origin: "Chicago, Illinois, USA",
    oLat: 41.8781,
    oLng: -87.6298,
    dest: "Denver, Colorado, USA",
    dLat: 39.7392,
    dLng: -104.9903,
  },
  {
    label: "Dallas → Atlanta",
    origin: "Dallas, Texas, USA",
    oLat: 32.7767,
    oLng: -96.797,
    dest: "Atlanta, Georgia, USA",
    dLat: 33.749,
    dLng: -84.388,
  },
  {
    label: "Hyderabad → Bengaluru",
    origin: "Hyderabad, Telangana, India",
    oLat: 17.385,
    oLng: 78.4867,
    dest: "Bengaluru, Karnataka, India",
    dLat: 12.9716,
    dLng: 77.5946,
  },
];

function defaultDepartureLocal(): string {
  const dt = new Date(Date.now() + 60 * 60 * 1000);
  dt.setMinutes(0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function formatDuration(minutes: number): string {
  const hrs = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  return hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`;
}

function riskPillClass(level: string): string {
  return `badge risk-pill-${level.toLowerCase().replace(/\s+/g, "-")}`;
}

export const PlannerPage: React.FC = () => {
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [origin, setOrigin] = useState("Chicago, Illinois, USA");
  const [originCoords, setOriginCoords] = useState<{ lat: number; lng: number } | null>({
    lat: 41.8781,
    lng: -87.6298,
  });
  const [destination, setDestination] = useState("Denver, Colorado, USA");
  const [destCoords, setDestCoords] = useState<{ lat: number; lng: number } | null>({
    lat: 39.7392,
    lng: -104.9903,
  });
  const [departureLocal, setDepartureLocal] = useState(defaultDepartureLocal);
  const [loadWeight, setLoadWeight] = useState(user?.default_load_weight_lbs ?? 36000);
  const [sampleInterval, setSampleInterval] = useState<10 | 25 | 50>(25);
  const [alertEmail, setAlertEmail] = useState(user?.email ?? "");
  const [autoSendAlert, setAutoSendAlert] = useState(true);

  const [loading, setLoading] = useState(false);
  const [sendingAlert, setSendingAlert] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [analysisId, setAnalysisId] = useState<number | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisData | null>(null);
  const [selectedRouteIndex, setSelectedRouteIndex] = useState(0);
  const [activeTab, setActiveTab] = useState<"checkpoints" | "precautions">("checkpoints");

  useEffect(() => {
    if (user?.email) {
      setAlertEmail(user.email);
    }
    if (user?.default_load_weight_lbs) {
      setLoadWeight(user.default_load_weight_lbs);
    }
  }, [user]);

  // Support loading a saved analysis from Trip History
  useEffect(() => {
    const state = location.state as { loadedAnalysis?: AnalysisData; analysisId?: number } | null;
    if (state?.loadedAnalysis) {
      setAnalysis(state.loadedAnalysis);
      setAnalysisId(state.analysisId ?? null);
      setSelectedRouteIndex(state.loadedAnalysis.recommended_route_index);
      setOrigin(state.loadedAnalysis.origin.name);
      setDestination(state.loadedAnalysis.destination.name);
      setLoadWeight(state.loadedAnalysis.load_weight_lbs);
      setSampleInterval(state.loadedAnalysis.sample_interval_miles as 10 | 25 | 50);
    }
  }, [location.state]);

  const handleSwap = () => {
    const tmpName = origin;
    const tmpCoords = originCoords;
    setOrigin(destination);
    setOriginCoords(destCoords);
    setDestination(tmpName);
    setDestCoords(tmpCoords);
  };

  const runAnalysis = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!origin.trim() || !destination.trim()) {
      setError("Please enter both an origin and a destination.");
      return;
    }

    setLoading(true);
    setError(null);
    setStatusMessage(null);

    try {
      const isoDeparture = new Date(departureLocal).toISOString();
      const res = await api.analyzeRoutes({
        origin: origin.trim(),
        destination: destination.trim(),
        origin_lat: originCoords?.lat ?? null,
        origin_lng: originCoords?.lng ?? null,
        destination_lat: destCoords?.lat ?? null,
        destination_lng: destCoords?.lng ?? null,
        departure_time: isoDeparture,
        load_weight_lbs: loadWeight,
        sample_interval_miles: sampleInterval,
        alert_email: alertEmail.trim() || undefined,
        auto_send_alert: autoSendAlert,
      });

      setAnalysisId(res.analysis_id);
      setAnalysis(res.data);
      setSelectedRouteIndex(res.data.recommended_route_index);

      if (res.alert_triggered) {
        setStatusMessage(
          `Proactive ${res.alert_triggered.risk_level} weather alert email was generated for ${res.alert_triggered.recipient_email}. View it in Email Alerts.`
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze routes. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleSendManualAlert = async () => {
    if (!analysisId) return;
    const targetEmail = alertEmail.trim() || user?.email;
    if (!targetEmail) {
      setError("Please sign in or enter a registered email address to send a safety alert.");
      return;
    }
    setSendingAlert(true);
    setError(null);
    setStatusMessage(null);
    try {
      const res = await api.sendAlertEmail(analysisId, targetEmail);
      setStatusMessage(`${res.message} Open the Email Alerts tab to preview the full report.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send alert email.");
    } finally {
      setSendingAlert(false);
    }
  };

  const activeRoute: RouteOption | null = analysis ? analysis.routes[selectedRouteIndex] ?? null : null;

  return (
    <div className="planner-layout">
      {/* Left Control Panel */}
      <aside className="card card-pad" style={{ alignSelf: "start" }}>
        <div style={{ marginBottom: 14 }}>
          <h1 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: "#052d36" }}>
            Weather-Aware Truck Routing
          </h1>
          <p style={{ margin: "4px 0 0", fontSize: 12.5, color: "#64748b" }}>
            Compare 3 corridors with ETA-synced weather, load-weight rules, and proactive email alerts.
          </p>
        </div>

        {/* Quick presets */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 14 }}>
          {QUICK_CORRIDORS.map((c) => (
            <button
              key={c.label}
              type="button"
              className="btn btn-outline btn-sm"
              onClick={() => {
                setOrigin(c.origin);
                setOriginCoords({ lat: c.oLat, lng: c.oLng });
                setDestination(c.dest);
                setDestCoords({ lat: c.dLat, lng: c.dLng });
              }}
            >
              {c.label}
            </button>
          ))}
        </div>

        <form onSubmit={runAnalysis}>
          <LocationInput
            label="Origin"
            placeholder="e.g., Chicago, Illinois"
            value={origin}
            dotColor="#052d36"
            onChange={(name, coords) => {
              setOrigin(name);
              setOriginCoords(coords ?? null);
            }}
          />

          <div style={{ display: "flex", justifyContent: "flex-end", margin: "-6px 0 4px" }}>
            <button type="button" className="btn btn-outline btn-sm" onClick={handleSwap}>
              <ArrowRightLeft size={12} />
              Swap
            </button>
          </div>

          <LocationInput
            label="Destination"
            placeholder="e.g., Denver, Colorado"
            value={destination}
            dotColor="#dc2626"
            onChange={(name, coords) => {
              setDestination(name);
              setDestCoords(coords ?? null);
            }}
          />

          <div className="form-group">
            <label className="form-label">Departure Date & Time</label>
            <input
              type="datetime-local"
              className="input"
              value={departureLocal}
              onChange={(e) => setDepartureLocal(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">
              <span>Load Weight</span>
              <span style={{ color: loadWeight > 40000 ? "#dc2626" : loadWeight > 30000 ? "#d97706" : "#059669" }}>
                {loadWeight.toLocaleString()} lb
              </span>
            </label>
            <input
              type="range"
              min={0}
              max={80000}
              step={1000}
              value={loadWeight}
              onChange={(e) => setLoadWeight(Number(e.target.value))}
              style={{ width: "100%" }}
            />
            <div style={{ fontSize: 11, color: "#64748b", marginTop: 3 }}>
              {loadWeight > 40000
                ? "Strict rule active: 35–44 mph wind = Severe, 45–54 mph = No Travel"
                : loadWeight > 30000
                  ? "Rule active: 45–54 mph wind = No Travel"
                  : "Standard rule: ≥55 mph wind = No Travel"}
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Checkpoint Sampling Interval</label>
            <div className="segmented">
              {([10, 25, 50] as const).map((mi) => (
                <button
                  key={mi}
                  type="button"
                  className={sampleInterval === mi ? "active" : ""}
                  onClick={() => setSampleInterval(mi)}
                >
                  Every {mi} mi
                </button>
              ))}
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">
              <span>Proactive Risk Alert Email</span>
              <span style={{ fontSize: 11, color: "#64748b" }}>{user ? "Registered" : "Optional"}</span>
            </label>
            <input
              type="email"
              className="input"
              placeholder="driver@example.com"
              value={alertEmail}
              onChange={(e) => setAlertEmail(e.target.value)}
            />
            <label style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 6, fontSize: 11.5, color: "#475569", cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={autoSendAlert}
                onChange={(e) => setAutoSendAlert(e.target.checked)}
              />
              Auto-send email when High / Severe / No Travel risk is detected
            </label>
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "11px 14px" }} disabled={loading}>
            {loading ? <Loader2 size={15} className="spin" /> : <Navigation size={15} />}
            {loading ? "Analyzing 3 Routes & Weather..." : "Analyze 3 Routes"}
          </button>
        </form>

        {error && (
          <div className="alert-banner alert-banner-danger" style={{ marginTop: 12, marginBottom: 0 }}>
            <span>{error}</span>
          </div>
        )}

        {statusMessage && (
          <div className="alert-banner alert-banner-success" style={{ marginTop: 12, marginBottom: 0, flexDirection: "column" }}>
            <span>{statusMessage}</span>
            <button type="button" className="btn btn-outline btn-sm" onClick={() => navigate("/alerts")}>
              <Mail size={13} />
              Open Email Alerts Center
            </button>
          </div>
        )}
      </aside>

      {/* Main Content: Map + Comparison + Checkpoints */}
      <main style={{ display: "flex", flexDirection: "column", gap: 14, minWidth: 0 }}>
        {/* Proactive Warning Banner */}
        {analysis && analysis.has_risk_warning && (
          <div className={`alert-banner ${analysis.overall_max_risk === "No Travel" || analysis.overall_max_risk === "Severe" ? "alert-banner-danger" : "alert-banner-warning"}`} style={{ marginBottom: 0 }}>
            <div style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>
                  Prior Risk Alert: {analysis.overall_max_risk} Weather Detected Along Corridor
                </strong>
                <div style={{ fontSize: 12.5, marginTop: 2 }}>
                  {analysis.shortest_vs_safest.same_route
                    ? `${analysis.shortest_vs_safest.recommended_route} is both the shortest and safest option. Review safety precautions before departing.`
                    : `Recommended switch: Take ${analysis.shortest_vs_safest.recommended_route} instead of shortest ${analysis.shortest_vs_safest.shortest_route} to reduce hazard exposure.`}
                </div>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-danger btn-sm"
              style={{ flexShrink: 0 }}
              onClick={handleSendManualAlert}
              disabled={sendingAlert}
            >
              {sendingAlert ? <Loader2 size={13} className="spin" /> : <Mail size={13} />}
              Email Safety Alert
            </button>
          </div>
        )}

        {/* Map */}
        <RouteMap
          analysis={analysis}
          selectedRouteIndex={selectedRouteIndex}
          onSelectRoute={setSelectedRouteIndex}
        />

        {/* Empty welcome prompt */}
        {!analysis && !loading && (
          <div className="card card-pad" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16, flexWrap: "wrap" }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: "#052d36" }}>
                Ready to evaluate your corridor
              </h2>
              <p style={{ margin: "4px 0 0", fontSize: 13, color: "#64748b" }}>
                Click <strong>Analyze 3 Routes</strong> on the left to fetch live routing, ETA-matched weather forecasts, risk scores, and the 0–48 hour heatmap.
              </p>
            </div>
            <button type="button" className="btn btn-accent" onClick={() => runAnalysis()}>
              <Route size={15} />
              Run Default Corridor (Chicago → Denver)
            </button>
          </div>
        )}

        {/* Route Comparison Cards */}
        {analysis && (
          <>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <ShieldCheck size={17} color="#059669" />
                <strong style={{ fontSize: 14, color: "#052d36" }}>
                  Shortest vs. Safest Route Comparison
                </strong>
                <span style={{ fontSize: 12, color: "#64748b" }}>
                  ({analysis.data_sources.join(" • ")})
                </span>
              </div>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={handleSendManualAlert}
                disabled={sendingAlert || !analysisId}
              >
                {sendingAlert ? <Loader2 size={13} className="spin" /> : <Mail size={13} />}
                Send Prior Risk Email Report
              </button>
            </div>

            <div className="route-grid" style={{ marginTop: 0 }}>
              {analysis.routes.map((rt) => {
                const rs = rt.risk_summary;
                const total = Math.max(rt.distance_miles, 1);
                const selected = rt.index === selectedRouteIndex;
                return (
                  <div
                    key={rt.index}
                    className={`route-card ${selected ? "selected" : ""} ${rt.is_recommended ? "recommended" : ""}`}
                    onClick={() => setSelectedRouteIndex(rt.index)}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 13.5, color: "#0f172a" }}>{rt.name}</div>
                        <div style={{ display: "flex", gap: 5, flexWrap: "wrap", marginTop: 5 }}>
                          {rt.is_recommended && (
                            <span className="badge badge-safest">
                              <CheckCircle2 size={11} /> Safest Recommended
                            </span>
                          )}
                          {rt.is_shortest && <span className="badge badge-shortest">Shortest Distance</span>}
                          <span className={riskPillClass(rs.max_risk_level)}>Max: {rs.max_risk_level}</span>
                        </div>
                      </div>
                      <div style={{ textAlign: "right" }}>
                        <div style={{ fontSize: 20, fontWeight: 800, color: rs.safety_score >= 80 ? "#059669" : rs.safety_score >= 55 ? "#d97706" : "#dc2626" }}>
                          {rs.safety_score}
                        </div>
                        <div style={{ fontSize: 10, fontWeight: 600, color: "#64748b", textTransform: "uppercase" }}>
                          Safety /100
                        </div>
                      </div>
                    </div>

                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8, marginTop: 12, fontSize: 12 }}>
                      <div>
                        <div style={{ color: "#64748b", fontSize: 10.5 }}>Distance</div>
                        <strong>{rt.distance_miles.toLocaleString()} mi</strong>
                      </div>
                      <div>
                        <div style={{ color: "#64748b", fontSize: 10.5 }}>Travel Time</div>
                        <strong>{formatDuration(rt.duration_minutes)}</strong>
                      </div>
                      <div>
                        <div style={{ color: "#64748b", fontSize: 10.5 }}>Avg Risk</div>
                        <strong>{rs.average_risk_score.toFixed(2)} / 4</strong>
                      </div>
                    </div>

                    {/* Stacked risk mileage bar */}
                    <div className="mile-bar" title="Mileage breakdown by risk level">
                      <div style={{ width: `${(rs.low_miles / total) * 100}%`, background: "#10b981" }} />
                      <div style={{ width: `${(rs.moderate_miles / total) * 100}%`, background: "#f59e0b" }} />
                      <div style={{ width: `${(rs.high_miles / total) * 100}%`, background: "#f97316" }} />
                      <div style={{ width: `${(rs.severe_miles / total) * 100}%`, background: "#ef4444" }} />
                      <div style={{ width: `${(rs.no_travel_miles / total) * 100}%`, background: "#991b1b" }} />
                    </div>

                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#475569" }}>
                      <span>Severe/NT: <strong>{rs.severe_plus_no_travel_miles} mi</strong></span>
                      <span>High: <strong>{rs.high_miles} mi</strong></span>
                      <span>Low: <strong>{rs.low_miles} mi</strong></span>
                    </div>

                    <div style={{ display: "flex", gap: 10, marginTop: 8, fontSize: 11, color: "#64748b" }}>
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                        <Wind size={11} /> {rs.max_wind_mph} mph
                      </span>
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                        <CloudRain size={11} /> {rs.max_rain_in_hr} in/h
                      </span>
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                        <Snowflake size={11} /> {rs.max_snow_in_hr} in/h
                      </span>
                    </div>

                    {rt.recommendation_reason && (
                      <div style={{ marginTop: 8, paddingTop: 8, borderTop: "1px solid #e2e8f0", fontSize: 11.5, color: "#065f46", fontWeight: 500 }}>
                        {rt.recommendation_reason}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Checkpoints & Safety Precautions Tabs */}
            {activeRoute && (
              <div className="card card-pad">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button
                      type="button"
                      className={`btn btn-sm ${activeTab === "checkpoints" ? "btn-primary" : "btn-outline"}`}
                      onClick={() => setActiveTab("checkpoints")}
                    >
                      <Clock size={13} />
                      {activeRoute.short_label} Checkpoints ({activeRoute.checkpoints.length})
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${activeTab === "precautions" ? "btn-primary" : "btn-outline"}`}
                      onClick={() => setActiveTab("precautions")}
                    >
                      <ShieldCheck size={13} />
                      Safety Precautions ({analysis.safety_precautions.length})
                    </button>
                  </div>
                  <div style={{ fontSize: 12, color: "#64748b" }}>
                    ETA Arrival: <strong>{new Date(activeRoute.arrival_time_iso).toLocaleString()}</strong>
                  </div>
                </div>

                {activeTab === "checkpoints" ? (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Mile</th>
                          <th>ETA</th>
                          <th>Risk Level</th>
                          <th>Wind (mph)</th>
                          <th>Rain (in/hr)</th>
                          <th>Snow (in/hr)</th>
                          <th>Load Rule / Notes</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeRoute.checkpoints.map((cp) => (
                          <tr key={cp.index}>
                            <td><strong>{cp.mile_marker} mi</strong></td>
                            <td>
                              {new Date(cp.eta_iso).toLocaleString(undefined, {
                                month: "short",
                                day: "numeric",
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </td>
                            <td><span className={riskPillClass(cp.risk_level)}>{cp.risk_level}</span></td>
                            <td>{cp.weather.wind_mph}</td>
                            <td>{cp.weather.rain_in_hr}</td>
                            <td>{cp.weather.snow_in_hr}</td>
                            <td style={{ whiteSpace: "normal", minWidth: 220, fontSize: 12, color: cp.load_rule_triggered ? "#991b1b" : "#475569" }}>
                              {cp.load_rule_triggered ? <strong>{cp.load_rule_triggered}</strong> : cp.reasons[0]}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 8, fontSize: 13.5, color: "#1e293b" }}>
                    {analysis.safety_precautions.map((tip, i) => (
                      <li key={i}>{tip}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
};
