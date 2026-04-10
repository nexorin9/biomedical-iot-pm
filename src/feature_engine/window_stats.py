"""Sliding window statistics for sensor time series analysis."""

import numpy as np
import pandas as pd
from typing import Literal


class SlidingWindowStats:
    """Compute sliding window statistics for sensor time series data.

    Supports both non-overlapping windows and sliding windows with configurable
    window size and step size.
    """

    def __init__(self):
        """Initialize the SlidingWindowStats calculator."""
        pass

    def compute(
        self,
        df: pd.DataFrame,
        device_id: str,
        sensor_col: str,
        window_hours: int = 60,
        step_hours: int = 1,
        mode: Literal["sliding", "non_overlapping"] = "sliding",
    ) -> pd.DataFrame:
        """Compute sliding window statistics for a sensor.

        Args:
            df: DataFrame with timestamp index and sensor columns, or
                DataFrame with 'timestamp' column and sensor data.
            device_id: Device ID (for filtering, not used if df already filtered).
            sensor_col: Name of the sensor column to analyze.
            window_hours: Window size in hours (default 60).
            step_hours: Step size in hours for sliding window (default 1).
            mode: 'sliding' for overlapping windows, 'non_overlapping' for fixed windows.

        Returns:
            DataFrame with columns:
                - timestamp: End time of the window
                - mean: Mean sensor value in window
                - std: Standard deviation of sensor values
                - min: Minimum sensor value
                - max: Maximum sensor value
                - peak_count: Number of points exceeding mean + 2*std
                - rising_count: Number of rising segments
                - falling_count: Number of falling segments
        """
        # Make a copy to avoid modifying original
        data = df.copy()

        # Ensure timestamp is datetime
        if "timestamp" in data.columns:
            data["timestamp"] = pd.to_datetime(data["timestamp"])
            data.set_index("timestamp", inplace=True)

        # Filter for the specific device if device_id column exists
        if "device_id" in data.columns and device_id not in data.index.names:
            data = data[data["device_id"] == device_id]

        # Sort by timestamp
        data = data.sort_index()

        # Validate sensor column exists
        if sensor_col not in data.columns:
            raise ValueError(f"Sensor column '{sensor_col}' not found in data. Available: {list(data.columns)}")

        # Get the sensor series
        sensor_series = data[sensor_col].dropna()

        if len(sensor_series) == 0:
            raise ValueError(f"No data available for sensor '{sensor_col}'")

        # Calculate window parameters
        # Data is 5-minute intervals, so:
        #   window_hours=60 -> window_size=12 (60 minutes * 1 row per 5 min)
        #   step_hours=1 -> step_size=12 (1 hour * 1 row per 5 min)
        freq = self._detect_frequency(sensor_series)
        window_size = max(1, int(window_hours / freq))
        step_size = max(1, int(step_hours / freq))

        if mode == "sliding":
            result = self._sliding_window(sensor_series, window_size, step_size)
        else:
            result = self._non_overlapping_window(sensor_series, window_size)

        return result

    def _detect_frequency(self, series: pd.Series) -> float:
        """Detect the frequency of the time series in hours per row.

        Args:
            series: Time series with DatetimeIndex.

        Returns:
            Frequency in hours per row.
        """
        if len(series) < 2:
            return 1.0  # Default to 1 hour if cannot detect

        # Calculate median time difference
        time_diffs = series.index.to_series().diff().dropna()
        if len(time_diffs) == 0:
            return 1.0

        # Convert to hours
        freq_hours = time_diffs.median().total_seconds() / 3600
        return freq_hours

    def _sliding_window(
        self, series: pd.Series, window_size: int, step_size: int
    ) -> pd.DataFrame:
        """Compute statistics using sliding windows.

        Args:
            series: The sensor time series.
            window_size: Number of points in a window.
            step_size: Number of points to step between windows.

        Returns:
            DataFrame with window statistics.
        """
        results = []
        n = len(series)

        for i in range(0, n - window_size + 1, step_size):
            window = series.iloc[i : i + window_size]
            end_time = window.index[-1]

            stats = self._compute_window_stats(window)
            stats["timestamp"] = end_time
            results.append(stats)

        if not results:
            # Handle case where series is too short
            return pd.DataFrame(
                columns=[
                    "timestamp",
                    "mean",
                    "std",
                    "min",
                    "max",
                    "peak_count",
                    "rising_count",
                    "falling_count",
                ]
            )

        result_df = pd.DataFrame(results)
        result_df = result_df[
            [
                "timestamp",
                "mean",
                "std",
                "min",
                "max",
                "peak_count",
                "rising_count",
                "falling_count",
            ]
        ]
        return result_df

    def _non_overlapping_window(
        self, series: pd.Series, window_size: int
    ) -> pd.DataFrame:
        """Compute statistics using non-overlapping windows.

        Args:
            series: The sensor time series.
            window_size: Number of points in a window.

        Returns:
            DataFrame with window statistics.
        """
        results = []
        n = len(series)

        for i in range(0, n - window_size + 1, window_size):
            window = series.iloc[i : i + window_size]
            end_time = window.index[-1]

            stats = self._compute_window_stats(window)
            stats["timestamp"] = end_time
            results.append(stats)

        if not results:
            return pd.DataFrame(
                columns=[
                    "timestamp",
                    "mean",
                    "std",
                    "min",
                    "max",
                    "peak_count",
                    "rising_count",
                    "falling_count",
                ]
            )

        result_df = pd.DataFrame(results)
        result_df = result_df[
            [
                "timestamp",
                "mean",
                "std",
                "min",
                "max",
                "peak_count",
                "rising_count",
                "falling_count",
            ]
        ]
        return result_df

    def _compute_window_stats(self, window: pd.Series) -> dict:
        """Compute statistics for a single window.

        Args:
            window: Time series data for the window.

        Returns:
            Dictionary with statistics.
        """
        values = window.values

        # Basic statistics
        mean_val = np.mean(values)
        std_val = np.std(values, ddof=1) if len(values) > 1 else 0.0
        min_val = np.min(values)
        max_val = np.max(values)

        # Peak count: points exceeding mean + 2*std
        threshold = mean_val + 2 * std_val
        peak_count = int(np.sum(values > threshold))

        # Rising and falling segment counts using diff
        if len(values) > 1:
            diffs = np.diff(values)
            # Rising: positive differences
            rising_count = int(np.sum(diffs > 0))
            # Falling: negative differences
            falling_count = int(np.sum(diffs < 0))
        else:
            rising_count = 0
            falling_count = 0

        return {
            "mean": mean_val,
            "std": std_val,
            "min": min_val,
            "max": max_val,
            "peak_count": peak_count,
            "rising_count": rising_count,
            "falling_count": falling_count,
        }

    def compute_all_sensors(
        self,
        df: pd.DataFrame,
        device_id: str,
        window_hours: int = 60,
        step_hours: int = 1,
        sensor_columns: list[str] = None,
    ) -> dict[str, pd.DataFrame]:
        """Compute sliding window statistics for all sensor columns.

        Args:
            df: DataFrame with sensor data.
            device_id: Device ID.
            window_hours: Window size in hours.
            step_hours: Step size in hours.
            sensor_columns: List of sensor columns to process.
                If None, uses default [temperature, pressure, power_draw, vibration].

        Returns:
            Dictionary mapping sensor column names to their statistics DataFrames.
        """
        if sensor_columns is None:
            sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

        results = {}
        for col in sensor_columns:
            if col in df.columns:
                try:
                    results[col] = self.compute(
                        df, device_id, col, window_hours, step_hours
                    )
                except ValueError:
                    # Skip if no data for this sensor
                    results[col] = pd.DataFrame()

        return results
