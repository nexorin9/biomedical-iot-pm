"""Feature persistence layer for storing and retrieving computed sensor features."""

import os
from datetime import datetime
from pathlib import Path

import pandas as pd


class FeatureStore:
    """Persist and retrieve computed sensor features.

    Features are stored as per-device CSV files in the specified directory.
    Supports appending new features and loading historical features.
    """

    def __init__(self, store_dir: str = "data/features"):
        """Initialize the FeatureStore.

        Args:
            store_dir: Directory path where feature CSV files are stored.
                Files are named as 'features_{device_id}.csv'.
        """
        self.store_dir = store_dir
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        """Ensure the store directory exists."""
        os.makedirs(self.store_dir, exist_ok=True)

    def _get_file_path(self, device_id: str) -> str:
        """Get the file path for a device's features.

        Args:
            device_id: Device identifier.

        Returns:
            Full path to the device's feature CSV file.
        """
        return os.path.join(self.store_dir, f"features_{device_id}.csv")

    def save(self, features_df: pd.DataFrame, device_id: str) -> None:
        """Save features for a device (append mode if file exists).

        Args:
            features_df: DataFrame with feature data. Must contain 'timestamp' column.
            device_id: Device identifier.
        """
        if features_df is None or len(features_df) == 0:
            return

        file_path = self._get_file_path(device_id)
        self._ensure_dir()

        # Prepare data for saving
        df_to_save = features_df.copy()
        if "timestamp" in df_to_save.columns and not isinstance(
            df_to_save.index, pd.DatetimeIndex
        ):
            df_to_save["timestamp"] = pd.to_datetime(df_to_save["timestamp"])
            df_to_save = df_to_save.set_index("timestamp")

        # If file exists, load existing and append new data
        if os.path.exists(file_path):
            existing_df = pd.read_csv(file_path)
            existing_df["timestamp"] = pd.to_datetime(existing_df["timestamp"])
            existing_df = existing_df.set_index("timestamp")

            # Append new features (drop duplicates based on timestamp)
            combined = pd.concat([existing_df, df_to_save])
            combined = combined[~combined.index.duplicated(keep="last")]
            combined = combined.sort_index()

            combined.to_csv(file_path)
        else:
            df_to_save.to_csv(file_path)

    def load(
        self,
        device_id: str,
        start: datetime = None,
        end: datetime = None,
    ) -> pd.DataFrame:
        """Load features for a device.

        Args:
            device_id: Device identifier.
            start: Optional start datetime to filter features.
            end: Optional end datetime to filter features.

        Returns:
            DataFrame with timestamp index and feature columns.
            Returns empty DataFrame if no file exists.
        """
        file_path = self._get_file_path(device_id)

        if not os.path.exists(file_path):
            return pd.DataFrame()

        df = pd.read_csv(file_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()

        if start is not None:
            df = df[df.index >= pd.to_datetime(start)]
        if end is not None:
            df = df[df.index <= pd.to_datetime(end)]

        return df

    def get_latest(self, device_id: str) -> dict:
        """Get the latest feature record for a device.

        Args:
            device_id: Device identifier.

        Returns:
            Dictionary of the latest feature record, or empty dict if none.
        """
        df = self.load(device_id)

        if df.empty:
            return {}

        latest_row = df.iloc[-1]
        result = {"timestamp": df.index[-1].isoformat()}
        result.update(latest_row.to_dict())
        return result

    def load_all_devices(
        self, device_ids: list[str], start: datetime = None, end: datetime = None
    ) -> pd.DataFrame:
        """Load features for multiple devices.

        Args:
            device_ids: List of device identifiers.
            start: Optional start datetime.
            end: Optional end datetime.

        Returns:
            DataFrame with device_id column and timestamp index.
        """
        dfs = []
        for device_id in device_ids:
            df = self.load(device_id, start, end)
            if not df.empty:
                df["device_id"] = device_id
                dfs.append(df)

        if not dfs:
            return pd.DataFrame()

        return pd.concat(dfs)

    def exists(self, device_id: str) -> bool:
        """Check if feature data exists for a device.

        Args:
            device_id: Device identifier.

        Returns:
            True if feature file exists, False otherwise.
        """
        return os.path.exists(self._get_file_path(device_id))

    def delete(self, device_id: str) -> None:
        """Delete feature data for a device.

        Args:
            device_id: Device identifier.
        """
        file_path = self._get_file_path(device_id)
        if os.path.exists(file_path):
            os.remove(file_path)

    def list_devices(self) -> list[str]:
        """List all devices with stored features.

        Returns:
            List of device IDs that have feature files.
        """
        if not os.path.exists(self.store_dir):
            return []

        files = [
            f for f in os.listdir(self.store_dir) if f.startswith("features_") and f.endswith(".csv")
        ]
        return [f.replace("features_", "").replace(".csv", "") for f in files]