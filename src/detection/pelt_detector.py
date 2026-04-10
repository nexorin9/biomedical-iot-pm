"""PELT-based change point detection for sensor timeseries data.

Uses the ruptures library's PELT (Pruned Exact Linear Time) algorithm
to detect multiple change points in sensor time series.
"""

from typing import Optional

import numpy as np
import pandas as pd
import ruptures


class PELTDetector:
    """Detect multiple change points using PELT algorithm.

    PELT (Pruned Exact Linear Time) is an exact method for detecting
    multiple change points in time series. It uses dynamic programming
    to find optimal segmentation with a penalty based on BIC criterion.
    """

    def __init__(self, min_size: int = 30, penalty: float = None):
        """Initialize the PELT detector.

        Args:
            min_size: Minimum number of observations between change points.
                     Default 30.
            penalty: Penalty value for BIC criterion. If None, uses
                    BIC准则: log(n) * dimension. Default None.
        """
        self.min_size = min_size
        self.penalty = penalty

    def detect(
        self,
        series: np.ndarray,
        min_size: Optional[int] = None,
        penalty: Optional[float] = None,
    ) -> list[int]:
        """Detect change points in a single sensor series.

        Args:
            series: Numpy array of sensor values.
            min_size: Optional override for instance min_size parameter.
            penalty: Optional override for instance penalty parameter.

        Returns:
            List of change point indices (integers).
        """
        min_size = min_size if min_size is not None else self.min_size
        penalty = penalty if penalty is not None else self.penalty

        if len(series) < 2 * min_size:
            return []

        # Drop NaN values
        clean_series = series.dropna() if hasattr(series, 'dropna') else series
        if hasattr(clean_series, 'values'):
            clean_series = clean_series.values

        if len(clean_series) < 2 * min_size:
            return []

        # Use BIC准则 for penalty if not specified
        if penalty is None:
            # BIC准则: log(n) * dimension (dimension=1 for univariate)
            penalty = np.log(len(clean_series)) * 1.0

        # PELT detection using ruptures
        # model="l2" for squared loss (least squares)
        try:
            algo = ruptures.Pelt(
                min_size=min_size,
                jump=1,
            ).fit(clean_series)
            # penetration=0.1 is a sensitivity parameter, lower = more sensitive
            change_points = algo.predict(pen=penalty)
        except Exception:
            return []

        # Filter out the last point if it's at the end (common artifact)
        if len(change_points) > 0 and change_points[-1] >= len(clean_series):
            change_points = [cp for cp in change_points if cp < len(clean_series)]

        return change_points

    def detect_with_params(
        self,
        series: pd.Series,
        min_size: Optional[int] = None,
        penalty: Optional[float] = None,
    ) -> list[dict]:
        """Detect change points and return detailed event information.

        Args:
            series: Pandas Series with DatetimeIndex (sensor values over time).
            min_size: Optional override for instance min_size parameter.
            penalty: Optional override for instance penalty parameter.

        Returns:
            List of change point event dictionaries with keys:
            - change_point_idx: Integer index of the change point
            - timestamp: Datetime of the change point
            - segment_start: Start index of the segment before the change
            - segment_end: End index of the segment after the change
        """
        min_size = min_size if min_size is not None else self.min_size
        penalty = penalty if penalty is not None else self.penalty

        if len(series) < 2 * min_size:
            return []

        values = series.values
        change_point_indices = self.detect(values, min_size=min_size, penalty=penalty)

        events = []
        timestamps = series.index

        for idx in change_point_indices:
            if idx >= len(timestamps):
                continue

            # Determine segment boundaries
            segment_start = max(0, idx - min_size)
            segment_end = min(len(timestamps) - 1, idx + min_size)

            events.append({
                "change_point_idx": int(idx),
                "timestamp": timestamps[idx],
                "segment_start": int(segment_start),
                "segment_end": int(segment_end),
            })

        return events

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
            params: Optional dict with parameters (min_size, penalty).

        Returns:
            Combined list of change point events for all devices,
            sorted by timestamp.
        """
        params = params or {}
        min_size = params.get("min_size", self.min_size)
        penalty = params.get("penalty", self.penalty)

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

            # Process each sensor column
            sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

            for col in sensor_columns:
                if col not in device_df.columns:
                    continue

                series = device_df[col].dropna()
                if len(series) < 2 * min_size:
                    continue

                events = self.detect_with_params(
                    series,
                    min_size=min_size,
                    penalty=penalty,
                )

                # Add metadata to each event
                for event in events:
                    event["sensor_col"] = col
                    if dev_id is not None:
                        event["device_id"] = dev_id

                all_events.extend(events)

        # Sort by timestamp
        all_events.sort(key=lambda x: x["timestamp"])

        return all_events