"""维修工单数据适配器

从维修工单CSV读取数据，提供标准化的DataFrame访问方法。
"""

from datetime import datetime
from typing import Optional

import pandas as pd

from .base_adapter import BaseAdapter


class WorkOrderAdapter(BaseAdapter):
    """Adapter for loading and querying maintenance work order data.

    Provides standardized DataFrame access with filtering and
    device-specific queries for repair history analysis.
    """

    # Standard column names
    COLUMNS = [
        "order_id",
        "device_id",
        "order_type",
        "created_at",
        "completed_at",
        "result",
        "technician",
        "description",
    ]

    VALID_ORDER_TYPES = {"preventive", "corrective", "inspection"}
    VALID_RESULTS = {"success", "failure", "pending"}

    def __init__(self):
        """Initialize the adapter with empty internal state."""
        self._orders_df: Optional[pd.DataFrame] = None

    def load(self, path: str, device_ids: list[str] = None) -> pd.DataFrame:
        """Load work orders from CSV file.

        Args:
            path: Path to the work orders CSV file.
            device_ids: Optional list of device IDs to filter.

        Returns:
            Standardized DataFrame with columns:
            order_id, device_id, order_type, created_at, completed_at,
            result, technician, description
        """
        raw_df = pd.read_csv(path)

        # Rename columns to standard names (department -> not needed for work orders)
        df = raw_df.rename(
            columns={
                "order_id": "order_id",
                "device_id": "device_id",
                "order_type": "order_type",
                "created_at": "created_at",
                "completed_at": "completed_at",
                "result": "result",
                "technician": "technician",
                "description": "description",
            }
        )

        # Parse datetime columns
        df["created_at"] = pd.to_datetime(df["created_at"])
        # completed_at may be empty string
        df["completed_at"] = pd.to_datetime(df["completed_at"], errors="coerce")

        # Filter by device_ids if provided
        if device_ids is not None:
            df = df[df["device_id"].isin(device_ids)].copy()

        self._orders_df = df
        return df

    def load_orders(self, path: str, device_ids: list[str] = None) -> pd.DataFrame:
        """Load work orders from CSV file.

        Alias for load().

        Args:
            path: Path to the work orders CSV file.
            device_ids: Optional list of device IDs to filter.

        Returns:
            Standardized DataFrame.
        """
        return self.load(path, device_ids)

    def get_device_orders(self, device_id: str) -> pd.DataFrame:
        """Get all work orders for a specific device.

        Args:
            device_id: The device identifier (e.g., 'CT-001').

        Returns:
            DataFrame of all work orders for the device.

        Raises:
            ValueError: If work orders not loaded.
        """
        if self._orders_df is None:
            raise ValueError("Work orders not loaded. Call load() first.")

        return self._orders_df[self._orders_df["device_id"] == device_id].copy()

    def get_last_maintenance(self, device_id: str) -> dict:
        """Get the most recent completed maintenance record for a device.

        Args:
            device_id: The device identifier.

        Returns:
            Dictionary of the last completed maintenance order.
            Returns empty dict if no completed maintenance found.

        Raises:
            ValueError: If work orders not loaded.
        """
        if self._orders_df is None:
            raise ValueError("Work orders not loaded. Call load() first.")

        # Filter by device and completed orders (result = success or failure)
        device_orders = self._orders_df[
            (self._orders_df["device_id"] == device_id)
            & (self._orders_df["result"].isin(["success", "failure"]))
            & (self._orders_df["completed_at"].notna())
        ]

        if device_orders.empty:
            return {}

        # Sort by completed_at descending and get the first
        last_order = device_orders.sort_values(
            "completed_at", ascending=False
        ).iloc[0]

        return last_order.to_dict()

    def get_open_orders(self, device_id: str) -> list[dict]:
        """Get all pending (open) work orders for a device.

        Args:
            device_id: The device identifier.

        Returns:
            List of dictionaries representing open work orders.

        Raises:
            ValueError: If work orders not loaded.
        """
        if self._orders_df is None:
            raise ValueError("Work orders not loaded. Call load() first.")

        # Filter by device and pending status
        open_orders = self._orders_df[
            (self._orders_df["device_id"] == device_id)
            & (self._orders_df["result"] == "pending")
        ]

        return open_orders.to_dict(orient="records")

    def get_failure_count(self, device_id: str, days: int = 90) -> int:
        """Count the number of failure work orders for a device in recent days.

        Args:
            device_id: The device identifier.
            days: Number of days to look back. Defaults to 90.

        Returns:
            Count of failure orders within the specified period.

        Raises:
            ValueError: If work orders not loaded.
        """
        if self._orders_df is None:
            raise ValueError("Work orders not loaded. Call load() first.")

        # Calculate cutoff date
        cutoff_date = datetime.now() - pd.Timedelta(days=days)

        # Filter by device, failure result, and within time range
        failure_orders = self._orders_df[
            (self._orders_df["device_id"] == device_id)
            & (self._orders_df["result"] == "failure")
            & (self._orders_df["created_at"] >= cutoff_date)
        ]

        return len(failure_orders)

    def get_order_statistics(self, device_id: str) -> dict:
        """Get overall order statistics for a device.

        Args:
            device_id: The device identifier.

        Returns:
            Dictionary with counts of total, completed, pending, and failed orders.

        Raises:
            ValueError: If work orders not loaded.
        """
        if self._orders_df is None:
            raise ValueError("Work orders not loaded. Call load() first.")

        device_orders = self._orders_df[self._orders_df["device_id"] == device_id]

        total = len(device_orders)
        completed = len(device_orders[device_orders["result"].isin(["success", "failure"])])
        pending = len(device_orders[device_orders["result"] == "pending"])
        failed = len(device_orders[device_orders["result"] == "failure"])

        return {
            "total": total,
            "completed": completed,
            "pending": pending,
            "failed": failed,
        }
