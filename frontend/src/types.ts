export interface UserProfile {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  company_name: string;
  phone: string;
  default_load_weight_lbs: number;
  email_alerts_enabled: boolean;
  alert_threshold: "Moderate" | "High" | "Severe" | "No Travel";
}

export interface LocationOption {
  name: string;
  lat: number;
  lng: number;
  country?: string;
}

export interface WeatherReading {
  wind_mph: number;
  wind_gust_mph?: number;
  rain_in_hr: number;
  snow_in_hr: number;
  temp_f: number;
  weather_code?: number;
  source: string;
}

export interface Checkpoint {
  index: number;
  mile_marker: number;
  lat: number;
  lng: number;
  eta_minutes: number;
  eta_iso: string;
  eta_hour_offset: number;
  weather: WeatherReading;
  risk_score: number;
  risk_level: "Low" | "Moderate" | "High" | "Severe" | "No Travel";
  color: string;
  wind_risk: string;
  rain_risk: string;
  snow_risk: string;
  load_rule_triggered: string | null;
  reasons: string[];
}

export interface RiskSummary {
  low_miles: number;
  moderate_miles: number;
  high_miles: number;
  severe_miles: number;
  no_travel_miles: number;
  severe_plus_no_travel_miles: number;
  average_risk_score: number;
  max_risk_score: number;
  max_risk_level: "Low" | "Moderate" | "High" | "Severe" | "No Travel";
  max_wind_mph: number;
  max_rain_in_hr: number;
  max_snow_in_hr: number;
  safety_score: number;
  risk_counts: Record<string, number>;
}

export interface RouteOption {
  index: number;
  name: string;
  short_label: string;
  line_color: string;
  source: string;
  distance_miles: number;
  duration_minutes: number;
  arrival_time_iso: string;
  coordinates: [number, number][];
  checkpoints: Checkpoint[];
  risk_summary: RiskSummary;
  is_recommended: boolean;
  is_shortest: boolean;
  badges: string[];
  recommendation_reason: string;
}

export interface AnalysisData {
  origin: LocationOption;
  destination: LocationOption;
  departure_time_iso: string;
  load_weight_lbs: number;
  sample_interval_miles: number;
  recommended_route_index: number;
  shortest_route_index: number;
  overall_max_risk: "Low" | "Moderate" | "High" | "Severe" | "No Travel";
  overall_max_risk_color: string;
  has_risk_warning: boolean;
  worst_checkpoint: (Checkpoint & { route_label?: string }) | null;
  shortest_vs_safest: {
    same_route: boolean;
    recommended_route: string;
    shortest_route: string;
    distance_delta_miles: number;
    time_delta_minutes: number;
    severe_miles_avoided: number;
    high_miles_avoided: number;
  };
  safety_precautions: string[];
  routes: RouteOption[];
  // [lat, lng, risk_score, wind_mph, rain_in_hr, snow_in_hr]
  heatmap_frames: Record<string, [number, number, number, number, number, number][]>;
  data_sources: string[];
  generated_at_iso: string;
}

export interface AnalysisHistoryItem {
  id: number;
  origin_name: string;
  destination_name: string;
  departure_time: string;
  load_weight_lbs: number;
  sample_interval_miles: number;
  recommended_route_index: number;
  shortest_route_index: number;
  overall_max_risk: string;
  data_source_summary: string;
  created_at: string;
}

export interface RiskAlertLog {
  id: number;
  analysis: number | null;
  recipient_email: string;
  subject: string;
  risk_level: string;
  trigger_type: string;
  recommended_action: string;
  safety_precautions: string[];
  body_text: string;
  body_html: string;
  delivery_status: string;
  delivery_mode: string;
  error_message: string;
  sent_at: string;
}
