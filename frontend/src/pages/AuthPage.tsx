import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2, LogIn, UserPlus } from "lucide-react";
import { useAuth } from "../AuthContext";

export const AuthPage: React.FC = () => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [companyName, setCompanyName] = useState("Spotter Fleet");
  const [defaultLoad, setDefaultLoad] = useState(34000);
  const [alertThreshold, setAlertThreshold] = useState("High");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          company_name: companyName.trim(),
          default_load_weight_lbs: defaultLoad,
          email_alerts_enabled: true,
          alert_threshold: alertThreshold,
        });
      }
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-container" style={{ maxWidth: 460 }}>
      <div className="card card-pad" style={{ padding: 24 }}>
        <div style={{ textAlign: "center", marginBottom: 18 }}>
          <h1 style={{ margin: 0, fontSize: 21, fontWeight: 800, color: "#052d36" }}>
            {mode === "login" ? "Sign In to RouteGuard" : "Create Driver Account"}
          </h1>
          <p style={{ margin: "6px 0 0", fontSize: 13, color: "#64748b" }}>
            Save route history and receive proactive weather risk alerts directly to your registered email.
          </p>
        </div>

        <div className="segmented" style={{ gridTemplateColumns: "1fr 1fr", marginBottom: 16 }}>
          <button type="button" className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>
            Sign In
          </button>
          <button type="button" className={mode === "register" ? "active" : ""} onClick={() => setMode("register")}>
            Register
          </button>
        </div>

        {error && <div className="alert-banner alert-banner-danger">{error}</div>}

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input
                className="input"
                type="text"
                placeholder="e.g., Alex Morgan"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label">Registered Email Address</label>
            <input
              className="input"
              type="email"
              placeholder="driver@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              className="input"
              type="password"
              minLength={6}
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {mode === "register" && (
            <>
              <div className="form-group">
                <label className="form-label">Fleet / Company Name</label>
                <input
                  className="input"
                  type="text"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <div className="form-group">
                  <label className="form-label">Default Load (lb)</label>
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
                  <label className="form-label">Email Alert Level</label>
                  <select
                    className="select"
                    value={alertThreshold}
                    onChange={(e) => setAlertThreshold(e.target.value)}
                  >
                    <option value="Moderate">Moderate+</option>
                    <option value="High">High+</option>
                    <option value="Severe">Severe+</option>
                    <option value="No Travel">No Travel only</option>
                  </select>
                </div>
              </div>
            </>
          )}

          <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "11px" }} disabled={loading}>
            {loading ? <Loader2 size={15} className="spin" /> : mode === "login" ? <LogIn size={15} /> : <UserPlus size={15} />}
            {mode === "login" ? "Sign In" : "Create Account & Enable Alerts"}
          </button>
        </form>
      </div>
    </div>
  );
};
