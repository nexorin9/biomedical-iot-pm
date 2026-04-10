"""Threshold-based anomaly detection for sensor timeseries data."""

from typing import Optional

import pandas as pd


class ThresholdDetector:
    """Detect anomalies using rolling mean + N*std threshold.

    Uses a rolling window baseline approach where anomalies are detected
    when sensor values exceed the baseline threshold calculated as:
    threshold = rolling_mean + n_std * rolling_std
    """

    def __init__(self, baseline_window_days: int = 7, min_periods: int = 100):
        """Initialize the threshold detector.

        Args:
            baseline_window_days: Window size for baseline calculation (default 7 days).
            min_periods: Minimum number of observations required in baseline window.
        """
        self.baseline_window_days = baseline_window_days
        self.min_periods = min_periods

    def detect(
        self,
        df: pd.DataFrame,
        sensor_col: str,
        n_std: float = 3.0,
        device_id: Optional[str] = None,
    ) -> list[dict]:
        """Detect anomalies for a single sensor column.

        Args:
            df: DataFrame with timestamp index and sensor column.
            sensor_col: Name of the sensor column to analyze.
            n_std: Number of standard deviations for threshold (default 3.0).
            device_id: Optional device ID for event records.

        Returns:
            List of anomaly event dictionaries with keys:
            - timestamp: datetime of the anomaly
            - sensor_value: actual sensor reading
            - threshold: calculated threshold value
            - excess_ratio: (value - threshold) / threshold
            - device_id: device identifier (if provided)
        """
        if sensor_col not in df.columns:
            return []

        series = df[sensor_col].dropna()
        if len(series) < self.min_periods:
            return []

        # Ensure we have a DatetimeIndex for rolling operations
        if not isinstance(series.index, pd.DatetimeIndex):
            return []

        # Calculate rolling baseline (using past 7 days of data)
        window_size = f"{self.baseline_window_days}D"

        rolling_mean = series.rolling(window=window_size, min_periods=self.min_periods).mean()
        rolling_std = series.rolling(window=window_size, min_periods=self.min_periods).std()

        # Calculate threshold: mean + n_std * std
        threshold = rolling_mean + n_std * rolling_std

        # Find anomalies: values exceeding threshold
        anomalies_mask = series > threshold

        # Build anomaly events list
        events = []
        for idx in series.index[anomalies_mask]:
            sensor_value = series[idx]
            thresh = threshold[idx]

            # Skip if threshold is NaN or zero
            if pd.isna(thresh) or thresh == 0:
                continue

            excess_ratio = (sensor_value - thresh) / thresh

            event = {
                "timestamp": idx,
                "sensor_value": float(sensor_value),
                "threshold": float(thresh),
                "excess_ratio": float(excess_ratio),
            }

            if device_id is not None:
                event["device_id"] = device_id

            events.append(event)

        return events

    def detect_all_sensors(
        self,
        df: pd.DataFrame,
        n_std_config: Optional[dict] = None,
        device_id: Optional[str] = None,
    ) -> list[dict]:
        """Detect anomalies across all sensor columns.

        Args:
            df: DataFrame with timestamp index and sensor columns.
            n_std_config: Optional dict mapping sensor column names to n_std values.
                         If None, uses default n_std=3.0 for all.
            device_id: Optional device ID for event records.

        Returns:
            Combined list of anomaly events for all sensor columns.
        """
        sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

        if n_std_config is None:
            n_std_config = {}

        all_events = []
        for col in sensor_columns:
            if col not in df.columns:
                continue

            n_std = n_std_config.get(col, 3.0)
            events = self.detect(df, col, n_std=n_std, device_id=device_id)

            # Add sensor column name to each event
            for event in events:
                event["sensor_col"] = col

            all_events.extend(events)

        # Sort by timestamp
        all_events.sort(key=lambda x: x["timestamp"])

        return all_events
