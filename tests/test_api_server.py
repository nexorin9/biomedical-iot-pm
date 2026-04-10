"""Tests for Flask API server."""

import os
import sys
from pathlib import Path

# Add src to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

# Change working directory to project root for proper path resolution
os.chdir(project_root)

from api.server import create_app


class TestAPIServer:
    """Test suite for Flask API server endpoints."""

    @classmethod
    def setup_class(cls):
        """Set up test fixtures."""
        # Get absolute paths for data
        equipment_path = str(project_root / "data" / "equipment_sample" / "equipment_ledger.csv")
        sensor_path = str(project_root / "data" / "sensor_sample")
        workorder_path = str(project_root / "data" / "workorder_sample" / "work_orders.csv")

        cls.app = create_app(
            equipment_path=equipment_path,
            sensor_path=sensor_path,
            workorder_path=workorder_path,
        )
        cls.client = cls.app.test_client()

    def test_health_endpoint(self):
        """Test health check endpoint returns correct format."""
        response = self.client.get("/api/health")

        assert response.status_code == 200
        data = response.get_json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "uptime" in data

    def test_get_devices_returns_list(self):
        """Test GET /api/devices returns device list."""
        response = self.client.get("/api/devices")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert "data" in data
        assert isinstance(data["data"], list)

    def test_get_devices_contains_required_fields(self):
        """Test device list items contain required fields."""
        response = self.client.get("/api/devices")

        data = response.get_json()
        devices = data["data"]

        if devices:
            device = devices[0]
            assert "device_id" in device
            assert "device_type" in device
            assert "dept" in device
            assert "status" in device

    def test_get_single_device_success(self):
        """Test GET /api/device/<device_id> returns device details."""
        response = self.client.get("/api/device/CT-001")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert data["data"]["device_id"] == "CT-001"

    def test_get_single_device_not_found(self):
        """Test GET /api/device/<invalid_id> returns 404."""
        response = self.client.get("/api/device/INVALID-ID")

        assert response.status_code == 404
        data = response.get_json()
        assert data["success"] is False

    def test_get_device_features(self):
        """Test GET /api/device/<device_id>/features returns features."""
        response = self.client.get("/api/device/CT-001/features")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert "data" in data

    def test_get_device_history(self):
        """Test GET /api/device/<device_id>/history returns history."""
        response = self.client.get("/api/device/CT-001/history?days=7")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert "data" in data

    def test_get_device_history_invalid_days(self):
        """Test GET /api/device/<device_id>/history with invalid days."""
        response = self.client.get("/api/device/CT-001/history?days=0")

        assert response.status_code == 400
        data = response.get_json()
        assert data["success"] is False

    def test_get_stats(self):
        """Test GET /api/stats returns system statistics."""
        response = self.client.get("/api/stats")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        stats = data["data"]
        assert "total_devices" in stats
        assert "active_alerts" in stats
        assert "device_status" in stats

    def test_get_alerts(self):
        """Test GET /api/alerts returns alert list."""
        response = self.client.get("/api/alerts")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert "data" in data

    def test_get_alerts_with_severity_filter(self):
        """Test GET /api/alerts?severity=critical filters correctly."""
        response = self.client.get("/api/alerts?severity=critical")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True

    def test_get_alerts_count(self):
        """Test GET /api/alerts/count returns alert counts."""
        response = self.client.get("/api/alerts/count")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        count = data["data"]
        assert "total" in count
        assert "critical" in count
        assert "warning" in count
        assert "info" in count

    def test_get_recommendations(self):
        """Test GET /api/recommendations returns recommendations."""
        response = self.client.get("/api/recommendations")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert "data" in data

    def test_get_recommendations_with_top(self):
        """Test GET /api/recommendations?top=5 limits results."""
        response = self.client.get("/api/recommendations?top=5")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert len(data["data"]) <= 5

    def test_get_device_diagnose(self):
        """Test GET /api/device/<device_id>/diagnose returns diagnosis."""
        response = self.client.get("/api/device/CT-001/diagnose")

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        diag = data["data"]
        assert diag["device_id"] == "CT-001"
        assert "current_state" in diag
        assert "failure_probability" in diag
        assert "maintenance_recommendation" in diag

    def test_get_device_diagnose_not_found(self):
        """Test GET /api/device/<invalid_id>/diagnose returns 404."""
        response = self.client.get("/api/device/INVALID-ID/diagnose")

        assert response.status_code == 404

    def test_realtime_sensor_endpoint(self):
        """Test POST /api/realtime/sensor accepts sensor data."""
        response = self.client.post(
            "/api/realtime/sensor",
            json=[
                {
                    "device_id": "CT-001",
                    "temperature": 36.5,
                    "pressure": 101.3,
                    "power_draw": 80000,
                    "vibration": 0.5,
                }
            ],
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["success"] is True
        assert data["data"]["received"] == 1

    def test_404_on_unknown_endpoint(self):
        """Test unknown endpoints return 404."""
        response = self.client.get("/api/unknown/endpoint")

        assert response.status_code == 404


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
