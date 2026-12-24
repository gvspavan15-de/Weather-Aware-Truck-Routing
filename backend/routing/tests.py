from datetime import datetime, timezone
from django.test import TestCase
from rest_framework.test import APIClient

from .email_service import send_proactive_risk_email
from .risk_engine import (
    classify_rain,
    classify_snow,
    classify_wind,
    evaluate_checkpoint_risk,
    rank_routes,
)


class RiskEngineTests(TestCase):
    def test_wind_thresholds(self):
        self.assertEqual(classify_wind(24.9)[1], "Low")
        self.assertEqual(classify_wind(25.0)[1], "Moderate")
        self.assertEqual(classify_wind(34.9)[1], "Moderate")
        self.assertEqual(classify_wind(35.0)[1], "High")
        self.assertEqual(classify_wind(44.9)[1], "High")
        self.assertEqual(classify_wind(45.0)[1], "Severe")
        self.assertEqual(classify_wind(54.9)[1], "Severe")
        self.assertEqual(classify_wind(55.0)[1], "No Travel")

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.09)[1], "Low")
        self.assertEqual(classify_rain(0.10)[1], "Moderate")
        self.assertEqual(classify_rain(0.25)[1], "High")
        self.assertEqual(classify_rain(0.50)[1], "Severe")
        self.assertEqual(classify_rain(1.01)[1], "No Travel")

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.49)[1], "Low")
        self.assertEqual(classify_snow(0.5)[1], "Moderate")
        self.assertEqual(classify_snow(1.0)[1], "High")
        self.assertEqual(classify_snow(2.0)[1], "Severe")
        self.assertEqual(classify_snow(3.1)[1], "No Travel")

    def test_load_rules(self):
        # >=55 mph is No Travel for any load (even empty)
        r1 = evaluate_checkpoint_risk(55.0, 0.0, 0.0, 0)
        self.assertEqual(r1["risk_level"], "No Travel")

        # 45-54 mph + >30,000 lb -> No Travel
        r2 = evaluate_checkpoint_risk(48.0, 0.0, 0.0, 35000)
        self.assertEqual(r2["risk_level"], "No Travel")
        self.assertIsNotNone(r2["load_rule_triggered"])

        # 45-54 mph + <=30,000 lb -> Severe (not upgraded to No Travel)
        r3 = evaluate_checkpoint_risk(48.0, 0.0, 0.0, 30000)
        self.assertEqual(r3["risk_level"], "Severe")

        # 35-44 mph + >40,000 lb -> Severe
        r4 = evaluate_checkpoint_risk(40.0, 0.0, 0.0, 42000)
        self.assertEqual(r4["risk_level"], "Severe")
        self.assertIsNotNone(r4["load_rule_triggered"])

        # 35-44 mph + <=40,000 lb -> High
        r5 = evaluate_checkpoint_risk(40.0, 0.0, 0.0, 40000)
        self.assertEqual(r5["risk_level"], "High")

    def test_route_ranking_priority(self):
        routes = [
            {
                "distance_miles": 100,
                "duration_minutes": 95,
                "risk_summary": {
                    "no_travel_miles": 0,
                    "severe_miles": 25,
                    "high_miles": 10,
                    "average_risk_score": 1.2,
                },
            },
            {
                "distance_miles": 125,
                "duration_minutes": 120,
                "risk_summary": {
                    "no_travel_miles": 0,
                    "severe_miles": 0,
                    "high_miles": 0,
                    "average_risk_score": 0.4,
                },
            },
            {
                "distance_miles": 115,
                "duration_minutes": 110,
                "risk_summary": {
                    "no_travel_miles": 0,
                    "severe_miles": 0,
                    "high_miles": 20,
                    "average_risk_score": 0.8,
                },
            },
        ]
        rec_idx, short_idx = rank_routes(routes)
        self.assertEqual(rec_idx, 1)  # Safest (fewest severe, fewest high)
        self.assertEqual(short_idx, 0)  # Shortest distance


class ApiFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_and_clean_404(self):
        res = self.client.get("/api/health/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        nf = self.client.get("/api/does-not-exist/")
        self.assertEqual(nf.status_code, 404)
        self.assertFalse(nf.json()["ok"])

    def test_register_login_and_profile(self):
        reg = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "Alex Driver",
                "email": "alex@spotter-test.com",
                "password": "securepassword123",
                "default_load_weight_lbs": 38000,
                "alert_threshold": "High",
            },
            format="json",
        )
        self.assertEqual(reg.status_code, 201)
        token = reg.json()["token"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], "alex@spotter-test.com")

        upd = self.client.patch("/api/auth/me/", {"default_load_weight_lbs": 45000}, format="json")
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["user"]["default_load_weight_lbs"], 45000)

    def test_proactive_email_alert_logged(self):
        sample_data = {
            "origin": {"name": "Chicago, Illinois, USA", "lat": 41.8781, "lng": -87.6298},
            "destination": {"name": "Denver, Colorado, USA", "lat": 39.7392, "lng": -104.9903},
            "departure_time_iso": datetime.now(timezone.utc).isoformat(),
            "load_weight_lbs": 42000,
            "recommended_route_index": 1,
            "shortest_route_index": 0,
            "overall_max_risk": "Severe",
            "worst_checkpoint": {
                "route_label": "Route 1",
                "mile_marker": 450,
                "lat": 40.8,
                "lng": -96.5,
                "eta_iso": datetime.now(timezone.utc).isoformat(),
                "weather": {"wind_mph": 42.0, "rain_in_hr": 0.1, "snow_in_hr": 0.0},
            },
            "routes": [
                {
                    "name": "Route 1: Primary Corridor",
                    "short_label": "Route 1",
                    "distance_miles": 1002.0,
                    "duration_minutes": 920.0,
                    "is_recommended": False,
                    "is_shortest": True,
                    "risk_summary": {
                        "max_risk_level": "Severe",
                        "severe_plus_no_travel_miles": 75.0,
                        "high_miles": 50.0,
                        "average_risk_score": 1.6,
                        "safety_score": 61,
                        "max_wind_mph": 42.0,
                        "max_rain_in_hr": 0.1,
                        "max_snow_in_hr": 0.0,
                    },
                },
                {
                    "name": "Route 2: Southern Bypass",
                    "short_label": "Route 2",
                    "distance_miles": 1054.0,
                    "duration_minutes": 975.0,
                    "is_recommended": True,
                    "is_shortest": False,
                    "risk_summary": {
                        "max_risk_level": "Moderate",
                        "severe_plus_no_travel_miles": 0.0,
                        "high_miles": 0.0,
                        "average_risk_score": 0.4,
                        "safety_score": 94,
                        "max_wind_mph": 26.0,
                        "max_rain_in_hr": 0.0,
                        "max_snow_in_hr": 0.0,
                    },
                },
            ],
            "safety_precautions": ["Heavy load: Increase following distance."],
        }
        log = send_proactive_risk_email("driver@spotter-test.com", sample_data, force=True)
        self.assertIsNotNone(log)
        self.assertEqual(log.risk_level, "Severe")
        self.assertIn("CHANGE ROUTE", log.recommended_action)
