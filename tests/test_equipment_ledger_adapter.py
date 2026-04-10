"""Unit tests for EquipmentLedgerAdapter."""

import os
import tempfile
from datetime import date, datetime

import pandas as pd
import pytest

from src.adapters.equipment_ledger_adapter import EquipmentLedgerAdapter


# Path to sample data
SAMPLE_DATA_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "equipment_sample",
    "equipment_ledger.csv",
)


class TestLoadLedger:
    """Tests for load_ledger() method."""

    def test_load_ledger_returns_dataframe(self):
        """Test that load_ledger returns a DataFrame."""
        adapter = EquipmentLedgerAdapter()
        df = adapter.load_ledger(SAMPLE_DATA_PATH)
        assert isinstance(df, pd.DataFrame)

    def test_load_ledger_has_correct_columns(self):
        """Test that returned DataFrame has standard column names."""
        adapter = EquipmentLedgerAdapter()
        df = adapter.load_ledger(SAMPLE_DATA_PATH)
        expected_cols = [
            "device_id",
            "device_type",
            "model",
            "dept",
            "purchase_date",
            "design_life_days",
            "maintenance_cycle_days",
            "status",
        ]
        assert list(df.columns) == expected_cols

    def test_load_ledger_has_20_devices(self):
        """Test that all 20 devices are loaded."""
        adapter = EquipmentLedgerAdapter()
        df = adapter.load_ledger(SAMPLE_DATA_PATH)
        assert len(df) == 20

    def test_load_ledger_design_life_converted_to_days(self):
        """Test that design_life_years is converted to days."""
        adapter = EquipmentLedgerAdapter()
        df = adapter.load_ledger(SAMPLE_DATA_PATH)
        # design_life_years * 365 should equal design_life_days
        for _, row in df.iterrows():
            expected_days = row["design_life_days"]
            assert expected_days % 365 == 0  # Should be exact multiple of 365

    def test_load_ledger_purchase_date_is_date_type(self):
        """Test that purchase_date is parsed as date."""
        adapter = EquipmentLedgerAdapter()
        df = adapter.load_ledger(SAMPLE_DATA_PATH)
        assert all(isinstance(d, date) for d in df["purchase_date"])


class TestGetDevice:
    """Tests for get_device() method."""

    def test_get_device_returns_dict(self):
        """Test that get_device returns a dictionary."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        device = adapter.get_device("CT-001")
        assert isinstance(device, dict)

    def test_get_device_contains_all_fields(self):
        """Test that returned dict has all standard fields."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        device = adapter.get_device("CT-001")
        expected_keys = {
            "device_id",
            "device_type",
            "model",
            "dept",
            "purchase_date",
            "design_life_days",
            "maintenance_cycle_days",
            "status",
        }
        assert set(device.keys()) == expected_keys

    def test_get_device_correct_device_id(self):
        """Test that correct device data is returned for given ID."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        device = adapter.get_device("CT-001")
        assert device["device_id"] == "CT-001"
        assert device["device_type"] == "CT"

    def test_get_device_raises_for_unknown_id(self):
        """Test that ValueError is raised for unknown device ID."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        with pytest.raises(ValueError, match="Device not found"):
            adapter.get_device("UNKNOWN-999")

    def test_get_device_raises_when_not_loaded(self):
        """Test that ValueError is raised when ledger not loaded."""
        adapter = EquipmentLedgerAdapter()
        with pytest.raises(ValueError, match="Ledger not loaded"):
            adapter.get_device("CT-001")


class TestFilterByType:
    """Tests for filter_by_type() method."""

    def test_filter_by_type_returns_dataframe(self):
        """Test that filter_by_type returns a DataFrame."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_type("CT")
        assert isinstance(df, pd.DataFrame)

    def test_filter_by_type_ct_returns_3_devices(self):
        """Test that CT filter returns 3 devices."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_type("CT")
        assert len(df) == 3
        assert all(dt == "CT" for dt in df["device_type"])

    def test_filter_by_type_ultrasound_returns_4_devices(self):
        """Test that 超声 filter returns 4 devices."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_type("超声")
        assert len(df) == 4
        assert all(dt == "超声" for dt in df["device_type"])

    def test_filter_by_type_returns_empty_for_unknown_type(self):
        """Test that unknown type returns empty DataFrame."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_type("UNKNOWN")
        assert len(df) == 0


class TestFilterByStatus:
    """Tests for filter_by_status() method."""

    def test_filter_by_status_returns_dataframe(self):
        """Test that filter_by_status returns a DataFrame."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_status("running")
        assert isinstance(df, pd.DataFrame)

    def test_filter_by_status_all_are_running(self):
        """Test that running filter only returns running devices."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        df = adapter.filter_by_status("running")
        assert all(s == "running" for s in df["status"])

    def test_filter_by_status_raises_for_invalid_status(self):
        """Test that ValueError is raised for invalid status."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        with pytest.raises(ValueError, match="Invalid status"):
            adapter.filter_by_status("invalid_status")


class TestIsOverdueMaintenance:
    """Tests for is_overdue_maintenance() method."""

    def test_is_overdue_maintenance_returns_bool(self):
        """Test that method returns a boolean."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        result = adapter.is_overdue_maintenance("CT-001", date(2026, 4, 10))
        assert isinstance(result, bool)

    def test_is_overdue_maintenance_ct_001_status(self):
        """Test CT-001 overdue status at 2026-04-10.

        CT-001: purchase_date=2021-01-31, maintenance_cycle_days=90.
        Days elapsed from 2021-01-31 to 2026-04-10 = ~1925 days.
        1925 > 90, so should be overdue.
        """
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        result = adapter.is_overdue_maintenance("CT-001", date(2026, 4, 10))
        assert result is True

    def test_is_overdue_maintenance_ct_003_not_overdue(self):
        """Test CT-003 is not overdue at 2026-04-10.

        CT-003: purchase_date=2023-09-01, maintenance_cycle_days=365.
        Days elapsed from 2023-09-01 to 2026-04-10 = ~952 days.
        952 > 365, so should be overdue (this is a sanity check).
        Actually 952 > 365, so it IS overdue.
        Let me pick a device that shouldn't be overdue.

        Looking at the data: all devices purchased 2018-2023.
        With maintenance_cycle of 90/180/365 days, most will be overdue by 2026.
        This test will check the logic works correctly.
        """
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        # Use purchase_date + 30 days with 365 day cycle
        result = adapter.is_overdue_maintenance("CT-003", date(2023, 10, 1))
        # 2023-09-01 to 2023-10-01 = 30 days, 30 < 365, so NOT overdue
        assert result is False

    def test_is_overdue_maintenance_unknown_device_raises(self):
        """Test that unknown device raises ValueError."""
        adapter = EquipmentLedgerAdapter()
        adapter.load_ledger(SAMPLE_DATA_PATH)
        with pytest.raises(ValueError, match="Device not found"):
            adapter.is_overdue_maintenance("UNKNOWN-999", date(2026, 4, 10))

    def test_is_overdue_maintenance_not_loaded_raises(self):
        """Test that ValueError is raised when ledger not loaded."""
        adapter = EquipmentLedgerAdapter()
        with pytest.raises(ValueError, match="Ledger not loaded"):
            adapter.is_overdue_maintenance("CT-001", date(2026, 4, 10))
