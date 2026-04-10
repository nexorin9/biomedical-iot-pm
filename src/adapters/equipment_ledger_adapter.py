"""Equipment ledger data adapter.

Reads equipment ledger CSV and provides standardized access methods.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from .base_adapter import BaseAdapter


class EquipmentLedgerAdapter(BaseAdapter):
    """Adapter for loading and querying equipment ledger data.

    Provides standardized DataFrame access with filtering and
    device-specific queries.
    """

    # Standard column names returned by load_ledger
    COLUMNS = [
        "device_id",
        "device_type",
        "model",
        "dept",
        "purchase_date",
        "design_life_days",
        "maintenance_cycle_days",
        "status",
    ]

    VALID_STATUSES = {"running", "maintenance", "idle"}

    def __init__(self):
        """Initialize the adapter with empty internal state."""
        self._ledger_df: Optional[pd.DataFrame] = None

    def load(self, path: str) -> pd.DataFrame:
        """Load equipment ledger from CSV file.

        Args:
            path: Path to the equipment ledger CSV file.

        Returns:
            Standardized DataFrame with columns:
            device_id, device_type, model, dept, purchase_date,
            design_life_days, maintenance_cycle_days, status
        """
        raw_df = pd.read_csv(path)

        # Rename columns to standard names
        df = raw_df.rename(
            columns={
                "device_id": "device_id",
                "device_type": "device_type",
                "model": "model",
                "department": "dept",
                "purchase_date": "purchase_date",
                "design_life_years": "design_life_days",
                "maintenance_cycle_days": "maintenance_cycle_days",
                "status": "status",
            }
        )

        # Convert design_life_years to days
        df["design_life_days"] = df["design_life_days"] * 365

        # Parse purchase_date
        df["purchase_date"] = pd.to_datetime(df["purchase_date"]).dt.date

        self._ledger_df = df
        return df

    def load_ledger(self, path: str) -> pd.DataFrame:
        """Load equipment ledger from CSV file.

        Alias for load().

        Args:
            path: Path to the equipment ledger CSV file.

        Returns:
            Standardized DataFrame.
        """
        return self.load(path)

    def get_device(self, device_id: str) -> dict:
        """Get single device information by device ID.

        Args:
            device_id: The device identifier (e.g., 'CT-001').

        Returns:
            Dictionary of device information.

        Raises:
            ValueError: If device_id not found.
        """
        if self._ledger_df is None:
            raise ValueError("Ledger not loaded. Call load() first.")

        row = self._ledger_df[self._ledger_df["device_id"] == device_id]
        if row.empty:
            raise ValueError(f"Device not found: {device_id}")

        return row.iloc[0].to_dict()

    def filter_by_type(self, device_type: str) -> pd.DataFrame:
        """Filter devices by type.

        Args:
            device_type: Device type to filter (e.g., 'CT', 'MRI', '超声').

        Returns:
            DataFrame of matching devices.
        """
        if self._ledger_df is None:
            raise ValueError("Ledger not loaded. Call load() first.")

        return self._ledger_df[self._ledger_df["device_type"] == device_type].copy()

    def filter_by_status(self, status: str) -> pd.DataFrame:
        """Filter devices by status.

        Args:
            status: Status to filter ('running', 'maintenance', 'idle').

        Returns:
            DataFrame of matching devices.

        Raises:
            ValueError: If status is not valid.
        """
        if self._ledger_df is None:
            raise ValueError("Ledger not loaded. Call load() first.")

        if status not in self.VALID_STATUSES:
            raise ValueError(
                f"Invalid status: {status}. Must be one of {self.VALID_STATUSES}"
            )

        return self._ledger_df[self._ledger_df["status"] == status].copy()

    def is_overdue_maintenance(
        self, device_id: str, current_date: Optional[date] = None
    ) -> bool:
        """Check if a device is overdue for maintenance.

        A device is overdue if the time since purchase_date (used as the
        reference/maintenance start date) exceeds the maintenance_cycle_days.

        Args:
            device_id: The device identifier.
            current_date: Reference date for checking. Defaults to today.

        Returns:
            True if overdue, False otherwise.

        Raises:
            ValueError: If device_id not found.
        """
        if self._ledger_df is None:
            raise ValueError("Ledger not loaded. Call load() first.")

        device = self.get_device(device_id)

        if current_date is None:
            current_date = datetime.now().date()

        purchase_date = device["purchase_date"]
        if isinstance(purchase_date, str):
            purchase_date = datetime.strptime(purchase_date, "%Y-%m-%d").date()

        days_elapsed = (current_date - purchase_date).days
        maintenance_cycle = device["maintenance_cycle_days"]

        # Overdue if elapsed days exceed the maintenance cycle
        return days_elapsed > maintenance_cycle
