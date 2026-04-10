"""Equipment state classifier based on sensor feature thresholds."""

import pandas as pd
from typing import Literal


# Default device type baselines for relative threshold calculation
DEFAULT_BASELINES = {
    "CT": {"temperature": 35.0, "pressure": 101.3, "power_draw": 80000.0, "vibration": 0.5},
    "MRI": {"temperature": 33.0, "pressure": 101.0, "power_draw": 60000.0, "vibration": 0.4},
    "超声": {"temperature": 30.0, "pressure": 101.3, "power_draw": 20000.0, "vibration": 0.3},
    "DR": {"temperature": 28.0, "pressure": 101.3, "power_draw": 15000.0, "vibration": 0.2},
    "腔镜": {"temperature": 32.0, "pressure": 101.3, "power_draw": 10000.0, "vibration": 0.4},
    "麻醉机": {"temperature": 30.0, "pressure": 101.0, "power_draw": 5000.0, "vibration": 0.3},
    "监护仪": {"temperature": 28.0, "pressure": 101.3, "power_draw": 1000.0, "vibration": 0.1},
}

# Default absolute thresholds
DEFAULT_THRESHOLDS = {
    "temperature": {"warn": 40.0, "crit": 45.0},
    "pressure": {"warn": 102.0, "crit": 103.0},
    "power_draw": {"warn": 0.15, "crit": 0.25},  # relative increase from baseline
    "vibration": {"warn": 3.0, "crit": 5.0},  # relative increase multiplier
}


class EquipmentStateClassifier:
    """Classify equipment state based on sensor features.

    States:
        - normal: All indicators within normal range
        - warning: Any indicator exceeds warning threshold
        - critical: Any indicator exceeds critical threshold
        - fault: Sensor data missing or values anomalous
    """

    def __init__(self, config: dict = None):
        """Initialize the classifier with optional configuration.

        Args:
            config: Configuration dictionary with thresholds and baselines.
                If None, uses default thresholds and baselines.
        """
        self.config = config or {}
        self._baselines = self.config.get("baselines", DEFAULT_BASELINES)
        self._thresholds = self.config.get("thresholds", DEFAULT_THRESHOLDS)

    def classify(
        self, device_id: str, device_type: str, sensor_features: dict
    ) -> Literal["normal", "warning", "critical", "fault"]:
        """Classify the current state of a device based on sensor features.

        Args:
            device_id: Device ID string.
            device_type: Type of device (e.g., CT, MRI, 超声).
            sensor_features: Dictionary mapping sensor names to their feature dicts.
                Each feature dict should contain 'mean', 'std', 'min', 'max', etc.

        Returns:
            State string: 'normal', 'warning', 'critical', or 'fault'.
        """
        # Check for fault conditions first
        if self._is_fault(sensor_features):
            return "fault"

        # Get device-specific thresholds
        thresholds = self._get_device_thresholds(device_type)

        # Check each sensor for warning/critical conditions
        has_warning = False
        has_critical = False

        for sensor_name, features in sensor_features.items():
            if not isinstance(features, dict):
                continue

            mean_val = features.get("mean")
            if mean_val is None:
                continue

            state = self._classify_sensor(sensor_name, mean_val, device_type, thresholds)
            if state == "critical":
                has_critical = True
            elif state == "warning":
                has_warning = True

        if has_critical:
            return "critical"
        elif has_warning:
            return "warning"
        else:
            return "normal"

    def _is_fault(self, sensor_features: dict) -> bool:
        """Check if any sensor is in fault state.

        Fault conditions:
        - No data at all
        - All NaN values
        - Values that are obviously wrong (negative pressure, etc.)
        """
        if not sensor_features:
            return True

        for sensor_name, features in sensor_features.items():
            if not isinstance(features, dict):
                return True

            # Check if all values are NaN
            values = [
                features.get("mean"),
                features.get("std"),
                features.get("min"),
                features.get("max"),
            ]
            if all(v is None or (isinstance(v, float) and pd.isna(v)) for v in values):
                return True

            # Check for obviously wrong values
            mean_val = features.get("mean")
            if mean_val is not None:
                # Negative temperature is obviously wrong
                if sensor_name == "temperature" and mean_val < -50:
                    return True
                # Negative pressure is obviously wrong
                if sensor_name == "pressure" and mean_val < 0:
                    return True
                # Negative power is obviously wrong
                if sensor_name == "power_draw" and mean_val < 0:
                    return True
                # Negative vibration is obviously wrong
                if sensor_name == "vibration" and mean_val < 0:
                    return True

        return False

    def _classify_sensor(
        self,
        sensor_name: str,
        mean_val: float,
        device_type: str,
        thresholds: dict,
    ) -> Literal["normal", "warning", "critical"]:
        """Classify a single sensor's state.

        Args:
            sensor_name: Name of the sensor.
            mean_val: Mean value of the sensor.
            device_type: Type of device.
            thresholds: Threshold configuration.

        Returns:
            State: 'normal', 'warning', or 'critical'.
        """
        if sensor_name not in thresholds:
            return "normal"

        sensor_thresholds = thresholds[sensor_name]

        if sensor_name == "temperature":
            # Absolute thresholds for temperature
            warn_temp = sensor_thresholds.get("warn", 40.0)
            crit_temp = sensor_thresholds.get("crit", 45.0)
            if mean_val >= crit_temp:
                return "critical"
            elif mean_val >= warn_temp:
                return "warning"

        elif sensor_name == "pressure":
            # Absolute thresholds for pressure
            warn_press = sensor_thresholds.get("warn", 102.0)
            crit_press = sensor_thresholds.get("crit", 103.0)
            if mean_val >= crit_press:
                return "critical"
            elif mean_val >= warn_press:
                return "warning"

        elif sensor_name == "power_draw":
            # Relative thresholds for power draw
            baseline = self._get_baseline(device_type, "power_draw")
            if baseline <= 0:
                return "normal"
            relative_increase = (mean_val - baseline) / baseline
            warn_rel = sensor_thresholds.get("warn", 0.15)
            crit_rel = sensor_thresholds.get("crit", 0.25)
            if relative_increase >= crit_rel:
                return "critical"
            elif relative_increase >= warn_rel:
                return "warning"

        elif sensor_name == "vibration":
            # Relative thresholds for vibration (multiplier)
            baseline = self._get_baseline(device_type, "vibration")
            if baseline <= 0:
                return "normal"
            multiplier = mean_val / baseline
            warn_mult = sensor_thresholds.get("warn", 3.0)
            crit_mult = sensor_thresholds.get("crit", 5.0)
            if multiplier >= crit_mult:
                return "critical"
            elif multiplier >= warn_mult:
                return "warning"

        return "normal"

    def _get_baseline(self, device_type: str, sensor_name: str) -> float:
        """Get the baseline value for a sensor on a device type.

        Args:
            device_type: Type of device.
            sensor_name: Name of the sensor.

        Returns:
            Baseline value, or 0 if not found.
        """
        baselines = self._baselines.get(device_type, {})
        return baselines.get(sensor_name, 0.0)

    def _get_device_thresholds(self, device_type: str) -> dict:
        """Get thresholds for a device type.

        Currently returns default thresholds.
        In the future, could support per-device-type thresholds.

        Args:
            device_type: Type of device.

        Returns:
            Dictionary of sensor thresholds.
        """
        # For now, use default thresholds. Could be extended to support
        # per-device-type threshold overrides from config.
        return self._thresholds

    def get_state_transitions(
        self, history_df: pd.DataFrame
    ) -> list[dict]:
        """Extract state transitions from state history.

        Args:
            history_df: DataFrame with 'timestamp' and 'state' columns.

        Returns:
            List of state transitions as dicts:
            [{timestamp, from_state, to_state}, ...]
        """
        if history_df is None or len(history_df) == 0:
            return []

        if "timestamp" not in history_df.columns or "state" not in history_df.columns:
            return []

        history = history_df.sort_values("timestamp")
        transitions = []

        prev_state = None
        for _, row in history.iterrows():
            curr_state = row["state"]
            if prev_state is not None and curr_state != prev_state:
                transitions.append(
                    {
                        "timestamp": row["timestamp"],
                        "from_state": prev_state,
                        "to_state": curr_state,
                    }
                )
            prev_state = curr_state

        return transitions

    def classify_history(
        self,
        device_id: str,
        device_type: str,
        features_history: dict[str, pd.DataFrame],
    ) -> pd.DataFrame:
        """Classify device state over a history of features.

        Args:
            device_id: Device ID.
            device_type: Device type.
            features_history: Dict mapping sensor name to DataFrame with
                timestamp index and feature columns (mean, std, min, max).

        Returns:
            DataFrame with timestamp and state columns, sorted by timestamp.
        """
        if not features_history:
            return pd.DataFrame(columns=["timestamp", "state"])

        # Get all timestamps across all sensors
        all_timestamps = set()
        for sensor_df in features_history.values():
            if sensor_df is not None and len(sensor_df) > 0:
                all_timestamps.update(sensor_df.index)

        if not all_timestamps:
            return pd.DataFrame(columns=["timestamp", "state"])

        timestamps = sorted(all_timestamps)
        results = []

        for ts in timestamps:
            sensor_features = {}
            for sensor_name, sensor_df in features_history.items():
                if sensor_df is not None and len(sensor_df) > 0:
                    # Find the row at or before this timestamp
                    mask = sensor_df.index <= ts
                    if mask.any():
                        row = sensor_df.loc[mask].iloc[-1]
                        sensor_features[sensor_name] = {
                            "mean": row.get("mean"),
                            "std": row.get("std"),
                            "min": row.get("min"),
                            "max": row.get("max"),
                        }

            state = self.classify(device_id, device_type, sensor_features)
            results.append({"timestamp": ts, "state": state})

        return pd.DataFrame(results)
