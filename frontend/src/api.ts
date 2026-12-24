import type {
  AnalysisData,
  AnalysisHistoryItem,
  LocationOption,
  RiskAlertLog,
  UserProfile,
} from "./types";

const TOKEN_KEY = "spotter_routeguard_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Token ${token}`;
  }

  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...options, headers });
  } catch {
    throw new Error(
      "Unable to reach the backend server. Please verify the Django API is running on http://127.0.0.1:8000."
    );
  }

  const contentType = res.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await res.json() : null;

  if (!res.ok) {
    const errMsg =
      payload?.error ||
      payload?.detail ||
      (res.status === 401
        ? "Please sign in to continue."
        : res.status === 403
          ? "You do not have permission for this action."
          : res.status === 404
            ? "The requested resource was not found."
            : `Request failed (${res.status}). Please try again.`);
    throw new Error(errMsg);
  }

  return payload as T;
}

export const api = {
  health: () => apiFetch<{ ok: boolean; smtp_configured: boolean; email_mode: string }>("/health/"),

  register: (body: {
    full_name: string;
    email: string;
    password: string;
    company_name?: string;
    phone?: string;
    default_load_weight_lbs?: number;
    email_alerts_enabled?: boolean;
    alert_threshold?: string;
  }) =>
    apiFetch<{ ok: boolean; token: string; user: UserProfile }>("/auth/register/", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  login: (email: string, password: string) =>
    apiFetch<{ ok: boolean; token: string; user: UserProfile }>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  logout: () => apiFetch<{ ok: boolean }>("/auth/logout/", { method: "POST" }),

  getProfile: () => apiFetch<{ ok: boolean; user: UserProfile }>("/auth/me/"),

  updateProfile: (body: Partial<UserProfile>) =>
    apiFetch<{ ok: boolean; user: UserProfile }>("/auth/me/", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  searchLocations: (q: string) =>
    apiFetch<{ ok: boolean; results: LocationOption[] }>(
      `/locations/search/?q=${encodeURIComponent(q)}`
    ),

  analyzeRoutes: (body: {
    origin: string;
    destination: string;
    origin_lat?: number | null;
    origin_lng?: number | null;
    destination_lat?: number | null;
    destination_lng?: number | null;
    departure_time: string;
    load_weight_lbs: number;
    sample_interval_miles: 10 | 25 | 50;
    alert_email?: string;
    auto_send_alert?: boolean;
  }) =>
    apiFetch<{
      ok: boolean;
      analysis_id: number;
      data: AnalysisData;
      alert_triggered: RiskAlertLog | null;
    }>("/routes/analyze/", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getHistory: () => apiFetch<{ ok: boolean; results: AnalysisHistoryItem[] }>("/routes/history/"),

  getHistoryDetail: (id: number) =>
    apiFetch<{ ok: boolean; analysis_id: number; data: AnalysisData }>(`/routes/history/${id}/`),

  deleteHistory: (id: number) =>
    apiFetch<{ ok: boolean }>(`/routes/history/${id}/`, { method: "DELETE" }),

  getAlerts: () =>
    apiFetch<{ ok: boolean; smtp_configured: boolean; results: RiskAlertLog[] }>("/alerts/"),

  sendAlertEmail: (analysis_id: number, email?: string) =>
    apiFetch<{ ok: boolean; message: string; alert: RiskAlertLog }>("/alerts/send/", {
      method: "POST",
      body: JSON.stringify({ analysis_id, email }),
    }),
};
