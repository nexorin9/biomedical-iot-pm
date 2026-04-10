"""Main detection engine that orchestrates all anomaly detection modules.

Combines ThresholdDetector, CUSUMDetector, and PELTDetector with the
EventAggregator to produce unified alert events.
"""

from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

from .cusum_detector import CUSUMDetector
from .event_aggregator import EventAggregator
from .pelt_detector import PELTDetector
from .threshold_rules import ThresholdDetector


class DetectionEngine:
    """Main anomaly detection engine.

    Orchestrates three detection algorithms (threshold, CUSUM, PELT) and
    aggregates their outputs into unified alert events.
    """

    def __init__(
        self,
        gap_hours: int = 6,
        threshold_n_std: float = 3.0,
        cusum_drift: float = 0.5,
        cusum_threshold: float = 5.0,
        pelt_min_size: int = 30,
    ):
        """Initialize the DetectionEngine.

        Args:
            gap_hours: Time gap in hours for merging continuous events.
            threshold_n_std: Number of standard deviations for threshold detection.
            cusum_drift: Drift parameter for CUSUM detection.
            cusum_threshold: Threshold parameter for CUSUM detection.
            pelt_min_size: Minimum segment size for PELT detection.
        """
        # Initialize detectors
        self.threshold_detector = ThresholdDetector()
        self.cusum_detector = CUSUMDetector(drift=cusum_drift, threshold=cusum_threshold)
        self.pelt_detector = PELTDetector(min_size=pelt_min_size)
        self.event_aggregator = EventAggregator(gap_hours=gap_hours)

        # Store parameters
        self.gap_hours = gap_hours
        self.threshold_n_std = threshold_n_std
        self.cusum_drift = cusum_drift
        self.cusum_threshold = cusum_threshold
        self.pelt_min_size = pelt_min_size

        # Active alerts storage (in-memory)
        self._active_alerts: list[dict] = []

    def run(self, features_df: pd.DataFrame, params: Optional[dict] = None) -> pd.DataFrame:
        """Run detection on features DataFrame.

        Args:
            features_df: DataFrame with multi-index (device_id, timestamp)
                         or with device_id column and timestamp index,
                         containing sensor feature columns.
            params: Optional dict with detection parameters:
                   - threshold_n_std: float
                   - cusum_drift: float
                   - cusum_threshold: float
                   - pelt_min_size: int
                   - gap_hours: int

        Returns:
            DataFrame of alert events with columns:
            device_id, sensor_col, start_time, end_time,
            event_count, max_excess_ratio, severity, event_types
        """
        params = params or {}

        # Update parameters from params dict
        threshold_n_std = params.get("threshold_n_std", self.threshold_n_std)
        cusum_drift = params.get("cusum_drift", self.cusum_drift)
        cusum_threshold = params.get("cusum_threshold", self.cusum_threshold)
        pelt_min_size = params.get("pelt_min_size", self.pelt_min_size)
        gap_hours = params.get("gap_hours", self.gap_hours)

        # Temporarily update detector parameters if different
        original_cusum_drift = self.cusum_detector.drift
        original_cusum_threshold = self.cusum_detector.threshold
        original_pelt_min_size = self.pelt_detector.min_size

        self.cusum_detector.drift = cusum_drift
        self.cusum_detector.threshold = cusum_threshold
        self.pelt_detector.min_size = pelt_min_size

        all_events = []

        # Run threshold detection
        try:
            threshold_events = self._run_threshold_detection(features_df, threshold_n_std)
            all_events.extend(threshold_events)
        except Exception as e:
            print(f"Threshold detection error: {e}")

        # Run CUSUM detection
        try:
            cusum_params = {"drift": cusum_drift, "threshold": cusum_threshold, "min_size": 30}
            cusum_events = self.cusum_detector.detect_all_devices(features_df, params=cusum_params)
            all_events.extend(cusum_events)
        except Exception as e:
            print(f"CUSUM detection error: {e}")

        # Run PELT detection
        try:
            pelt_params = {"min_size": pelt_min_size}
            pelt_events = self.pelt_detector.detect_all_devices(features_df, params=pelt_params)
            all_events.extend(pelt_events)
        except Exception as e:
            print(f"PELT detection error: {e}")

        # Restore original parameters
        self.cusum_detector.drift = original_cusum_drift
        self.cusum_detector.threshold = original_cusum_threshold
        self.pelt_detector.min_size = original_pelt_min_size

        # Aggregate events
        aggregated_alerts = self.event_aggregator.aggregate(all_events, gap_hours=gap_hours)

        # Store as active alerts
        self._active_alerts = aggregated_alerts

        # Convert to DataFrame
        if not aggregated_alerts:
            return pd.DataFrame()

        alerts_df = pd.DataFrame(aggregated_alerts)
        alerts_df = alerts_df.rename(columns={
            "start_time": "start_time",
            "end_time": "end_time",
        })

        return alerts_df

    def _run_threshold_detection(
        self, features_df: pd.DataFrame, n_std: float
    ) -> list[dict]:
        """Run threshold detection on features DataFrame.

        Args:
            features_df: Features DataFrame.
            n_std: Number of standard deviations for threshold.

        Returns:
            List of threshold anomaly events.
        """
        all_events = []

        # Determine if features_df has multi-index (device_id, timestamp)
        # or flat structure with device_id column
        if isinstance(features_df.index, pd.MultiIndex):
            device_ids = features_df.index.get_level_values(0).unique()
        elif "device_id" in features_df.columns:
            device_ids = features_df["device_id"].unique()
        else:
            device_ids = [None]

        sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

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

            # Get sensor columns that exist in the DataFrame
            available_sensors = [col for col in sensor_columns if col in device_df.columns]

            n_std_config = {col: n_std for col in available_sensors}

            # Run threshold detection
            events = self.threshold_detector.detect_all_sensors(
                device_df, n_std_config=n_std_config, device_id=dev_id
            )
            all_events.extend(events)

        return all_events

    def get_active_alerts(
        self,
        severity: Optional[str] = None,
        hours: int = 24,
        device_id: Optional[str] = None,
    ) -> list[dict]:
        """Get active alerts within the specified time window.

        Args:
            severity: Optional filter for alert severity
                     ('critical', 'warning', 'info').
            hours: Time window in hours from now. Default 24.
            device_id: Optional filter for specific device.

        Returns:
            List of active alert dictionaries matching the criteria.
        """
        if not self._active_alerts:
            return []

        cutoff_time = datetime.now() - timedelta(hours=hours)

        filtered_alerts = []

        for alert in self._active_alerts:
            # Filter by time
            alert_end_time = alert.get("end_time")
            if isinstance(alert_end_time, pd.Timestamp):
                alert_end_time = alert_end_time.to_pydatetime()

            if alert_end_time and alert_end_time < cutoff_time:
                continue

            # Filter by severity
            if severity is not None and alert.get("severity") != severity:
                continue

            # Filter by device
            if device_id is not None and alert.get("device_id") != device_id:
                continue

            filtered_alerts.append(alert)

        return filtered_alerts

    def get_alerts_summary(self) -> dict:
        """Get a summary of all active alerts.

        Returns:
            Dictionary with alert counts by severity level.
        """
        if not self._active_alerts:
            return {
                "total": 0,
                "critical": 0,
                "warning": 0,
                "info": 0,
            }

        summary = {
            "total": len(self._active_alerts),
            "critical": 0,
            "warning": 0,
            "info": 0,
        }

        for alert in self._active_alerts:
            severity = alert.get("severity", "info")
            if severity in summary:
                summary[severity] += 1

        return summary
