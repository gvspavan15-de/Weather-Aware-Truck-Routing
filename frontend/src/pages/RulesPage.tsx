import React from "react";
import { ShieldAlert, Scale, Trophy } from "lucide-react";

export const RulesPage: React.FC = () => {
  return (
    <div className="page-container">
      <h1 style={{ margin: 0, fontSize: 22, fontWeight: 800, color: "#052d36" }}>
        Risk Thresholds, Load Rules & Ranking Logic
      </h1>
      <p style={{ margin: "4px 0 20px", fontSize: 13, color: "#64748b" }}>
        Exact classification rules enforced by the Spotter RouteGuard backend risk engine at every sampled checkpoint.
      </p>

      <div className="card card-pad" style={{ marginBottom: 16 }}>
        <h2 style={{ margin: "0 0 12px", fontSize: 16, display: "flex", alignItems: "center", gap: 8, color: "#052d36" }}>
          <ShieldAlert size={18} color="#ea580c" /> Weather Risk Thresholds
        </h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Condition</th>
                <th><span className="badge risk-pill-low">Low</span></th>
                <th><span className="badge risk-pill-moderate">Moderate</span></th>
                <th><span className="badge risk-pill-high">High</span></th>
                <th><span className="badge risk-pill-severe">Severe</span></th>
                <th><span className="badge risk-pill-no-travel">No Travel</span></th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Wind</strong></td>
                <td>&lt; 25 mph</td>
                <td>25–34 mph</td>
                <td>35–44 mph</td>
                <td>45–54 mph</td>
                <td>&ge; 55 mph</td>
              </tr>
              <tr>
                <td><strong>Rain</strong></td>
                <td>&lt; 0.10 in/hr</td>
                <td>0.10–0.25 in/hr</td>
                <td>0.25–0.50 in/hr</td>
                <td>0.50–1.00 in/hr</td>
                <td>&gt; 1.00 in/hr</td>
              </tr>
              <tr>
                <td><strong>Snow</strong></td>
                <td>&lt; 0.5 in/hr</td>
                <td>0.5–1.0 in/hr</td>
                <td>1.0–2.0 in/hr</td>
                <td>2.0–3.0 in/hr</td>
                <td>&gt; 3.0 in/hr</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <div className="card card-pad">
          <h2 style={{ margin: "0 0 12px", fontSize: 16, display: "flex", alignItems: "center", gap: 8, color: "#052d36" }}>
            <Scale size={18} color="#0ea5e9" /> Load Weight Rules
          </h2>
          <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 10, fontSize: 13.5 }}>
            <li><strong>&ge; 55 mph wind</strong> &rarr; <span className="badge risk-pill-no-travel">No Travel</span> for any load weight</li>
            <li><strong>45–54 mph wind + &gt; 30,000 lb</strong> &rarr; <span className="badge risk-pill-no-travel">No Travel</span></li>
            <li><strong>35–44 mph wind + &gt; 40,000 lb</strong> &rarr; <span className="badge risk-pill-severe">Severe</span></li>
          </ul>
        </div>

        <div className="card card-pad">
          <h2 style={{ margin: "0 0 12px", fontSize: 16, display: "flex", alignItems: "center", gap: 8, color: "#052d36" }}>
            <Trophy size={18} color="#059669" /> Route Recommendation Priority
          </h2>
          <ol style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 8, fontSize: 13.5 }}>
            <li>Fewest <strong>No Travel</strong> &amp; <strong>Severe</strong> miles</li>
            <li>Fewest <strong>High</strong> risk miles</li>
            <li>Lowest <strong>average risk score</strong> across checkpoints</li>
            <li>Shortest <strong>travel time</strong> (tie-breaker)</li>
          </ol>
        </div>
      </div>
    </div>
  );
};
