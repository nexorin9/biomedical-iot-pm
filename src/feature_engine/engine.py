"""Main feature extraction engine that orchestrates all feature engineering modules."""

from datetime import datetime
from typing import Optional

import pandas as pd

from .feature_store import FeatureStore
from .state_classifier import EquipmentStateClassifier
from .trend_detector import TrendDetector
from .window_stats import SlidingWindowStats


class FeatureEngine:
    """Main feature extraction engine.

    Orchestrates window statistics, trend detection, and state classification
    to produce a unified feature DataFrame for all devices.
    """

    def __init__(
        self,
        window_hours: int = 60,
        step_hours: int = 1,
        trend_window_size: int = 1440,
        state_config: dict = None,
        store_dir: str = "data/features",
    ):
        """Initialize the FeatureEngine.

        Args:
            window_hours: Window size for sliding window statistics (default 60).
            step_hours: Step size for sliding window (default 1).
            trend_window_size: Window size for trend detection (default 1440, ~5 days).
            state_config: Optional configuration for state classifier.
            store_dir: Directory for feature persistence.
        """
        self.window_hours = window_hours
        self.step_hours = step_hours
        self.trend_window_size = trend_window_size

        # Initialize sub-modules
        self.window_stats = SlidingWindowStats()
        self.trend_detector = TrendDetector()
        self.state_classifier = EquipmentStateClassifier(state_config)
        self.feature_store = FeatureStore(store_dir)

        # Default sensor columns
        self.sensor_columns = ["temperature", "pressure", "power_draw", "vibration"]

    def run_all(
        self,
        equipment_adapter,
        sensor_adapter,
        device_ids: list[str],
        start_date: datetime,
        end_date: datetime,
        save_features: bool = True,
    ) -> pd.DataFrame:
        """Run feature extraction for all devices.

        Args:
            equipment_adapter: EquipmentLedgerAdapter instance.
            sensor_adapter: SensorAdapter instance.
            device_ids: List of device IDs to process.
            start_date: Start datetime for analysis window.
            end_date: End datetime for analysis window.
            save_features: Whether to save features to FeatureStore.

        Returns:
            DataFrame with combined features for all devices.
        """
        all_features = []

        for device_id in device_ids:
            try:
                features = self.run_single(
                    device_id, sensor_adapter, equipment_adapter, start_date, end_date
                )
                if features is not None and len(features) > 0:
                    all_features.append(features)
                    if save_features:
                        self.feature_store.save(features, device_id)
            except Exception as e:
                # Log error but continue with other devices
                print(f"Error processing device {device_id}: {e}")
                continue

        if not all_features:
            return pd.DataFrame()

        return pd.concat(all_features, ignore_index=False)

    def run_single(
        self,
        device_id: str,
        sensor_adapter,
        equipment_adapter=None,
        start_date: datetime = None,
        end_date: datetime = None,
    ) -> pd.DataFrame:
        """Run feature extraction for a single device.

        Args:
            device_id: Device ID to process.
            sensor_adapter: SensorAdapter instance.
            equipment_adapter: Optional EquipmentLedgerAdapter instance.
            start_date: Optional start datetime.
            end_date: Optional end datetime.

        Returns:
            DataFrame with computed features for the device.
        """
        # Get device type from equipment adapter if available
        device_type = device_id.split("-")[0] if equipment_adapter is None else None
        if equipment_adapter is not None:
            try:
                device_info = equipment_adapter.get_device(device_id)
                device_type = device_info.get("device_type", device_type)
            except Exception:
                pass

        # Load sensor data for the device
        try:
            sensor_df = sensor_adapter.load_device(device_id, sensor_adapter.sensor_dir, start_date, end_date)
        except Exception as e:
            print(f"Error loading sensor data for {device_id}: {e}")
            return pd.DataFrame()

        if sensor_df.empty:
            return pd.DataFrame()

        # Ensure timestamp index
        if "timestamp" in sensor_df.columns:
            sensor_df["timestamp"] = pd.to_datetime(sensor_df["timestamp"])
            sensor_df = sensor_df.set_index("timestamp").sort_index()

        # Compute sliding window statistics for all sensors
        window_features = self._compute_window_features(sensor_df, device_id)

        # Compute trend features
        trend_features = self._compute_trend_features(sensor_df, device_id)

        # Merge window and trend features by timestamp
        merged = self._merge_features(window_features, trend_features)

        # Add device_id and device_type columns
        merged["device_id"] = device_id
        merged["device_type"] = device_type or "unknown"

        # Add state classification
        merged = self._add_state_classification(merged, device_id, device_type)

        return merged

    def _compute_window_features(
        self, sensor_df: pd.DataFrame, device_id: str
    ) -> pd.DataFrame:
        """Compute sliding window statistics for all sensors.

        Args:
            sensor_df: DataFrame with sensor data.
            device_id: Device ID.

        Returns:
            DataFrame with window statistics indexed by timestamp.
        """
        all_window_dfs = []

        for sensor_col in self.sensor_columns:
            if sensor_col not in sensor_df.columns:
                continue

            try:
                window_df = self.window_stats.compute(
                    sensor_df.reset_index(),  # Pass DataFrame with timestamp column
                    device_id,
                    sensor_col,
                    self.window_hours,
                    self.step_hours,
                )

                if window_df is not None and len(window_df) > 0:
                    window_df = window_df.set_index("timestamp")
                    window_df = window_df.add_prefix(f"{sensor_col}_")
                    all_window_dfs.append(window_df)
            except Exception as e:
                print(f"Error computing window stats for {device_id}/{sensor_col}: {e}")
                continue

        if not all_window_dfs:
            return pd.DataFrame()

        merged_window = pd.concat(all_window_dfs, axis=1)
        return merged_window

    def _compute_trend_features(
        self, sensor_df: pd.DataFrame, device_id: str
    ) -> pd.DataFrame:
        """Compute trend features for all sensors.

        Args:
            sensor_df: DataFrame with sensor data.
            device_id: Device ID.

        Returns:
            DataFrame with trend features indexed by timestamp.
        """
        all_trend_dfs = []

        for sensor_col in self.sensor_columns:
            if sensor_col not in sensor_df.columns:
                continue

            try:
                trend_results = self.trend_detector.detect(
                    sensor_df[sensor_col].dropna(),
                    self.trend_window_size,
                )

                if trend_results:
                    # Convert trend results to DataFrame with timestamps
                    trend_df = self._trend_results_to_df(
                        trend_results, sensor_df.index, sensor_col
                    )
                    if trend_df is not None and len(trend_df) > 0:
                        all_trend_dfs.append(trend_df)
            except Exception as e:
                print(f"Error computing trend for {device_id}/{sensor_col}: {e}")
                continue

        if not all_trend_dfs:
            return pd.DataFrame()

        merged_trends = pd.concat(all_trend_dfs, axis=1)
        return merged_trends

    def _trend_results_to_df(
        self, trend_results: list[dict], timestamps: pd.DatetimeIndex, sensor_col: str
    ) -> pd.DataFrame:
        """Convert trend detection results to a DataFrame.

        Args:
            trend_results: List of trend detection results.
            timestamps: Original timestamps from sensor data.
            sensor_col: Sensor column name.

        Returns:
            DataFrame with trend features.
        """
        rows = []
        for result in trend_results:
            start_idx = result["start_idx"]
            end_idx = result["end_idx"]

            if end_idx < len(timestamps):
                # Use the end timestamp of the window
                ts = timestamps[end_idx]
            else:
                continue

            rows.append({
                f"{sensor_col}_trend_slope": result["slope"],
                f"{sensor_col}_trend_direction": result["direction"],
            })

        if not rows:
            return pd.DataFrame()

        trend_df = pd.DataFrame(rows)
        # Align with the sliding window timestamps by taking every Nth timestamp
        # where N is the trend window size
        window_size = self.trend_window_size
        aligned_ts = timestamps[window_size - 1 :: window_size][: len(rows)]
        if len(aligned_ts) < len(rows):
            # Adjust row count to match available timestamps
            rows = rows[: len(aligned_ts)]

        trend_df.index = aligned_ts[: len(trend_df)]
        return trend_df

    def _merge_features(
        self, window_features: pd.DataFrame, trend_features: pd.DataFrame
    ) -> pd.DataFrame:
        """Merge window features and trend features by timestamp.

        Args:
            window_features: DataFrame from window statistics.
            trend_features: DataFrame from trend detection.

        Returns:
            Merged DataFrame.
        """
        if window_features.empty:
            return trend_features
        if trend_features.empty:
            return window_features

        # Reindex trend features to window feature timestamps
        merged = window_features.join(trend_features, how="left")
        return merged

    def _add_state_classification(
        self, features_df: pd.DataFrame, device_id: str, device_type: str
    ) -> pd.DataFrame:
        """Add state classification to features DataFrame.

        Args:
            features_df: DataFrame with computed features.
            device_id: Device ID.
            device_type: Device type.

        Returns:
            DataFrame with added 'state' column.
        """
        if features_df.empty:
            return features_df

        states = []
        for idx, row in features_df.iterrows():
            # Build sensor_features dict for classifier
            sensor_features = {}
            for sensor_col in self.sensor_columns:
                col_mean = f"{sensor_col}_mean"
                col_std = f"{sensor_col}_std"
                col_min = f"{sensor_col}_min"
                col_max = f"{sensor_col}_max"

                if col_mean in row.index:
                    sensor_features[sensor_col] = {
                        "mean": row.get(col_mean),
                        "std": row.get(col_std),
                        "min": row.get(col_min),
                        "max": row.get(col_max),
                    }

            if sensor_features:
                state = self.state_classifier.classify(device_id, device_type, sensor_features)
            else:
                state = "fault"

            states.append(state)

        features_df = features_df.copy()
        features_df["state"] = states
        return features_df

    def get_feature_summary(self, device_id: str) -> dict:
        """Get a summary of the latest features for a device.

        Args:
            device_id: Device ID.

        Returns:
            Dictionary with latest feature values and state.
        """
        latest = self.feature_store.get_latest(device_id)
        if not latest:
            return {}

        # Extract key summary fields
        summary = {
            "device_id": device_id,
            "timestamp": latest.get("timestamp"),
            "state": latest.get("state", "unknown"),
        }

        # Add latest sensor means
        for col in self.sensor_columns:
            mean_col = f"{col}_mean"
            if mean_col in latest:
                summary[mean_col] = latest[mean_col]

        # Add dominant trends
        for col in self.sensor_columns:
            trend_col = f"{col}_trend_direction"
            if trend_col in latest:
                summary[trend_col] = latest[trend_col]

        return summary