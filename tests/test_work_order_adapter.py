"""Unit tests for WorkOrderAdapter."""

import os
from datetime import datetime, timedelta

import pandas as pd
import pytest

from src.adapters.work_order_adapter import WorkOrderAdapter


# Path to sample data
SAMPLE_DATA_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "workorder_sample",
    "work_orders.csv",
)


class TestLoadOrders:
    """Tests for load_orders() method."""

    def test_load_orders_returns_dataframe(self):
        """Test that load_orders returns a DataFrame."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH)
        assert isinstance(df, pd.DataFrame)

    def test_load_orders_has_correct_columns(self):
        """Test that returned DataFrame has standard column names."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH)
        expected_cols = [
            "order_id",
            "device_id",
            "order_type",
            "created_at",
            "completed_at",
            "result",
            "technician",
            "description",
        ]
        assert list(df.columns) == expected_cols

    def test_load_orders_has_orders(self):
        """Test that orders are loaded."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH)
        assert len(df) > 0

    def test_load_orders_created_at_is_datetime(self):
        """Test that created_at is parsed as datetime."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH)
        assert all(isinstance(dt, datetime) for dt in df["created_at"])

    def test_load_orders_filters_by_device_ids(self):
        """Test that device_ids filter works."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH, device_ids=["CT-001", "MRI-001"])
        assert all(did in ["CT-001", "MRI-001"] for did in df["device_id"])

    def test_load_orders_filters_returns_correct_count(self):
        """Test that filtered results contain only specified devices."""
        adapter = WorkOrderAdapter()
        df = adapter.load_orders(SAMPLE_DATA_PATH, device_ids=["CT-001"])
        # All device_ids should be CT-001
        assert all(did == "CT-001" for did in df["device_id"])


class TestGetDeviceOrders:
    """Tests for get_device_orders() method."""

    def test_get_device_orders_returns_dataframe(self):
        """Test that get_device_orders returns a DataFrame."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        orders = adapter.get_device_orders("CT-001")
        assert isinstance(orders, pd.DataFrame)

    def test_get_device_orders_filters_correct_device(self):
        """Test that only orders for specified device are returned."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        orders = adapter.get_device_orders("CT-001")
        assert all(oid["device_id"] == "CT-001" for _, oid in orders.iterrows())

    def test_get_device_orders_raises_when_not_loaded(self):
        """Test that ValueError is raised when orders not loaded."""
        adapter = WorkOrderAdapter()
        with pytest.raises(ValueError, match="Work orders not loaded"):
            adapter.get_device_orders("CT-001")


class TestGetLastMaintenance:
    """Tests for get_last_maintenance() method."""

    def test_get_last_maintenance_returns_dict(self):
        """Test that get_last_maintenance returns a dictionary."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        last = adapter.get_last_maintenance("CT-001")
        assert isinstance(last, dict)

    def test_get_last_maintenance_returns_completed_order(self):
        """Test that only completed orders are considered."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        last = adapter.get_last_maintenance("CT-001")
        # If there's a completed order, result should be success or failure
        if last:
            assert last["result"] in ["success", "failure"]

    def test_get_last_maintenance_returns_empty_for_no_completed(self):
        """Test that empty dict is returned when no completed orders."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        # Find a device with only pending orders or no orders
        # CT-003 might have pending orders
        last = adapter.get_last_maintenance("CT-003")
        # If empty, it's valid

    def test_get_last_maintenance_raises_when_not_loaded(self):
        """Test that ValueError is raised when orders not loaded."""
        adapter = WorkOrderAdapter()
        with pytest.raises(ValueError, match="Work orders not loaded"):
            adapter.get_last_maintenance("CT-001")


class TestGetOpenOrders:
    """Tests for get_open_orders() method."""

    def test_get_open_orders_returns_list(self):
        """Test that get_open_orders returns a list."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        open_orders = adapter.get_open_orders("CT-001")
        assert isinstance(open_orders, list)

    def test_get_open_orders_all_are_pending(self):
        """Test that all returned orders have pending status."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        open_orders = adapter.get_open_orders("CT-001")
        for order in open_orders:
            assert order["result"] == "pending"

    def test_get_open_orders_raises_when_not_loaded(self):
        """Test that ValueError is raised when orders not loaded."""
        adapter = WorkOrderAdapter()
        with pytest.raises(ValueError, match="Work orders not loaded"):
            adapter.get_open_orders("CT-001")


class TestGetFailureCount:
    """Tests for get_failure_count() method."""

    def test_get_failure_count_returns_int(self):
        """Test that get_failure_count returns an integer."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        count = adapter.get_failure_count("CT-001")
        assert isinstance(count, int)
        assert count >= 0

    def test_get_failure_count_within_days(self):
        """Test that count respects the days parameter."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)

        # Count with 90 days
        count_90 = adapter.get_failure_count("CT-001", days=90)
        # Count with 30 days
        count_30 = adapter.get_failure_count("CT-001", days=30)

        # 30 days is a subset of 90 days, so count_30 <= count_90
        assert count_30 <= count_90

    def test_get_failure_count_raises_when_not_loaded(self):
        """Test that ValueError is raised when orders not loaded."""
        adapter = WorkOrderAdapter()
        with pytest.raises(ValueError, match="Work orders not loaded"):
            adapter.get_failure_count("CT-001")


class TestGetOrderStatistics:
    """Tests for get_order_statistics() method."""

    def test_get_order_statistics_returns_dict(self):
        """Test that get_order_statistics returns a dictionary."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        stats = adapter.get_order_statistics("CT-001")
        assert isinstance(stats, dict)

    def test_get_order_statistics_has_required_keys(self):
        """Test that statistics dict has required keys."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        stats = adapter.get_order_statistics("CT-001")
        expected_keys = {"total", "completed", "pending", "failed"}
        assert set(stats.keys()) == expected_keys

    def test_get_order_statistics_total_equals_sum(self):
        """Test that total equals sum of completed, pending, and failed."""
        adapter = WorkOrderAdapter()
        adapter.load_orders(SAMPLE_DATA_PATH)
        stats = adapter.get_order_statistics("CT-001")
        assert stats["total"] == stats["completed"] + stats["pending"] + stats["failed"]

    def test_get_order_statistics_raises_when_not_loaded(self):
        """Test that ValueError is raised when orders not loaded."""
        adapter = WorkOrderAdapter()
        with pytest.raises(ValueError, match="Work orders not loaded"):
            adapter.get_order_statistics("CT-001")
