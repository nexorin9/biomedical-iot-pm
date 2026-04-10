"""Unit tests for SlidingWindowStats feature extraction."""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta

from src.feature_engine.window_stats import SlidingWindowStats


class TestSlidingWindowStats:
    """Test cases for SlidingWindowStats class."""

    @pytest.fixture
    def window_stats(self):
        """Create a SlidingWindowStats instance."""
        return SlidingWindowStats()

    @pytest.fixture
    def normal_sensor_df(self):
        """Generate normal sensor data with stable baseline."""
        np.random.seed(42)
        n_points = 1000  # ~3.5 days of 5-min data
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # Normal data: temperature around 35 ± 1
        temperature = 35 + np.random.normal(0, 0.5, n_points)

        df = pd.DataFrame(
            {
                "timestamp": timestamps,
                "device_id": ["CT-001"] * n_points,
                "temperature": temperature,
                "pressure": 101.3 + np.random.normal(0, 0.2, n_points),
                "power_draw": 80000 + np.random.normal(0, 2000, n_points),
                "vibration": 0.5 + np.random.normal(0, 0.1, n_points),
            }
        )
        return df

    @pytest.fixture
    def degradation_sensor_df(self):
        """Generate sensor data with degradation events injected."""
        np.random.seed(42)
        n_points = 1000  # ~3.5 days of 5-min data
        base_time = datetime(2026, 3, 1, 0, 0, 0)

        timestamps = [base_time + timedelta(minutes=5 * i) for i in range(n_points)]

        # Normal baseline
        temperature = 35 + np.random.normal(0, 0.5, n_points)

        # Inject degradation events (spikes in temperature)
        # Degradation 1: around index 200-250 (temperature +5 degrees)
        deg1_start, deg1_end = 200, 250
        temperature[deg1_start:deg1_end] += 5

        # Degradation 2: around index 500-600 (temperature +8 degrees)
        deg2_start, deg2_end = 500, 600
        temperature[deg2_start:deg2_end] += 8

        # Degradation 3: around index 800-830 (temperature +6 degrees)
        deg3_start, deg3_end = 800, 830
        temperature[deg3_start:deg3_end] += 6

        df = pd.DataFrame(
            {
                "timestamp": timestamps,
                "device_id": ["CT-001"] * n_points,
                "temperature": temperature,
                "pressure": 101.3 + np.random.normal(0, 0.2, n_points),
                "power_draw": 80000 + np.random.normal(0, 2000, n_points),
                "vibration": 0.5 + np.random.normal(0, 0.1, n_points),
            }
        )
        return df

    def test_init(self, window_stats):
        """Test SlidingWindowStats initialization."""
        assert window_stats is not None

    def test_compute_returns_dataframe(self, window_stats, normal_sensor_df):
        """Test that compute returns a DataFrame."""
        result = window_stats.compute(
            normal_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )
        assert isinstance(result, pd.DataFrame)

    def test_compute_output_columns(self, window_stats, normal_sensor_df):
        """Test that output DataFrame has required columns."""
        result = window_stats.compute(
            normal_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )
        expected_cols = [
            "timestamp",
            "mean",
            "std",
            "min",
            "max",
            "peak_count",
            "rising_count",
            "falling_count",
        ]
        assert list(result.columns) == expected_cols

    def test_compute_normal_data_statistics_in_range(
        self, window_stats, normal_sensor_df
    ):
        """Test that normal data statistics are within expected ranges."""
        result = window_stats.compute(
            normal_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )

        # Mean should be around 35 for normal data
        assert result["mean"].mean() > 34 and result["mean"].mean() < 36

        # Std should be relatively small for stable data
        assert result["std"].mean() < 2.0

    def test_compute_degradation_data_higher_peak_count(
        self, window_stats, normal_sensor_df, degradation_sensor_df
    ):
        """Test that degradation data produces higher peak counts."""
        normal_result = window_stats.compute(
            normal_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )
        deg_result = window_stats.compute(
            degradation_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )

        # Degradation data should have more peaks on average
        assert deg_result["peak_count"].mean() > normal_result["peak_count"].mean()

    def test_compute_degradation_data_higher_std(
        self, window_stats, degradation_sensor_df
    ):
        """Test that degradation data has higher standard deviation."""
        result = window_stats.compute(
            degradation_sensor_df, "CT-001", "temperature", window_hours=24, step_hours=1
        )

        # With injected degradation, std should be elevated
        assert result["std"].mean() > 1.5

    def test_compute_non_overlapping_mode(self, window_stats, normal_sensor_df):
        """Test non-overlapping window mode."""
        result = window_stats.compute(
            normal_sensor_df,
            "CT-001",
            "temperature",
            window_hours=24,
            step_hours=24,
            mode="non_overlapping",
        )

        # Non-overlapping with step=window should give fewer windows
        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0

    def test_compute_all_sensors(self, window_stats, normal_sensor_df):
        """Test computing statistics for all sensors."""
        results = window_stats.compute_all_sensors(
            normal_sensor_df, "CT-001", window_hours=24, step_hours=6
        )

        assert isinstance(results, dict)
        expected_sensors = ["temperature", "pressure", "power_draw", "vibration"]
        for sensor in expected_sensors:
            assert sensor in results
            assert isinstance(results[sensor], pd.DataFrame)

    def test_compute_with_short_window(self, window_stats, normal_sensor_df):
        """Test compute with very short window size."""
        result = window_stats.compute(
            normal_sensor_df, "CT-001", "temperature", window_hours=1, step_hours=1
        )

        # Should still return a valid DataFrame
        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0

    def test_compute_empty_dataframe(self, window_stats):
        """Test compute with empty DataFrame."""
        empty_df = pd.DataFrame(columns=["timestamp", "device_id", "temperature"])

        with pytest.raises(ValueError, match="No data available"):
            window_stats.compute(empty_df, "CT-001", "temperature")

    def test_compute_invalid_sensor_column(self, window_stats, normal_sensor_df):
        """Test compute with invalid sensor column name."""
        with pytest.raises(ValueError, match="Sensor column 'invalid_col' not found"):
            window_stats.compute(
                normal_sensor_df, "CT-001", "invalid_col", window_hours=24, step_hours=1
            )

    def test_compute_timestamp_column_as_index(self, window_stats, normal_sensor_df):
        """Test compute when timestamp is already the index."""
        df = normal_sensor_df.set_index("timestamp")
        result = window_stats.compute(df, "CT-001", "temperature", window_hours=24, step_hours=1)

        assert isinstance(result, pd.DataFrame)
        assert "timestamp" in result.columns

    def test_peak_count_calculation(self, window_stats):
        """Test that peak_count correctly identifies values above threshold."""
        # Create a simple series with known peaks
        timestamps = [datetime(2026, 3, 1, 0, 0) + timedelta(minutes=5 * i) for i in range(12)]
        values = [1.0, 1.0, 1.0, 1.0, 1.0, 5.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]  # 5.0 is a peak

        df = pd.DataFrame({"timestamp": timestamps, "temperature": values})

        result = window_stats.compute(df, "CT-001", "temperature", window_hours=1, step_hours=1)

        # The peak at 5.0 should be detected (mean ~1.3, std ~1.1, threshold ~3.5, so 5.0 > 3.5)
        assert result["peak_count"].iloc[0] >= 1

    def test_rising_falling_count(self, window_stats):
        """Test rising and falling segment counts."""
        # Need at least 12 points for 1-hour window at 5-min intervals
        # With 5-min intervals, 1-hour window = 12 points
        timestamps = [datetime(2026, 3, 1, 0, 0) + timedelta(minutes=5 * i) for i in range(15)]
        # Strictly increasing values 1-15
        values = list(range(1, 16))

        df = pd.DataFrame({"timestamp": timestamps, "temperature": values})
        result = window_stats.compute(df, "CT-001", "temperature", window_hours=1, step_hours=1)

        # First window has 12 points (indices 0-11, values 1-12), 11 diffs
        assert result["rising_count"].iloc[0] == 11
        assert result["falling_count"].iloc[0] == 0

    def test_min_max_values(self, window_stats):
        """Test that min and max are correctly computed."""
        # Need at least 12 points for 1-hour window at 5-min intervals
        timestamps = [datetime(2026, 3, 1, 0, 0) + timedelta(minutes=5 * i) for i in range(15)]
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0]

        df = pd.DataFrame({"timestamp": timestamps, "temperature": values})
        result = window_stats.compute(df, "CT-001", "temperature", window_hours=1, step_hours=1)

        # First window has values 1-12 (indices 0-11)
        assert result["min"].iloc[0] == 1.0
        assert result["max"].iloc[0] == 12.0

    def test_statistics_with_real_sample_data(self, window_stats):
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
        result = window_stats.compute(
            df, "CT-001", "temperature", window_hours=24, step_hours=6
        )

        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        # Check all columns are numeric
        for col in ["mean", "std", "min", "max", "peak_count", "rising_count", "falling_count"]:
            assert col in result.columns
            assert pd.api.types.is_numeric_dtype(result[col])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
