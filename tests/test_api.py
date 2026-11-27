"""
Integration and API Test Suite for PoseFit
Tests Flask Blueprints, Security Controls, Session Registry, and Database Persistence.
"""

import unittest
import io
import json
from app import create_app
from core.camera import session_registry
from db.workout_logger import WorkoutLogger


class PoseFitApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.logger = WorkoutLogger()

    def test_pages_render_successfully(self):
        """Verify HTML page routes render with HTTP 200"""
        for route in ["/", "/video_analysis", "/dashboard"]:
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200, f"Route {route} failed")

    def test_exercises_endpoint(self):
        """Verify /exercises returns valid JSON with registered profiles"""
        response = self.client.get("/exercises")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("exercises", data)
        self.assertIn("squat", data["exercises"])
        self.assertIn("bicep_curl", data["exercises"])
        self.assertIn("plank", data["exercises"])
        self.assertGreater(data["count"], 15)

    def test_dashboard_data_endpoint(self):
        """Verify /dashboard_data returns SQLite chart series"""
        # Ensure at least 1 record logged
        self.logger.log_workout("squat", sets=3, reps=12, duration_seconds=120)
        response = self.client.get("/dashboard_data")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("weekly_activity", data)
        self.assertIn("exercise_distribution", data)
        self.assertIn("labels", data["weekly_activity"])
        self.assertIn("values", data["weekly_activity"])

    def test_status_endpoint_and_multi_tenant_registry(self):
        """Verify session resolution and isolation between tenant tokens"""
        # Default session
        resp_default = self.client.get("/status")
        self.assertEqual(resp_default.status_code, 200)
        
        # Isolated tenant session
        tenant_id = "tenant-unit-test-99"
        resp_tenant = self.client.get("/status", headers={"X-Session-ID": tenant_id})
        self.assertEqual(resp_tenant.status_code, 200)
        tenant_status = resp_tenant.get_json()
        self.assertEqual(tenant_status["is_running"], False)

        # Cleanup session
        session_registry.remove_session(tenant_id)

    def test_video_upload_security_whitelist(self):
        """Verify disallowed file extensions are blocked with HTTP 400"""
        bad_files = [
            ("malicious.exe", b"MZ...binary"),
            ("exploit.sh", b"#!/bin/bash\nrm -rf /"),
            ("payload.php", b"<?php echo 'hacked'; ?>"),
            ("info.txt", b"plain text")
        ]
        for fname, content in bad_files:
            payload = {
                "exercise_type": "squat",
                "video": (io.BytesIO(content), fname)
            }
            resp = self.client.post("/api/video/upload", data=payload, content_type="multipart/form-data")
            self.assertEqual(resp.status_code, 400)
            data = resp.get_json()
            self.assertFalse(data["success"])
            self.assertIn("Invalid video format", data["error"])

    def test_video_status_not_found(self):
        """Verify querying non-existent video ID returns HTTP 404"""
        resp = self.client.get("/api/video/status/non-existent-uuid-1234")
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main()
