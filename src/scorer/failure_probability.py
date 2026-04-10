"""Failure probability scoring for equipment.

Calculates the probability of equipment failure based on sensor trend analysis,
anomaly event frequency, and maintenance history.
"""

from datetime import datetime, timedelta
from typing import Optional


class FailureProbabilityScorer:
    """Calculate equipment failure probability score.

    Failure probability is computed based on:
    - Sensor trend score (0-0.4): rising trends indicate degradation
    - Anomaly events score (0-0.4): more recent events indicate higher risk
    - Maintenance penalties: overdue maintenance and frequent failures reduce score
    """

    def __init__(
        self,
        trend_weight: float = 0.4,
        event_weight: float = 0.4,
        overdue_penalty: float = 0.2,
        history_penalty: float = 0.2,
    ):
        """Initialize the FailureProbabilityScorer.

        Args:
            trend_weight: Maximum weight for trend score. Default 0.4.
            event_weight: Maximum weight for anomaly events score. Default 0.4.
            overdue_penalty: Penalty for overdue maintenance. Default 0.2.
            history_penalty: Penalty for frequent failures. Default 0.2.
        """
        self.trend_weight = trend_weight
        self.event_weight = event_weight
        self.overdue_penalty = overdue_penalty
        self.history_penalty = history_penalty

    def score(
        self,
        device_id: str,
        sensor_trend: dict,
        anomaly_events: list[dict],
        maintenance_history: dict,
    ) -> float:
        """Calculate failure probability score for a device.

        Args:
            device_id: Device identifier.
            sensor_trend: Sensor trend information containing:
                - direction: 'rising', 'stable', or 'falling'
                - slope: float representing trend slope (positive = rising)
                - sensor_col: sensor column name
            anomaly_events: List of anomaly events in the last 30 days.
                Each event should have 'timestamp' and 'severity' fields.
            maintenance_history: Maintenance history containing:
                - last_maintenance_date: datetime of last completed maintenance
                - maintenance_cycle_days: expected days between maintenance
                - is_overdue: bool indicating if maintenance is overdue
                - failure_count_180d: int number of failures in last 180 days

        Returns:
            Failure probability score between 0 and 1.
            Higher scores indicate higher probability of failure.
        """
        # Calculate trend score (0 to trend_weight)
        trend_score = self._compute_trend_score(sensor_trend)

        # Calculate anomaly events score (0 to event_weight)
        event_score = self._compute_event_score(anomaly_events)

        # Apply maintenance penalties
        penalty = 0.0

        # Overdue maintenance penalty
        if maintenance_history.get("is_overdue", False):
            penalty += self.overdue_penalty

        # Frequent failure history penalty
        failure_count = maintenance_history.get("failure_count_180d", 0)
        if failure_count > 3:
            penalty += self.history_penalty

        # Calculate final score with clamping
        final_score = trend_score + event_score - penalty
        final_score = max(0.0, min(1.0, final_score))

        return final_score

    def _compute_trend_score(self, sensor_trend: dict) -> float:
        """Compute trend score based on sensor trend direction and slope.

        Args:
            sensor_trend: Trend information dict with direction and slope.

        Returns:
            Trend score between 0 and trend_weight.
        """
        if not sensor_trend:
            return 0.0

        direction = sensor_trend.get("direction", "stable")
        slope = sensor_trend.get("slope", 0.0)

        if direction == "stable":
            return 0.0
        elif direction == "falling":
            # Falling trends are considered negative, not a failure indicator
            return 0.0
        else:
            # Rising trend: score proportional to slope magnitude
            # Normalize slope: typical range is -1 to 1, we care about positive
            normalized_slope = max(0.0, min(1.0, abs(slope) * 10))
            return normalized_slope * self.trend_weight

    def _compute_event_score(
        self, anomaly_events: list[dict], days: int = 30
    ) -> float:
        """Compute anomaly events score based on recent event frequency.

        Args:
            anomaly_events: List of anomaly events.
            days: Number of days to look back. Default 30.

        Returns:
            Event score between 0 and event_weight.
        """
        if not anomaly_events:
            return 0.0

        # Count events in the lookback period
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_events = [
            e for e in anomaly_events
            if isinstance(e.get("timestamp"), datetime)
            and e["timestamp"] >= cutoff_date
        ]

        # Each event contributes 0.1, max event_weight
        event_score = len(recent_events) * 0.1
        return min(event_score, self.event_weight)

    def get_failure_horizon_days(self, score: float) -> int:
        """Estimate days until potential failure based on score.

        Args:
            score: Failure probability score (0-1).

        Returns:
            Estimated days until failure:
            - score > 0.7: 3 days
            - score > 0.5: 7 days
            - score > 0.3: 14 days
            - else: 30 days
        """
        if score > 0.7:
            return 3
        elif score > 0.5:
            return 7
        elif score > 0.3:
            return 14
        else:
            return 30

    def get_risk_level(self, score: float) -> str:
        """Classify risk level based on failure probability score.

        Args:
            score: Failure probability score (0-1).

        Returns:
            Risk level: 'critical', 'high', 'medium', or 'low'.
        """
        if score > 0.7:
            return "critical"
        elif score > 0.5:
            return "high"
        elif score > 0.3:
            return "medium"
        else:
            return "low"

    def score_from_features(
        self,
        device_id: str,
        feature_summary: dict,
        anomaly_events: list[dict],
        maintenance_history: dict,
    ) -> float:
        """Calculate failure probability from feature summary.

        This is a convenience method that extracts trend information
        from a feature summary dictionary.

        Args:
            device_id: Device identifier.
            feature_summary: Feature summary containing:
                - trends: dict mapping sensor_col to trend info
                - current_state: 'normal', 'warning', 'critical', or 'fault'
            anomaly_events: List of anomaly events.
            maintenance_history: Maintenance history dict.

        Returns:
            Failure probability score between 0 and 1.
        """
        # Get the worst trend across all sensors
        trends = feature_summary.get("trends", {})
        worst_trend = None
        max_severity = 0

        for sensor_col, trend_info in trends.items():
            # Map state to severity weight
            state = trend_info.get("state", "normal")
            state_severity = {
                "normal": 0,
                "warning": 1,
                "critical": 2,
                "fault": 3,
            }.get(state, 0)

            if state_severity > max_severity:
                max_severity = state_severity
                worst_trend = {
                    "direction": trend_info.get("direction", "stable"),
                    "slope": trend_info.get("slope", 0.0),
                    "sensor_col": sensor_col,
                }

        # If no trend info, use state-based fallback
        if worst_trend is None:
            current_state = feature_summary.get("current_state", "normal")
            state_severity = {
                "normal": 0,
                "warning": 0.2,
                "critical": 0.6,
                "fault": 0.9,
            }.get(current_state, 0)
            return max(0.0, min(1.0, state_severity))

        return self.score(device_id, worst_trend, anomaly_events, maintenance_history)
