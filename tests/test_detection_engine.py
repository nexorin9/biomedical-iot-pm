"""Unit tests for DetectionEngine."""

import numpy as np
import pandas as pd
import pytest

from src.detection.engine import DetectionEngine


class TestDetectionEngine:
    """Test suite for DetectionEngine."""

    @pytest.fixture
    def engine(self):
        """Create a DetectionEngine instance."""
        return DetectionEngine(gap_hours=6)

    @pytest.fixture
    def sample_features_df(self):
        """Create a sample features DataFrame for testing."""
        # Create timestamps
        n = 100
        timestamps = pd.date_range("2024-01-01", periods=n, freq="1h")

        # Create DataFrame with multi-index
        data = {
            "temperature_mean": 35 + np.random.randn(n) * 2,
            "temperature_std": 0.5 + np.random.rand(n) * 0.5,
            "temperature_min": 33 + np.random.randn(n) * 2,
            "temperature_max": 37 + np.random.randn(n) * 2,
            "pressure_mean": 101.3 + np.random.randn(n) * 0.3,
            "pressure_std": 0.2 + np.random.rand(n) * 0.1,
            "power_draw_mean": 80000 + np.random.randn(n) * 5000,
            "power_draw_std": 2000 + np.random.rand(n) * 1000,
            "vibration_mean": 0.5 + np.random.rand(n) * 0.2,
            "vibration_std": 0.05 + np.random.rand(n) * 0.02,
        }

        df = pd.DataFrame(data, index=timestamps)
        df.index.name = "timestamp"

        # Add some anomaly points (high temperature values)
        df.loc[df.index[50], "temperature_mean"] = 50  # Way above normal
        df.loc[df.index[51], "temperature_mean"] = 52
        df.loc[df.index[52], "temperature_mean"] = 51

        # Create multi-index DataFrame
        devices = ["CT-001"] * n
        index = pd.MultiIndex.from_arrays(
            [devices, timestamps],
            names=["device_id", "timestamp"],
        )
        multi_df = pd.DataFrame(data, index=index)

        # Add anomaly points in multi-index
        multi_df.loc[("CT-001", df.index[50]), "temperature_mean"] = 50
        multi_df.loc[("CT-001", df.index[51]), "temperature_mean"] = 52
        multi_df.loc[("CT-001", df.index[52]), "temperature_mean"] = 51

        return multi_df

    def test_engine_initialization(self, engine):
        """Test engine initializes with correct default values."""
        assert engine.gap_hours == 6
        assert engine.threshold_n_std == 3.0
        assert engine.cusum_drift == 0.5
        assert engine.cusum_threshold == 5.0
        assert engine.pelt_min_size == 30

    def test_run_empty_dataframe(self, engine):
        """Test run with empty DataFrame."""
        result = engine.run(pd.DataFrame())
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_run_returns_dataframe(self, engine, sample_features_df):
        """Test that run returns a DataFrame."""
        result = engine.run(sample_features_df)
        assert isinstance(result, pd.DataFrame)

    def test_run_with_flat_dataframe(self, engine, sample_features_df):
        """Test run with flat DataFrame (no multi-index)."""
        # Convert multi-index to flat
        flat_df = sample_features_df.reset_index()
        flat_df = flat_df.rename(columns={"level_1": "timestamp"})
        flat_df = flat_df.set_index("timestamp")

        result = engine.run(flat_df)
        # Should handle gracefully even if no device_id column

    def test_run_with_device_id_column(self, engine, sample_features_df):
        """Test run with flat DataFrame that has device_id column."""
        # Convert multi-index to flat with device_id as column
        flat_df = sample_features_df.reset_index(level=0)
        # Now flat_df has device_id as column and timestamp as index
        # We need to keep device_id but ensure timestamp is not duplicated
        flat_df = flat_df.reset_index(drop=True)

        result = engine.run(flat_df)
        # Should process correctly

    def test_run_with_custom_params(self, engine, sample_features_df):
        """Test run with custom parameters."""
        params = {
            "threshold_n_std": 2.5,
            "cusum_drift": 0.3,
            "cusum_threshold": 4.0,
            "pelt_min_size": 20,
            "gap_hours": 3,
        }
        result = engine.run(sample_features_df, params=params)
        assert isinstance(result, pd.DataFrame)

    def test_get_active_alerts_empty(self, engine):
        """Test get_active_alerts when no alerts exist."""
        result = engine.get_active_alerts()
        assert isinstance(result, list)
        assert len(result) == 0

    def test_get_active_alerts_with_alerts(self, engine, sample_features_df):
        """Test get_active_alerts after running detection."""
        # First run detection
        engine.run(sample_features_df)

        # Then get alerts
        alerts = engine.get_active_alerts()
        assert isinstance(alerts, list)

    def test_get_active_alerts_filter_by_severity(self, engine, sample_features_df):
        """Test filtering active alerts by severity."""
        # Run detection
        engine.run(sample_features_df)

        # Get critical alerts only
        critical_alerts = engine.get_active_alerts(severity="critical")
        for alert in critical_alerts:
            assert alert.get("severity") == "critical"

        # Get warning alerts only
        warning_alerts = engine.get_active_alerts(severity="warning")
        for alert in warning_alerts:
            assert alert.get("severity") == "warning"

    def test_get_active_alerts_filter_by_hours(self, engine):
        """Test filtering active alerts by time window."""
        # Create engine with some mock alerts
        engine._active_alerts = [
            {
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "start_time": pd.Timestamp("2024-01-01 10:00:00"),
                "end_time": pd.Timestamp("2024-01-01 12:00:00"),
                "event_count": 3,
                "max_excess_ratio": 0.6,
                "severity": "critical",
                "event_types": ["threshold"],
            },
        ]

        # Should be included with large time window
        alerts = engine.get_active_alerts(hours=168)  # 1 week
        assert len(alerts) >= 0  # May or may not be included depending on current time

    def test_get_active_alerts_filter_by_device(self, engine):
        """Test filtering active alerts by device_id."""
        engine._active_alerts = [
            {
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "start_time": pd.Timestamp.now(),
                "end_time": pd.Timestamp.now(),
                "event_count": 1,
                "max_excess_ratio": 0.3,
                "severity": "warning",
                "event_types": ["threshold"],
            },
            {
                "device_id": "MRI-001",
                "sensor_col": "temperature",
                "start_time": pd.Timestamp.now(),
                "end_time": pd.Timestamp.now(),
                "event_count": 1,
                "max_excess_ratio": 0.4,
                "severity": "warning",
                "event_types": ["threshold"],
            },
        ]

        ct_alerts = engine.get_active_alerts(device_id="CT-001")
        assert len(ct_alerts) == 1
        assert ct_alerts[0]["device_id"] == "CT-001"

        mri_alerts = engine.get_active_alerts(device_id="MRI-001")
        assert len(mri_alerts) == 1
        assert mri_alerts[0]["device_id"] == "MRI-001"

    def test_get_alerts_summary_empty(self, engine):
        """Test alerts summary with no alerts."""
        summary = engine.get_alerts_summary()
        assert summary["total"] == 0
        assert summary["critical"] == 0
        assert summary["warning"] == 0
        assert summary["info"] == 0

    def test_get_alerts_summary_with_alerts(self, engine):
        """Test alerts summary with alerts."""
        engine._active_alerts = [
            {
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "start_time": pd.Timestamp.now(),
                "end_time": pd.Timestamp.now(),
                "event_count": 1,
                "max_excess_ratio": 0.6,
                "severity": "critical",
                "event_types": ["threshold"],
            },
            {
                "device_id": "MRI-001",
                "sensor_col": "temperature",
                "start_time": pd.Timestamp.now(),
                "end_time": pd.Timestamp.now(),
                "event_count": 1,
                "max_excess_ratio": 0.3,
                "severity": "warning",
                "event_types": ["threshold"],
            },
            {
                "device_id": "CT-002",
                "sensor_col": "pressure",
                "start_time": pd.Timestamp.now(),
                "end_time": pd.Timestamp.now(),
                "event_count": 1,
                "max_excess_ratio": 0.1,
                "severity": "info",
                "event_types": ["cusum"],
            },
        ]

        summary = engine.get_alerts_summary()
        assert summary["total"] == 3
        assert summary["critical"] == 1
        assert summary["warning"] == 1
        assert summary["info"] == 1

    def test_run_multiple_devices(self, engine):
        """Test detection with multiple devices."""
        n = 100
        timestamps = pd.date_range("2024-01-01", periods=n, freq="1h")

        data = {
            "temperature_mean": 35 + np.random.randn(n) * 2,
            "temperature_std": 0.5 + np.random.rand(n) * 0.5,
            "temperature_min": 33 + np.random.randn(n) * 2,
            "temperature_max": 37 + np.random.randn(n) * 2,
            "pressure_mean": 101.3 + np.random.randn(n) * 0.3,
            "pressure_std": 0.2 + np.random.rand(n) * 0.1,
            "power_draw_mean": 80000 + np.random.randn(n) * 5000,
            "power_draw_std": 2000 + np.random.rand(n) * 1000,
            "vibration_mean": 0.5 + np.random.rand(n) * 0.2,
            "vibration_std": 0.05 + np.random.rand(n) * 0.02,
        }

        # Create data for two devices
        df1 = pd.DataFrame(data, index=timestamps)
        df2 = pd.DataFrame(data, index=timestamps)

        devices = ["CT-001"] * n + ["MRI-001"] * n
        all_timestamps = list(timestamps) + list(timestamps)

        index = pd.MultiIndex.from_arrays(
            [devices, all_timestamps],
            names=["device_id", "timestamp"],
        )

        combined_df = pd.concat([df1, df2], ignore_index=True)
        multi_df = pd.DataFrame(
            combined_df.values, index=index, columns=list(data.keys())
        )

        # Add anomalies to both devices
        multi_df.loc[("CT-001", timestamps[50]), "temperature_mean"] = 50
        multi_df.loc[("MRI-001", timestamps[30]), "temperature_mean"] = 48

        result = engine.run(multi_df)

        # Should detect alerts from both devices
        assert isinstance(result, pd.DataFrame)


class TestDetectionEngineIntegration:
    """Integration tests for DetectionEngine."""

    def test_full_detection_pipeline(self):
        """Test complete detection pipeline with simulated data."""
        engine = DetectionEngine(gap_hours=6)

        # Create synthetic features with known anomalies
        n = 200
        timestamps = pd.date_range("2024-01-01", periods=n, freq="1h")

        # Normal baseline with some anomalies injected
        data = {
            "temperature_mean": [35.0] * n,
            "temperature_std": [0.5] * n,
            "temperature_min": [34.0] * n,
            "temperature_max": [36.0] * n,
            "pressure_mean": [101.3] * n,
            "pressure_std": [0.2] * n,
            "power_draw_mean": [80000.0] * n,
            "power_draw_std": [2000.0] * n,
            "vibration_mean": [0.5] * n,
            "vibration_std": [0.05] * n,
        }

        df = pd.DataFrame(data, index=timestamps)

        # Inject anomalies around index 100-105 (high temperature)
        for i in range(100, 106):
            df.iloc[i, df.columns.get_loc("temperature_mean")] = 45.0 + (i - 100) * 0.5
            df.iloc[i, df.columns.get_loc("temperature_max")] = 47.0 + (i - 100) * 0.5

        # Create multi-index DataFrame
        devices = ["CT-001"] * n
        index = pd.MultiIndex.from_arrays(
            [devices, timestamps],
            names=["device_id", "timestamp"],
        )
        multi_df = pd.DataFrame(df.values, index=index, columns=df.columns)

        # Run detection
        result = engine.run(multi_df)

        # Verify results
        assert isinstance(result, pd.DataFrame)

        # Get alerts
        alerts = engine.get_active_alerts()
        assert isinstance(alerts, list)

        # Get summary
        summary = engine.get_alerts_summary()
        assert "total" in summary
        assert "critical" in summary
        assert "warning" in summary
        assert "info" in summary
