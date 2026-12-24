import React, { useState } from "react";
import { Navigate } from "react-router-dom";
import { CheckCircle2, Loader2, Save } from "lucide-react";
import { useAuth } from "../AuthContext";

export const ProfilePage: React.FC = () => {
  const { user, loading: authLoading, updateProfile } = useAuth();
  const [firstName, setFirstName] = useState(user?.first_name ?? "");
  const [lastName, setLastName] = useState(user?.last_name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [company, setCompany] = useState(user?.company_name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [defaultLoad, setDefaultLoad] = useState(user?.default_load_weight_lbs ?? 32000);
  const [alertsEnabled, setAlertsEnabled] = useState(user?.email_alerts_enabled ?? true);
  const [threshold, setThreshold] = useState(user?.alert_threshold ?? "High");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (authLoading) return null;
  if (!user) return <Navigate to="/auth" replace />;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await updateProfile({
        first_name: firstName,
        last_name: lastName,
        email,
        company_name: company,
        phone,
        default_load_weight_lbs: defaultLoad,
        email_alerts_enabled: alertsEnabled,
        alert_threshold: threshold as "Moderate" | "High" | "Severe" | "No Travel",
      });
      setSavedMsg("Profile and email alert preferences saved successfully.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="page-container" style={{ maxWidth: 640 }}>
      <h1 style={{ margin: 0, fontSize: 22, fontWeight: 800, color: "#052d36" }}>
        Driver Profile & Alert Preferences
      </h1>
      <p style={{ margin: "4px 0 18px", fontSize: 13, color: "#64748b" }}>
        Manage your registered email address and automatic proactive risk alert thresholds.
      </p>

      <div className="card card-pad" style={{ padding: 22 }}>
        {savedMsg && (
          <div className="alert-banner alert-banner-success">
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <CheckCircle2 size={15} /> {savedMsg}
            </span>
          </div>
        )}
        {error && <div className="alert-banner alert-banner-danger">{error}</div>}

        <form onSubmit={handleSave}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="form-group">
              <label className="form-label">First Name</label>
              <input className="input" value={firstName} onChange={(e) => setFirstName(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label">Last Name</label>
              <input className="input" value={lastName} onChange={(e) => setLastName(e.target.value)} />
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Registered Email (for proactive risk alerts)</label>
            <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="form-group">
              <label className="form-label">Company / Fleet</label>
              <input className="input" value={company} onChange={(e) => setCompany(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label">Phone</label>
              <input className="input" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="form-group">
              <label className="form-label">Default Load Weight (lb)</label>
              <input
                className="input"
                type="number"
                min={0}
                max={80000}
                value={defaultLoad}
                onChange={(e) => setDefaultLoad(Number(e.target.value))}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Alert Trigger Threshold</label>
              <select
                className="select"
                value={threshold}
                onChange={(e) => setThreshold(e.target.value as "Moderate" | "High" | "Severe" | "No Travel")}
              >
                <option value="Moderate">Moderate and above</option>
                <option value="High">High and above</option>
                <option value="Severe">Severe and above</option>
                <option value="No Travel">No Travel only</option>
              </select>
            </div>
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 18, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={alertsEnabled}
              onChange={(e) => setAlertsEnabled(e.target.checked)}
            />
            Automatically email me proactive weather & route safety alerts when risks meet my threshold
          </label>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? <Loader2 size={14} className="spin" /> : <Save size={14} />}
            Save Changes
          </button>
        </form>
      </div>
    </div>
  );
};
