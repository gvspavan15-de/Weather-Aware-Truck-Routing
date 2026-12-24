import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUpRight, History, Trash2 } from "lucide-react";
import { api } from "../api";
import type { AnalysisHistoryItem } from "../types";

export const HistoryPage: React.FC = () => {
  const [items, setItems] = useState<AnalysisHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadHistory = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getHistory();
      setItems(res.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load saved trip history.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleOpen = async (id: number) => {
    try {
      const res = await api.getHistoryDetail(id);
      navigate("/", { state: { loadedAnalysis: res.data, analysisId: res.analysis_id } });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open saved analysis.");
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteHistory(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete analysis.");
    }
  };

  return (
    <div className="page-container">
      <h1 style={{ margin: 0, fontSize: 22, fontWeight: 800, color: "#052d36" }}>
        Trip History & Prior Analyses
      </h1>
      <p style={{ margin: "4px 0 18px", fontSize: 13, color: "#64748b" }}>
        Re-open any previously evaluated route corridor on the live map or review historical risk conditions.
      </p>

      {error && <div className="alert-banner alert-banner-danger">{error}</div>}

      <div className="card card-pad">
        {items.length === 0 && !loading ? (
          <div style={{ textAlign: "center", padding: "40px 20px" }}>
            <History size={34} color="#94a3b8" />
            <h3 style={{ margin: "10px 0 4px", color: "#334155" }}>No saved analyses yet</h3>
            <p style={{ margin: 0, fontSize: 13, color: "#64748b" }}>
              Every corridor you evaluate in the Route Planner is saved here automatically.
            </p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Origin → Destination</th>
                  <th>Load Weight</th>
                  <th>Interval</th>
                  <th>Max Risk</th>
                  <th>Analyzed At</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.origin_name.split(",")[0]}</strong> →{" "}
                      <strong>{item.destination_name.split(",")[0]}</strong>
                    </td>
                    <td>{item.load_weight_lbs.toLocaleString()} lb</td>
                    <td>{item.sample_interval_miles} mi</td>
                    <td>
                      <span className={`badge risk-pill-${item.overall_max_risk.toLowerCase().replace(/\s+/g, "-")}`}>
                        {item.overall_max_risk}
                      </span>
                    </td>
                    <td>{new Date(item.created_at).toLocaleString()}</td>
                    <td style={{ display: "flex", gap: 6 }}>
                      <button className="btn btn-outline btn-sm" onClick={() => handleOpen(item.id)}>
                        <ArrowUpRight size={13} />
                        Load on Map
                      </button>
                      <button className="btn btn-outline btn-sm" onClick={() => handleDelete(item.id)}>
                        <Trash2 size={13} color="#dc2626" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
