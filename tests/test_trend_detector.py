"""Unit tests for TrendDetector feature extraction."""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta

from src.feature_engine.trend_detector import TrendDetector


class TestTrendDetector:
    """Test cases for TrendDetector class."""

    @pytest.fixture
    def trend_detector(self):
        """Create a TrendDetector instance."""
        return TrendDetector()

    @pytest.fixture
    def rising_series(self):
        """Generate a series with a clear rising trend."""
        np.random.seed(42)
        n_points = 2000
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # Rising trend: values increase linearly over time
        values = np.linspace(30, 50, n_points) + np.random.normal(0, 0.5, n_points)

        series = pd.Series(values, index=pd.DatetimeIndex(timestamps))
        return series

    @pytest.fixture
    def falling_series(self):
        """Generate a series with a clear falling trend."""
        np.random.seed(42)
        n_points = 2000
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # Falling trend: values decrease linearly over time
        # Use steeper slope (50 to 20 instead of 50 to 30) to overcome noise
        values = np.linspace(50, 20, n_points) + np.random.normal(0, 0.5, n_points)

        series = pd.Series(values, index=pd.DatetimeIndex(timestamps))
        return series

    @pytest.fixture
    def stable_series(self):
        """Generate a series with stable/no trend."""
        np.random.seed(42)
        n_points = 2000
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # Stable: constant value with small noise
        values = np.full(n_points, 35.0) + np.random.normal(0, 0.5, n_points)

        series = pd.Series(values, index=pd.DatetimeIndex(timestamps))
        return series

    @pytest.fixture
    def mixed_series(self):
        """Generate a series with multiple trend changes."""
        np.random.seed(42)
        n_points = 3000
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # First segment: rising
        # Second segment: falling
        # Third segment: stable
        values = np.concatenate(
            [
                np.linspace(30, 45, 1000) + np.random.normal(0, 0.3, 1000),  # rising
                np.linspace(45, 25, 1000) + np.random.normal(0, 0.3, 1000),  # falling
                np.full(1000, 25.0) + np.random.normal(0, 0.3, 1000),  # stable
            ]
        )

        series = pd.Series(values, index=pd.DatetimeIndex(timestamps))
        return series

    @pytest.fixture
    def device_df(self):
        """Generate a device DataFrame with multiple sensors."""
        np.random.seed(42)
        n_points = 2000
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        df = pd.DataFrame(
            {
                "timestamp": timestamps,
                "device_id": ["CT-001"] * n_points,
                "temperature": np.linspace(30, 50, n_points) + np.random.normal(0, 0.5, n_points),
                "pressure": np.full(n_points, 101.3) + np.random.normal(0, 0.2, n_points),
                "power_draw": np.linspace(75000, 85000, n_points) + np.random.normal(0, 1000, n_points),
                "vibration": np.full(n_points, 0.5) + np.random.normal(0, 0.05, n_points),
            }
        )
        return df

    def test_init(self, trend_detector):
        """Test TrendDetector initialization."""
        assert trend_detector is not None

    def test_detect_returns_list(self, trend_detector, rising_series):
        """Test that detect returns a list."""
        result = trend_detector.detect(rising_series, window_size=500)
        assert isinstance(result, list)

    def test_detect_rising_trend(self, trend_detector, rising_series):
        """Test that rising trend is correctly identified."""
        result = trend_detector.detect(rising_series, window_size=500)

        # At least the majority should be rising
        directions = [r["direction"] for r in result]
        rising_count = directions.count("rising")
        assert rising_count > len(directions) / 2

    def test_detect_falling_trend(self, trend_detector, falling_series):
        """Test that falling trend is correctly identified."""
        result = trend_detector.detect(falling_series, window_size=500)

        # At least the majority should be falling
        directions = [r["direction"] for r in result]
        falling_count = directions.count("falling")
        assert falling_count > len(directions) / 2

    def test_detect_stable_trend(self, trend_detector, stable_series):
        """Test that stable trend is correctly identified."""
        result = trend_detector.detect(stable_series, window_size=500)

        # Majority should be stable
        directions = [r["direction"] for r in result]
        stable_count = directions.count("stable")
        assert stable_count > len(directions) / 2

    def test_detect_mixed_trends(self, trend_detector, mixed_series):
        """Test detection of multiple trend segments."""
        result = trend_detector.detect(mixed_series, window_size=500)

        # Should detect at least 2 different directions
        directions = [r["direction"] for r in result]
        unique_directions = set(directions)
        assert len(unique_directions) >= 2

    def test_detect_result_structure(self, trend_detector, rising_series):
        """Test that each result has the required fields."""
        result = trend_detector.detect(rising_series, window_size=500)

        for item in result:
            assert "start_idx" in item
            assert "end_idx" in item
            assert "slope" in item
            assert "direction" in item
            assert item["direction"] in ["rising", "stable", "falling"]

    def test_detect_slope_values(self, trend_detector, rising_series):
        """Test that rising trend has positive slope."""
        result = trend_detector.detect(rising_series, window_size=500)

        # Rising trend should have positive slope
        for item in result:
            if item["direction"] == "rising":
                assert item["slope"] > 0

    def test_detect_empty_series(self, trend_detector):
        """Test detect with empty series."""
        empty_series = pd.Series([])
        result = trend_detector.detect(empty_series, window_size=500)
        assert result == []

    def test_detect_short_series(self, trend_detector):
        """Test detect with series shorter than window_size."""
        short_series = pd.Series([1, 2, 3, 4, 5])
        result = trend_detector.detect(short_series, window_size=500)
        assert isinstance(result, list)

    def test_detect_all_sensors(self, trend_detector, device_df):
        """Test detecting trends for all sensors."""
        result = trend_detector.detect_all_sensors(device_df, window_size=500)

        assert isinstance(result, dict)
        expected_sensors = ["temperature", "pressure", "power_draw", "vibration"]
        for sensor in expected_sensors:
            assert sensor in result
            assert isinstance(result[sensor], list)

    def test_detect_all_sensors_custom_columns(self, trend_detector, device_df):
        """Test detecting trends for custom sensor columns."""
        result = trend_detector.detect_all_sensors(
            device_df, window_size=500, sensor_columns=["temperature"]
        )

        assert "temperature" in result
        assert "pressure" not in result

    def test_get_dominant_trend_rising(self, trend_detector, rising_series):
        """Test dominant trend detection for rising series."""
        result = trend_detector.detect(rising_series, window_size=500)
        dominant = trend_detector.get_dominant_trend(result)
        assert dominant == "rising"

    def test_get_dominant_trend_falling(self, trend_detector, falling_series):
        """Test dominant trend detection for falling series."""
        result = trend_detector.detect(falling_series, window_size=500)
        dominant = trend_detector.get_dominant_trend(result)
        assert dominant == "falling"

    def test_get_dominant_trend_stable(self, trend_detector, stable_series):
        """Test dominant trend detection for stable series."""
        result = trend_detector.detect(stable_series, window_size=500)
        dominant = trend_detector.get_dominant_trend(result)
        assert dominant == "stable"

    def test_get_dominant_trend_empty(self, trend_detector):
        """Test dominant trend with empty list."""
        dominant = trend_detector.get_dominant_trend([])
        assert dominant == "stable"

    def test_get_dominant_trend_tie(self, trend_detector):
        """Test dominant trend when directions are tied."""
        trend_list = [
            {"direction": "rising", "slope": 0.5},
            {"direction": "rising", "slope": 0.6},
            {"direction": "falling", "slope": -0.5},
            {"direction": "falling", "slope": -0.6},
        ]
        dominant = trend_detector.get_dominant_trend(trend_list)
        # With tie, Python's max returns first one encountered
        assert dominant in ["rising", "falling"]

    def test_detect_with_sample_data(self, trend_detector):
        """Test with actual sample sensor data."""
        import os

        sample_file = os.path.join(
            os.path.dirname(__file__),
            "..",
            "data",
            "sensor_sample",
            "sensor_CT-001.csv",
        )

        if not os.path.exists(sample_file):
            pytest.skip("Sample data file not found")

        df = pd.read_csv(sample_file)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df.set_index("timestamp", inplace=True)

        # Use a subset for faster testing
        series = df["temperature"].dropna()[:1000]
        result = trend_detector.detect(series, window_size=200)

        assert isinstance(result, list)
        for item in result:
            assert "direction" in item
            assert item["direction"] in ["rising", "stable", "falling"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])