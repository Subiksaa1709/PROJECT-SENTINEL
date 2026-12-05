import os
import tempfile
import unittest
from fastapi.testclient import TestClient

# Force isolated temporary SQLite database for test suite
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["SECRET_KEY"] = "test-secret-key-project-sentinel-2026-ci"
os.environ["AI_PROVIDER"] = "demonstration"

from app.database.connection import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


class SentinelIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        engine.dispose()
        if os.path.exists(_tmp_db.name):
            os.remove(_tmp_db.name)

    def _register(self, email: str, name: str = "Operator"):
        res = self.client.post(
            "/api/auth/register",
            json={"email": email, "full_name": name, "password": "StrongPassword123!", "role": "SRE"},
        )
        self.assertEqual(res.status_code, 201, res.text)
        return res.json()["data"]["access_token"]

    def test_multi_user_isolation_and_full_workflow(self):
        # Register 4 independent users to verify no 3-user cap
        tokens = [self._register(f"user{i}@sentinel-ops.example.com", f"User {i}") for i in range(1, 5)]
        h1 = {"Authorization": f"Bearer {tokens[0]}"}
        h2 = {"Authorization": f"Bearer {tokens[1]}"}

        # User 1 sees seeded starter services
        svc_res = self.client.get("/api/services", headers=h1)
        self.assertEqual(svc_res.status_code, 200)
        svcs = svc_res.json()["data"]
        self.assertEqual(len(svcs), 4)
        target_id = svcs[0]["id"]

        # User 2 cannot access User 1's service
        iso_res = self.client.get(f"/api/services/{target_id}", headers=h2)
        self.assertEqual(iso_res.status_code, 404)

        # Run simulated monitoring with anomaly injection
        mon_res = self.client.post(
            "/api/monitoring/run",
            headers=h1,
            json={"simulate_anomaly": True, "target_service_id": target_id},
        )
        self.assertEqual(mon_res.status_code, 200, mon_res.text)
        mon_data = mon_res.json()["data"]
        self.assertGreaterEqual(mon_data["anomalies_detected"], 1)
        self.assertEqual(mon_data["incidents_created"], 1)
        inc_id = mon_data["created_incidents"][0]["id"]

        # User 2 cannot read User 1's incident
        self.assertEqual(self.client.get(f"/api/incidents/{inc_id}", headers=h2).status_code, 404)

        # AI insight generation (demonstration fallback when no key configured)
        ai_res = self.client.post(
            "/api/ai-insights/generate",
            headers=h1,
            json={"insight_type": "INCIDENT_ANALYSIS", "incident_id": inc_id},
        )
        self.assertEqual(ai_res.status_code, 201, ai_res.text)
        self.assertTrue(ai_res.json()["data"]["is_demonstration"])

        perf_ai = self.client.post(
            "/api/ai-insights/generate",
            headers=h1,
            json={"insight_type": "PERFORMANCE_RECOMMENDATION", "service_id": target_id},
        )
        self.assertEqual(perf_ai.status_code, 201, perf_ai.text)
        self.assertIn("Performance Optimization", perf_ai.json()["data"]["title"])

        # RCA confirmation succeeds when supporting anomaly evidence exists
        rca_list = self.client.get("/api/root-cause", headers=h1).json()["data"]
        self.assertGreaterEqual(len(rca_list), 1)
        rca_id = rca_list[0]["id"]
        confirm_res = self.client.patch(f"/api/root-cause/{rca_id}/confirm", headers=h1)
        self.assertEqual(confirm_res.status_code, 200)
        self.assertTrue(confirm_res.json()["data"]["is_confirmed"])

        # Manual incident without supporting evidence cannot confirm RCA
        man_inc = self.client.post(
            "/api/incidents",
            headers=h1,
            json={
                "service_id": target_id,
                "title": "Manual Latency Observation",
                "description": "Operator observed sporadic slow responses.",
                "severity": "MEDIUM",
                "recommended_action": "REDUCE_LOAD",
            },
        )
        self.assertEqual(man_inc.status_code, 201, man_inc.text)
        man_inc_id = man_inc.json()["data"]["id"]
        man_detail = self.client.get(f"/api/incidents/{man_inc_id}", headers=h1).json()["data"]
        man_rca_id = man_detail["root_causes"][0]["id"]
        bad_confirm = self.client.patch(f"/api/root-cause/{man_rca_id}/confirm", headers=h1)
        self.assertEqual(bad_confirm.status_code, 409)

        # Real telemetry service creation + ingestion + protection against simulated overwrite
        real_svc = self.client.post(
            "/api/services",
            headers=h1,
            json={
                "service_key": "svc-real-prod",
                "name": "Real Production Gateway",
                "data_source": "REAL_TELEMETRY",
            },
        )
        self.assertEqual(real_svc.status_code, 201, real_svc.text)
        real_svc_id = real_svc.json()["data"]["id"]

        ingest_res = self.client.post(
            "/api/monitoring/ingest",
            headers=h1,
            json={
                "service_id": real_svc_id,
                "cpu_usage": 48.5,
                "memory_usage": 61.2,
                "network_traffic_mbps": 210.0,
                "response_time_ms": 135.0,
                "availability_pct": 99.99,
            },
        )
        self.assertEqual(ingest_res.status_code, 201, ingest_res.text)
        self.assertEqual(ingest_res.json()["data"]["data_source"], "REAL_TELEMETRY")

        sim_on_real = self.client.post(
            "/api/monitoring/run",
            headers=h1,
            json={"simulate_anomaly": True, "target_service_id": real_svc_id},
        )
        self.assertEqual(sim_on_real.status_code, 409)

        # Settings update persistence
        set_res = self.client.patch(
            "/api/settings",
            headers=h1,
            json={"full_name": "Updated Operator", "cpu_warning_threshold": 72},
        )
        self.assertEqual(set_res.status_code, 200)
        self.assertEqual(set_res.json()["data"]["full_name"], "Updated Operator")

        # Cannot resolve directly without verified recovery
        bad_resolve = self.client.patch(
            f"/api/incidents/{inc_id}/status",
            headers=h1,
            json={"status": "RESOLVED"},
        )
        self.assertIn(bad_resolve.status_code, (400, 409))

        # Request -> Approve -> Execute -> Verify simulated recovery
        req_rec = self.client.post(
            f"/api/recovery/{inc_id}/request",
            headers=h1,
            json={"action_type": "RESTART_SERVICE", "notes": "Simulated test recovery"},
        )
        self.assertEqual(req_rec.status_code, 201, req_rec.text)
        rec_id = req_rec.json()["data"]["id"]

        app_rec = self.client.post(
            f"/api/recovery/{rec_id}/approve",
            headers=h1,
            json={"approved": True, "comment": "Approved for simulation"},
        )
        self.assertEqual(app_rec.status_code, 200)

        exec_rec = self.client.post(f"/api/recovery/{rec_id}/execute", headers=h1)
        self.assertEqual(exec_rec.status_code, 200)
        self.assertTrue(exec_rec.json()["data"]["is_simulated"])

        ver_rec = self.client.post(f"/api/recovery/{rec_id}/verify", headers=h1)
        self.assertEqual(ver_rec.status_code, 200)
        self.assertEqual(ver_rec.json()["data"]["outcome"], "RECOVERY_SUCCESSFUL")

        # Incident is now RESOLVED
        inc_detail = self.client.get(f"/api/incidents/{inc_id}", headers=h1).json()["data"]
        self.assertEqual(inc_detail["status"], "RESOLVED")

        # CSV export succeeds
        csv_res = self.client.get("/api/reports/export?scope=incidents", headers=h1)
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("incident_code", csv_res.text)

        # Logout revokes token
        out_res = self.client.post("/api/auth/logout", headers=h1)
        self.assertEqual(out_res.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me", headers=h1).status_code, 401)
