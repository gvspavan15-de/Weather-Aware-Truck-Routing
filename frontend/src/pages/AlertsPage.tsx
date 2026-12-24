import React, { useEffect, useState } from "react";
import { Mail, RefreshCw, ShieldAlert } from "lucide-react";
import { api } from "../api";
import type { RiskAlertLog } from "../types";

export const AlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<RiskAlertLog[]>([]);
  const [smtpConfigured, setSmtpConfigured] = useState(false);
  const [selected, setSelected] = useState<RiskAlertLog | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAlerts = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAlerts();
      setAlerts(res.results);
      setSmtpConfigured(res.smtp_configured);
      if (res.results.length > 0 && !selected) {
        setSelected(res.results[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load email alerts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, []);

  return (
    <div className="page-container">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, marginBottom: 16 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22, fontWeight: 800, color: "#052d36" }}>
            Proactive Risk Email Alerts
          </h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "#64748b" }}>
            Automatic weather and route-change warnings sent to your registered email before hazardous checkpoints.
          </p>
        </div>
        <button className="btn btn-outline" onClick={loadAlerts} disabled={loading}>
          <RefreshCw size={14} className={loading ? "spin" : ""} />
          Refresh Alerts
        </button>
      </div>

      <div className={`alert-banner ${smtpConfigured ? "alert-banner-success" : "alert-banner-info"}`}>
        <div>
          <strong>Email Delivery Mode: </strong>
          {smtpConfigured
            ? "Live SMTP configured — alerts are delivered directly to recipient inboxes and logged below."
            : "In-App Preview & Console Mode — configure EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in backend/.env to enable external SMTP delivery. Every generated email is fully rendered and stored below with zero errors."}
        </div>
      </div>

      {error && <div className="alert-banner alert-banner-danger">{error}</div>}

      {alerts.length === 0 && !loading ? (
        <div className="card card-pad" style={{ textAlign: "center", padding: "48px 24px" }}>
          <Mail size={36} color="#94a3b8" />
          <h3 style={{ margin: "12px 0 6px", color: "#334155" }}>No risk alert emails yet</h3>
          <p style={{ margin: 0, fontSize: 13, color: "#64748b" }}>
            Run a route analysis with an email address or click <strong>Send Prior Risk Email Report</strong> on the Route Planner.
          </p>
        </div>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "360px 1fr", gap: 16 }}>
          <div className="card" style={{ overflow: "hidden", alignSelf: "start" }}>
            {alerts.map((al) => (
              <div
                key={al.id}
                onClick={() => setSelected(al)}
                style={{
                  padding: "13px 14px",
                  borderBottom: "1px solid #e2e8f0",
                  cursor: "pointer",
                  background: selected?.id === al.id ? "#f0f9ff" : "#fff",
                  borderLeft: selected?.id === al.id ? "3px solid #0ea5e9" : "3px solid transparent",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 4 }}>
                  <span className={`badge risk-pill-${al.risk_level.toLowerCase().replace(/\s+/g, "-")}`}>
                    <ShieldAlert size={11} />
                    {al.risk_level}
                  </span>
                  <span style={{ fontSize: 11, color: "#64748b" }}>
                    {new Date(al.sent_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                  </span>
                </div>
                <div style={{ fontWeight: 700, fontSize: 13, color: "#0f172a" }}>{al.subject}</div>
                <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 3 }}>To: {al.recipient_email}</div>
              </div>
            ))}
          </div>

          <div className="card card-pad">
            {selected ? (
              <>
                <div style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 12, marginBottom: 14 }}>
                  <h2 style={{ margin: 0, fontSize: 17, fontWeight: 800, color: "#052d36" }}>{selected.subject}</h2>
                  <div style={{ fontSize: 12, color: "#64748b", marginTop: 5 }}>
                    <strong>Recipient:</strong> {selected.recipient_email} &nbsp;|&nbsp;{" "}
                    <strong>Status:</strong> {selected.delivery_status} ({selected.delivery_mode}) &nbsp;|&nbsp;{" "}
                    <strong>Trigger:</strong> {selected.trigger_type}
                  </div>
                </div>
                <iframe
                  title="Email alert preview"
                  srcDoc={selected.body_html}
                  sandbox=""
                  style={{ width: "100%", height: 520, border: "1px solid #e2e8f0", borderRadius: 8, background: "#fff" }}
                />
              </>
            ) : (
              <div style={{ color: "#64748b", fontSize: 13 }}>Select an alert from the left to inspect its email content.</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
