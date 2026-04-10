"""CUSUM-based change point detection for sensor timeseries data.

Implements the Page-Hinkley test for detecting abrupt changes in the mean
level of a sensor time series.
"""

from typing import Optional

import numpy as np
import pandas as pd


class CUSUMDetector:
    """Detect change points using CUSUM (Page-Hinkley) algorithm.

    The Page-Hinkley test detects changes in the mean level of a time series
    by accumulating deviations from a running mean. When the cumulative sum
    exceeds a threshold, a change point is detected.
    """

    def __init__(self, drift: float = 0.5, threshold: float = 5.0, min_size: int = 30):
        """Initialize the CUSUM detector.

        Args:
            drift: Drift parameter (forgetting factor). Each iteration
                   subtracts this value from the cumulative sum, preventing
                   unbounded accumulation. Default 0.5.
            threshold: Detection threshold. When cumulative sum exceeds this
                       value, a change point is detected. Default 5.0.
            min_size: Minimum number of observations required before
                      detecting change points. Default 30.
        """
        self.drift = drift
        self.threshold = threshold
        self.min_size = min_size

    def detect(
        self,
        series: pd.Series,
        drift: Optional[float] = None,
        threshold: Optional[float] = None,
    ) -> list[dict]:
        """Detect change points in a single sensor series.

        Args:
            series: Pandas Series with DatetimeIndex (sensor values over time).
            drift: Optional override for instance drift parameter.
            threshold: Optional override for instance threshold parameter.

        Returns:
            List of change point event dictionaries with keys:
            - change_point_idx: Integer index of the change point
            - timestamp: Datetime of the change point
            - cumulative_sum: CUSUM value at detection
            - direction: 'rising' or 'falling' indicating direction of shift
        """
        drift = drift if drift is not None else self.drift
        threshold = threshold if threshold is not None else self.threshold

        if len(series) < self.min_size:
            return []

        values = series.dropna().values
        if len(values) < self.min_size:
            return []

        # Initialize cumulative sums
        cusum_pos = 0.0  # Cumulative sum for positive shifts
        cusum_neg = 0.0  # Cumulative sum for negative shifts

        # Track mean for detecting direction
        mean_est = values[0]

        change_points = []

        for i in range(1, len(values)):
            # Update running mean estimate
            mean_est = mean_est + (values[i] - mean_est) / (i + 1)

            # Compute deviation from current mean estimate
            deviation = values[i] - mean_est

            # Update cumulative sums (subtract drift to prevent unbounded growth)
            cusum_pos = cusum_pos + deviation - drift
            cusum_neg = cusum_neg - deviation - drift

            # Reset negative CUSUM at zero (we only care about magnitude)
            cusum_pos = max(0.0, cusum_pos)
            cusum_neg = max(0.0, cusum_neg)

            # Check if either CUSUM exceeds threshold
            if cusum_pos > threshold or cusum_neg > threshold:
                # Determine direction based on which CUSUM triggered
                direction = "rising" if cusum_pos > cusum_neg else "falling"
                cum_sum = max(cusum_pos, cusum_neg)

                # Get timestamp
                timestamps = series.index
                change_point_idx = i

                change_points.append({
                    "change_point_idx": int(change_point_idx),
                    "timestamp": timestamps[change_point_idx],
                    "cumulative_sum": float(cum_sum),
                    "direction": direction,
                })

                # Reset CUSUM after detection to allow detecting subsequent changes
                cusum_pos = 0.0
                cusum_neg = 0.0

        return change_points

    def detect_all_sensors(
        self,
        df: pd.DataFrame,
        device_id: Optional[str] = None,
    ) -> list[dict]:
        """Detect change points across all sensor columns for a single device.

        Args:
            df: DataFrame with timestamp index and sensor columns
                (temperature, pressure, power_draw, vibration).
            device_id: Optional device ID for event records.

        Returns:
            Combined list of change point events for all sensor columns,
            sorted by timestamp.
        """
        sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

        all_events = []

        for col in sensor_columns:
            if col not in df.columns:
                continue

            series = df[col].dropna()
            if len(series) < self.min_size:
                continue

            events = self.detect(series)

            # Add metadata to each event
            for event in events:
                event["sensor_col"] = col
                if device_id is not None:
                    event["device_id"] = device_id

            all_events.extend(events)

        # Sort by timestamp
        all_events.sort(key=lambda x: x["timestamp"])

        return all_events

    def detect_all_devices(
        self,
        features_df: pd.DataFrame,
        params: Optional[dict] = None,
    ) -> list[dict]:
        """Detect change points across all devices in a features DataFrame.

        Args:
            features_df: DataFrame with multi-index (device_id, timestamp)
                         or with device_id column and timestamp index,
                         containing sensor feature columns.
            params: Optional dict with per-device or per-sensor parameters
                    (drift, threshold, min_size).

        Returns:
            Combined list of change point events for all devices,
            sorted by timestamp.
        """
        params = params or {}
        drift = params.get("drift", self.drift)
        threshold = params.get("threshold", self.threshold)
        min_size = params.get("min_size", self.min_size)

        all_events = []

        # Determine if features_df has multi-index (device_id, timestamp)
        # or flat structure with device_id column
        if isinstance(features_df.index, pd.MultiIndex):
            # Multi-index: first level is device_id
            device_ids = features_df.index.get_level_values(0).unique()
        elif "device_id" in features_df.columns:
            device_ids = features_df["device_id"].unique()
        else:
            # Single device, no device_id column
            device_ids = [None]

        for dev_id in device_ids:
            if isinstance(features_df.index, pd.MultiIndex):
                device_df = features_df.xs(dev_id, level=0)
            elif dev_id is not None:
                device_df = features_df[features_df["device_id"] == dev_id]
                if "timestamp" in device_df.columns:
                    device_df = device_df.set_index("timestamp").sort_index()
                elif not isinstance(device_df.index, pd.DatetimeIndex):
                    device_df = device_df.sort_index()
            else:
                device_df = features_df

            if not isinstance(device_df.index, pd.DatetimeIndex):
                continue

            # Temporarily create detector with correct min_size
            detector = CUSUMDetector(drift=drift, threshold=threshold, min_size=min_size)

            events = detector.detect_all_sensors(device_df, device_id=dev_id)
            all_events.extend(events)

        # Sort by timestamp
        all_events.sort(key=lambda x: x["timestamp"])

        return all_events
