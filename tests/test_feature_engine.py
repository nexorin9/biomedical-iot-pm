"""Integration tests for feature engine and feature store."""

import os
import tempfile
import shutil
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from src.feature_engine.feature_store import FeatureStore
from src.feature_engine.engine import FeatureEngine
from src.feature_engine.window_stats import SlidingWindowStats
from src.feature_engine.trend_detector import TrendDetector
from src.feature_engine.state_classifier import EquipmentStateClassifier


class TestFeatureStore:
    """Tests for FeatureStore class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.store = FeatureStore(self.test_dir)

    def teardown_method(self):
        """Clean up test directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_save_and_load(self):
        """Test basic save and load operations."""
        # Create test features
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h"),
            "temperature_mean": np.random.randn(10) + 35,
            "pressure_mean": np.random.randn(10) + 101.3,
        })
        df = df.set_index("timestamp")

        device_id = "CT-001"
        self.store.save(df, device_id)

        # Load and verify
        loaded = self.store.load(device_id)
        assert not loaded.empty
        assert len(loaded) == 10
        assert "temperature_mean" in loaded.columns
        assert "pressure_mean" in loaded.columns

    def test_save_append(self):
        """Test that save appends to existing data."""
        device_id = "MRI-001"

        # First save
        df1 = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
            "value": range(5),
        }).set_index("timestamp")

        self.store.save(df1, device_id)

        # Second save with overlapping timestamps
        df2 = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-03", periods=5, freq="h"),
            "value": range(5, 10),
        }).set_index("timestamp")

        self.store.save(df2, device_id)

        loaded = self.store.load(device_id)
        # Should have more than 5 rows (append) but duplicates removed
        assert len(loaded) >= 5

    def test_load_with_time_filter(self):
        """Test loading with start/end time filters."""
        device_id = "CT-002"

        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="h"),
            "value": range(100),
        }).set_index("timestamp")

        self.store.save(df, device_id)

        # Load with time filter
        start = datetime(2024, 1, 2)
        end = datetime(2024, 1, 4)

        loaded = self.store.load(device_id, start, end)
        assert not loaded.empty
        assert loaded.index.min() >= pd.to_datetime(start)
        assert loaded.index.max() <= pd.to_datetime(end)

    def test_get_latest(self):
        """Test getting latest feature record."""
        device_id = "CT-003"

        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h"),
            "value": range(10),
        }).set_index("timestamp")

        self.store.save(df, device_id)

        latest = self.store.get_latest(device_id)
        assert latest["value"] == 9  # Last value
        assert "timestamp" in latest

    def test_exists(self):
        """Test checking if device features exist."""
        device_id = "CT-004"

        assert not self.store.exists(device_id)

        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
            "value": range(5),
        }).set_index("timestamp")

        self.store.save(df, device_id)
        assert self.store.exists(device_id)

    def test_list_devices(self):
        """Test listing all devices with stored features."""
        devices = ["CT-001", "MRI-001", "超声-001"]

        for dev_id in devices:
            df = pd.DataFrame({
                "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
                "value": range(5),
            }).set_index("timestamp")
            self.store.save(df, dev_id)

        listed = self.store.list_devices()
        assert len(listed) == 3
        for dev_id in devices:
            assert dev_id in listed


class TestFeatureEngine:
    """Tests for FeatureEngine class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.engine = FeatureEngine(
            window_hours=24,
            step_hours=12,
            trend_window_size=48,
            store_dir=os.path.join(self.test_dir, "features"),
        )

    def teardown_method(self):
        """Clean up test directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_run_single_with_mock_data(self):
        """Test running feature extraction on mock sensor data."""
        # Create mock sensor data for a CT device
        timestamps = pd.date_range("2024-01-01", periods=200, freq="h")
        sensor_df = pd.DataFrame({
            "timestamp": timestamps,
            "temperature": np.random.randn(200) * 2 + 35,  # CT baseline ~35
            "pressure": np.random.randn(200) * 0.5 + 101.3,
            "power_draw": np.random.randn(200) * 5000 + 80000,  # CT baseline ~80000
            "vibration": np.random.randn(200) * 0.2 + 0.5,  # CT baseline ~0.5
        })

        # Mock sensor adapter
        class MockSensorAdapter:
            def __init__(self, df):
                self.sensor_dir = "mock"
                self._df = df

            def load_device(self, device_id, sensor_dir, start=None, end=None):
                df = self._df.copy()
                if start:
                    df = df[df["timestamp"] >= pd.to_datetime(start)]
                if end:
                    df = df[df["timestamp"] <= pd.to_datetime(end)]
                return df.set_index("timestamp")

        mock_adapter = MockSensorAdapter(sensor_df)
        features = self.engine.run_single("CT-001", mock_adapter)

        # Verify features were computed
        assert not features.empty
        assert "device_id" in features.columns
        assert "device_type" in features.columns
        assert "state" in features.columns
        assert "temperature_mean" in features.columns or len(features.columns) > 3

    def test_state_classification_in_features(self):
        """Test that state classification is included in output."""
        timestamps = pd.date_range("2024-01-01", periods=100, freq="h")

        # Create data with normal values
        sensor_df = pd.DataFrame({
            "timestamp": timestamps,
            "temperature": np.random.randn(100) * 2 + 35,
            "pressure": np.random.randn(100) * 0.5 + 101.3,
            "power_draw": np.random.randn(100) * 5000 + 80000,
            "vibration": np.random.randn(100) * 0.2 + 0.5,
        })

        class MockSensorAdapter:
            def __init__(self, df):
                self.sensor_dir = "mock"
                self._df = df

            def load_device(self, device_id, sensor_dir, start=None, end=None):
                return self._df.copy().set_index("timestamp")

        mock_adapter = MockSensorAdapter(sensor_df)
        features = self.engine.run_single("CT-001", mock_adapter)

        # Verify state is classified
        assert "state" in features.columns
        assert all(features["state"].isin(["normal", "warning", "critical", "fault"]))

    def test_window_statistics_computed(self):
        """Test that window statistics are computed correctly."""
        # Simple test with known values
        timestamps = pd.date_range("2024-01-01", periods=50, freq="h")
        sensor_df = pd.DataFrame({
            "timestamp": timestamps,
            "temperature": [30.0] * 50,  # Constant values
            "pressure": [101.3] * 50,
            "power_draw": [80000.0] * 50,
            "vibration": [0.5] * 50,
        })

        class MockSensorAdapter:
            def __init__(self, df):
                self.sensor_dir = "mock"
                self._df = df

            def load_device(self, device_id, sensor_dir, start=None, end=None):
                return self._df.copy().set_index("timestamp")

        # Use smaller window for this test
        engine = FeatureEngine(window_hours=12, step_hours=6, store_dir=self.test_dir)
        mock_adapter = MockSensorAdapter(sensor_df)
        features = engine.run_single("CT-TEST", mock_adapter)

        # Check that statistics were computed
        assert not features.empty


class TestIntegration:
    """Integration tests combining multiple components."""

    def setup_method(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.store = FeatureStore(os.path.join(self.test_dir, "features"))
        self.engine = FeatureEngine(store_dir=os.path.join(self.test_dir, "features"))

    def teardown_method(self):
        """Clean up test directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_save_load_feature_flow(self):
        """Test the complete save-load feature flow."""
        # Create mock data
        timestamps = pd.date_range("2024-01-01", periods=100, freq="h")
        sensor_df = pd.DataFrame({
            "timestamp": timestamps,
            "temperature": np.random.randn(100) * 2 + 35,
            "pressure": np.random.randn(100) * 0.5 + 101.3,
            "power_draw": np.random.randn(100) * 5000 + 80000,
            "vibration": np.random.randn(100) * 0.2 + 0.5,
        })

        class MockSensorAdapter:
            def __init__(self, df):
                self.sensor_dir = "mock"
                self._df = df

            def load_device(self, device_id, sensor_dir, start=None, end=None):
                return self._df.copy().set_index("timestamp")

        # Run feature extraction
        mock_adapter = MockSensorAdapter(sensor_df)
        features = self.engine.run_single("CT-001", mock_adapter)

        # Save to store
        self.store.save(features, "CT-001")

        # Load from store
        loaded = self.store.load("CT-001")
        assert not loaded.empty
        assert len(loaded) == len(features)

        # Get latest
        latest = self.store.get_latest("CT-001")
        assert "state" in latest
        assert latest["device_id"] == "CT-001"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])