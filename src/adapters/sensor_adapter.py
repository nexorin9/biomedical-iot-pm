"""Sensor timeseries data adapter."""

import os
from datetime import datetime
from typing import Optional

import pandas as pd

from .base_adapter import BaseAdapter


class SensorAdapter(BaseAdapter):
    """Adapter for loading and processing sensor timeseries data from CSV files.

    Supports loading from a directory of per-device CSV files, with filtering
    by device ID list and time range.
    """

    def __init__(self, sensor_dir: str):
        """Initialize the sensor adapter.

        Args:
            sensor_dir: Path to directory containing sensor_*.csv files.
        """
        self.sensor_dir = sensor_dir

    def load(self, path: str, device_ids: Optional[list[str]] = None) -> pd.DataFrame:
        """Load and return data (alias for load_timeseries).

        Args:
            path: Path to sensor CSV directory.
            device_ids: Optional list of device IDs to filter.

        Returns:
            DataFrame with timestamp index and device sensor columns.
        """
        return self.load_timeseries(path, device_ids)

    def load_timeseries(
        self, path: str, device_ids: Optional[list[str]] = None
    ) -> pd.DataFrame:
        """Load sensor timeseries from CSV directory.

        Reads all sensor_*.csv files from the directory and merges them into
        a single DataFrame with timestamp as index and device_id as columns.

        Args:
            path: Path to sensor CSV directory.
            device_ids: Optional list of device IDs to filter.

        Returns:
            DataFrame with timestamp index, columns for each device's
            temperature, pressure, power_draw, vibration.
        """
        if not os.path.isdir(path):
            raise FileNotFoundError(f"Sensor directory not found: {path}")

        # Find all sensor CSV files
        all_files = [
            f for f in os.listdir(path) if f.startswith("sensor_") and f.endswith(".csv")
        ]

        dfs = []
        for f in all_files:
            file_path = os.path.join(path, f)
            df = pd.read_csv(file_path)
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            device_id = df["device_id"].iloc[0]

            if device_ids is None or device_id in device_ids:
                dfs.append(df[["timestamp", "device_id", "temperature", "pressure", "power_draw", "vibration"]])

        if not dfs:
            return pd.DataFrame(
                columns=["timestamp", "device_id", "temperature", "pressure", "power_draw", "vibration"]
            )

        # Merge all devices into a wide-format DataFrame
        result_frames = []
        for df in dfs:
            dev_id = df["device_id"].iloc[0]
            wide = df.pivot(index="timestamp", columns="device_id", values=["temperature", "pressure", "power_draw", "vibration"])
            wide.columns = [f"{col[0]}_{col[1]}" for col in wide.columns]
            result_frames.append(wide)

        if not result_frames:
            return pd.DataFrame()

        merged = pd.concat(result_frames, axis=1)
        merged = merged.sort_index()

        # Filter by device_ids if specified
        if device_ids:
            cols_to_keep = []
            for dev_id in device_ids:
                for col in merged.columns:
                    if col.endswith(f"_{dev_id}"):
                        cols_to_keep.append(col)
            merged = merged[[c for c in cols_to_keep if c in merged.columns]]

        return merged

    def load_device(
        self,
        device_id: str,
        sensor_dir: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> pd.DataFrame:
        """Load sensor data for a single device within a time range.

        Args:
            device_id: Device ID to load.
            sensor_dir: Path to sensor CSV directory.
            start: Optional start datetime.
            end: Optional end datetime.

        Returns:
            DataFrame with timestamp index and sensor columns.
        """
        file_path = os.path.join(sensor_dir, f"sensor_{device_id}.csv")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Sensor file not found: {file_path}")

        df = pd.read_csv(file_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()

        if start is not None:
            df = df[df.index >= pd.to_datetime(start)]
        if end is not None:
            df = df[df.index <= pd.to_datetime(end)]

        return df[["temperature", "pressure", "power_draw", "vibration"]]

    def get_latest_reading(self, device_id: str, sensor_dir: Optional[str] = None) -> dict:
        """Get the latest sensor reading for a device.

        Args:
            device_id: Device ID.
            sensor_dir: Path to sensor CSV directory (uses self.sensor_dir if None).

        Returns:
            Dictionary with latest sensor values and timestamp.
        """
        if sensor_dir is None:
            sensor_dir = self.sensor_dir

        file_path = os.path.join(sensor_dir, f"sensor_{device_id}.csv")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Sensor file not found: {file_path}")

        df = pd.read_csv(file_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        latest = df.sort_values("timestamp").iloc[-1]

        return {
            "device_id": device_id,
            "timestamp": latest["timestamp"].isoformat(),
            "temperature": float(latest["temperature"]),
            "pressure": float(latest["pressure"]),
            "power_draw": float(latest["power_draw"]),
            "vibration": float(latest["vibration"]),
        }

    def get_statistics(
        self,
        device_id: str,
        sensor_col: str,
        sensor_dir: Optional[str] = None,
        window_hours: int = 24,
    ) -> dict:
        """Calculate statistics for a sensor within a time window.

        Args:
            device_id: Device ID.
            sensor_col: Sensor column name (temperature/pressure/power_draw/vibration).
            sensor_dir: Path to sensor CSV directory.
            window_hours: Time window in hours (default 24).

        Returns:
            Dictionary with mean, std, min, max, median, count.
        """
        if sensor_dir is None:
            sensor_dir = self.sensor_dir

        if sensor_col not in ["temperature", "pressure", "power_draw", "vibration"]:
            raise ValueError(f"Invalid sensor column: {sensor_col}")

        file_path = os.path.join(sensor_dir, f"sensor_{device_id}.csv")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Sensor file not found: {file_path}")

        df = pd.read_csv(file_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()

        # Use last window_hours of data
        cutoff = df.index.max() - pd.Timedelta(hours=window_hours)
        window_df = df[df.index >= cutoff]

        if sensor_col not in window_df.columns:
            raise ValueError(f"Sensor column {sensor_col} not found in data")

        series = window_df[sensor_col].dropna()
        if series.empty:
            return {"mean": None, "std": None, "min": None, "max": None, "median": None, "count": 0}

        return {
            "mean": float(series.mean()),
            "std": float(series.std()),
            "min": float(series.min()),
            "max": float(series.max()),
            "median": float(series.median()),
            "count": int(series.count()),
        }
