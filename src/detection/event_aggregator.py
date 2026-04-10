"""Event aggregator for merging continuous anomaly and change point events.

Aggregates events from ThresholdDetector, CUSUMDetector, and PELTDetector
into unified alert events, merging continuous events within a time gap.
"""

from datetime import timedelta
from typing import Optional

import pandas as pd


class EventAggregator:
    """Aggregate continuous anomaly events into unified alerts.

    Merges events from different detectors that occur on the same device
    and sensor within a specified time gap, creating consolidated alert
    events with severity classification.
    """

    def __init__(self, gap_hours: int = 6):
        """Initialize the EventAggregator.

        Args:
            gap_hours: Time gap in hours for merging continuous events.
                       Events within this gap on the same device/sensor
                       will be merged into a single alert. Default 6 hours.
        """
        self.gap_hours = gap_hours

    def aggregate(
        self,
        events_list: list[dict],
        gap_hours: Optional[int] = None,
        same_device: bool = True,
    ) -> list[dict]:
        """Aggregate continuous events into unified alerts.

        Args:
            events_list: Combined list of events from all detectors.
                        Each event should have: device_id, sensor_col, timestamp.
                        Threshold events also have: excess_ratio.
                        CUSUM/PELT events have: change_point_idx, direction.
            gap_hours: Optional override for instance gap_hours parameter.
            same_device: If True, only merge events from the same device.
                        Default True.

        Returns:
            List of aggregated alert dictionaries with keys:
            - device_id: Device identifier
            - sensor_col: Sensor column name
            - start_time: Start timestamp of the aggregated event
            - end_time: End timestamp of the aggregated event
            - event_count: Number of events merged
            - max_excess_ratio: Maximum excess ratio (for severity)
            - severity: 'critical', 'warning', or 'info'
            - event_types: List of source event types merged
        """
        if not events_list:
            return []

        gap_hours = gap_hours if gap_hours is not None else self.gap_hours

        # Normalize events to have consistent fields
        normalized = self._normalize_events(events_list)

        if not normalized:
            return []

        # Sort by device_id, sensor_col, then timestamp
        normalized.sort(key=lambda x: (x["device_id"], x["sensor_col"], x["timestamp"]))

        # Group events by device_id and sensor_col
        groups = {}
        for event in normalized:
            key = (event["device_id"], event["sensor_col"])
            if key not in groups:
                groups[key] = []
            groups[key].append(event)

        # Merge events within each group
        merged_alerts = []
        for (device_id, sensor_col), group_events in groups.items():
            merged = self._merge_group_events(group_events, gap_hours)
            for alert in merged:
                alert["device_id"] = device_id
                alert["sensor_col"] = sensor_col
                merged_alerts.append(alert)

        return merged_alerts

    def _normalize_events(self, events_list: list[dict]) -> list[dict]:
        """Normalize events from different detectors to a common format.

        Args:
            events_list: Raw events from detectors.

        Returns:
            List of normalized events with consistent fields.
        """
        normalized = []

        for event in events_list:
            # Skip events without required fields
            if "timestamp" not in event:
                continue

            device_id = event.get("device_id", "unknown")
            sensor_col = event.get("sensor_col", "unknown")

            if device_id == "unknown" or sensor_col == "unknown":
                continue

            # Normalize excess_ratio
            excess_ratio = event.get("excess_ratio", 0.0)

            # Determine event type
            if "cumulative_sum" in event:
                event_type = "cusum"
            elif "segment_start" in event:
                event_type = "pelt"
            else:
                event_type = "threshold"

            normalized.append({
                "timestamp": pd.Timestamp(event["timestamp"]),
                "device_id": device_id,
                "sensor_col": sensor_col,
                "excess_ratio": float(excess_ratio) if excess_ratio is not None else 0.0,
                "event_type": event_type,
            })

        return normalized

    def _merge_group_events(
        self, group_events: list[dict], gap_hours: int
    ) -> list[dict]:
        """Merge continuous events within a group.

        Args:
            group_events: List of events for the same device/sensor.
            gap_hours: Time gap in hours for merging.

        Returns:
            List of merged alert dictionaries.
        """
        if not group_events:
            return []

        # Sort by timestamp
        group_events.sort(key=lambda x: x["timestamp"])

        merged_alerts = []
        current_alert = None

        for event in group_events:
            if current_alert is None:
                # Start first alert
                current_alert = {
                    "start_time": event["timestamp"],
                    "end_time": event["timestamp"],
                    "event_count": 1,
                    "max_excess_ratio": event["excess_ratio"],
                    "event_types": [event["event_type"]],
                }
            else:
                # Check if this event is within the gap
                time_diff = (event["timestamp"] - current_alert["end_time"]).total_seconds() / 3600

                if time_diff <= gap_hours:
                    # Merge with current alert
                    current_alert["end_time"] = event["timestamp"]
                    current_alert["event_count"] += 1
                    current_alert["max_excess_ratio"] = max(
                        current_alert["max_excess_ratio"], event["excess_ratio"]
                    )
                    if event["event_type"] not in current_alert["event_types"]:
                        current_alert["event_types"].append(event["event_type"])
                else:
                    # Finalize current alert and start new one
                    current_alert["severity"] = self._compute_severity(
                        current_alert["max_excess_ratio"]
                    )
                    merged_alerts.append(current_alert)
                    current_alert = {
                        "start_time": event["timestamp"],
                        "end_time": event["timestamp"],
                        "event_count": 1,
                        "max_excess_ratio": event["excess_ratio"],
                        "event_types": [event["event_type"]],
                    }

        # Don't forget the last alert
        if current_alert is not None:
            current_alert["severity"] = self._compute_severity(
                current_alert["max_excess_ratio"]
            )
            merged_alerts.append(current_alert)

        return merged_alerts

    def _compute_severity(self, max_excess_ratio: float) -> str:
        """Compute severity based on maximum excess ratio.

        Args:
            max_excess_ratio: Maximum excess ratio of the aggregated events.

        Returns:
            Severity level: 'critical', 'warning', or 'info'.
        """
        if max_excess_ratio > 0.5:
            return "critical"
        elif max_excess_ratio > 0.2:
            return "warning"
        else:
            return "info"
