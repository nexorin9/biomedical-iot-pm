"""Trend detection for sensor time series using linear regression."""

import numpy as np
import pandas as pd
from typing import Literal


class TrendDetector:
    """Detect trends in sensor time series using linear regression.

    Analyzes sensor data using sliding windows and computes the slope of
    a linear regression fit to determine if the trend is rising, stable,
    or falling.
    """

    # Slope thresholds for trend classification
    RISING_THRESHOLD = 0.01
    FALLING_THRESHOLD = -0.01

    def __init__(self):
        """Initialize the TrendDetector."""
        pass

    def detect(
        self,
        series: pd.Series,
        window_size: int = 1440,
    ) -> list[dict]:
        """Detect trends in a sensor time series using sliding windows.

        Args:
            series: Time series with DatetimeIndex or numeric index.
            window_size: Number of points in each analysis window (default 1440,
                which is ~5 days at 5-minute intervals).

        Returns:
            List of dicts, each containing:
                - start_idx: Start index of the window
                - end_idx: End index of the window
                - slope: Linear regression slope (units per index step)
                - direction: 'rising', 'stable', or 'falling'
        """
        if len(series) < 2:
            return []

        series = series.dropna()
        if len(series) < 2:
            return []

        results = []
        n = len(series)

        # Ensure we have a numeric index for regression
        if isinstance(series.index, pd.DatetimeIndex):
            # Convert datetime index to numeric (ordinal or position)
            x_values = np.arange(len(series))
            y_values = series.values
        else:
            x_values = np.arange(len(series))
            y_values = series.values

        for i in range(0, n - window_size + 1, window_size):
            window_x = x_values[i : i + window_size]
            window_y = y_values[i : i + window_size]

            # Compute linear regression using numpy polyfit
            if len(window_x) > 1:
                slope, _ = np.polyfit(window_x, window_y, 1)
            else:
                slope = 0.0

            # Classify direction based on slope
            direction = self._classify_direction(slope)

            results.append(
                {
                    "start_idx": i,
                    "end_idx": i + window_size - 1,
                    "slope": float(slope),
                    "direction": direction,
                }
            )

        return results

    def detect_all_sensors(
        self,
        device_df: pd.DataFrame,
        window_size: int = 1440,
        sensor_columns: list[str] = None,
    ) -> dict[str, list[dict]]:
        """Detect trends for all sensor columns in a device DataFrame.

        Args:
            device_df: DataFrame with sensor data for a single device.
            window_size: Number of points in each analysis window.
            sensor_columns: List of sensor columns to analyze.
                If None, uses default ['temperature', 'pressure', 'power_draw', 'vibration'].

        Returns:
            Dictionary mapping sensor column names to trend detection results.
        """
        if sensor_columns is None:
            sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

        results = {}

        # Ensure timestamp is index if present
        df = device_df.copy()
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df.set_index("timestamp", inplace=True)

        for col in sensor_columns:
            if col in df.columns:
                try:
                    trends = self.detect(df[col].dropna(), window_size)
                    results[col] = trends
                except Exception:
                    results[col] = []

        return results

    def get_dominant_trend(self, trend_list: list[dict]) -> str:
        """Get the dominant trend direction from a list of trend windows.

        Args:
            trend_list: List of trend detection results from detect().

        Returns:
            Dominant direction: 'rising', 'stable', or 'falling'.
            Returns 'stable' if the list is empty.
        """
        if not trend_list:
            return "stable"

        directions = [t["direction"] for t in trend_list]
        direction_counts = {
            "rising": directions.count("rising"),
            "stable": directions.count("stable"),
            "falling": directions.count("falling"),
        }

        # Return the most common direction
        return max(direction_counts, key=direction_counts.get)

    def _classify_direction(self, slope: float) -> Literal["rising", "stable", "falling"]:
        """Classify a slope value into a direction category.

        Args:
            slope: The linear regression slope value.

        Returns:
            'rising' if slope > RISING_THRESHOLD,
            'falling' if slope < FALLING_THRESHOLD,
            'stable' otherwise.
        """
        if slope > self.RISING_THRESHOLD:
            return "rising"
        elif slope < self.FALLING_THRESHOLD:
            return "falling"
        else:
            return "stable"