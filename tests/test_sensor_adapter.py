"""Unit tests for SensorAdapter."""

import os
import tempfile
from datetime import datetime

import pandas as pd
import pytest

from src.adapters.sensor_adapter import SensorAdapter


SENSOR_DIR = "data/sensor_sample"


class TestSensorAdapter:
    """Tests for SensorAdapter class."""

    def test_load_timeseries_all_devices(self):
        """Test loading all device timeseries."""
        adapter = SensorAdapter(SENSOR_DIR)
        df = adapter.load_timeseries(SENSOR_DIR)

        assert not df.empty
        assert isinstance(df.index, pd.DatetimeIndex)
        # Should have columns for each device
        assert len(df.columns) > 0

    def test_load_timeseries_filter_by_device_ids(self):
        """Test loading timeseries filtered by device IDs."""
        adapter = SensorAdapter(SENSOR_DIR)
        df = adapter.load_timeseries(SENSOR_DIR, device_ids=["CT-001", "CT-002"])

        cols = list(df.columns)
        assert any("CT-001" in c for c in cols)
        assert any("CT-002" in c for c in cols)

    def test_load_device_single_device(self):
        """Test loading data for a single device."""
        adapter = SensorAdapter(SENSOR_DIR)
        df = adapter.load_device("CT-001", SENSOR_DIR)

        assert not df.empty
        assert isinstance(df.index, pd.DatetimeIndex)
        assert "temperature" in df.columns
        assert "pressure" in df.columns
        assert "power_draw" in df.columns
        assert "vibration" in df.columns

    def test_load_device_with_time_range(self):
        """Test loading device data within a time range."""
        adapter = SensorAdapter(SENSOR_DIR)
        start = datetime(2026, 3, 10)
        end = datetime(2026, 3, 15)
        df = adapter.load_device("CT-001", SENSOR_DIR, start=start, end=end)

        assert not df.empty
        assert df.index.min() >= pd.to_datetime(start)
        assert df.index.max() <= pd.to_datetime(end)

    def test_load_device_not_found(self):
        """Test that FileNotFoundError is raised for missing device."""
        adapter = SensorAdapter(SENSOR_DIR)
        with pytest.raises(FileNotFoundError):
            adapter.load_device("NONEXISTENT-001", SENSOR_DIR)

    def test_get_latest_reading(self):
        """Test getting latest reading for a device."""
        adapter = SensorAdapter(SENSOR_DIR)
        reading = adapter.get_latest_reading("CT-001", SENSOR_DIR)

        assert reading["device_id"] == "CT-001"
        assert "timestamp" in reading
        assert "temperature" in reading
        assert "pressure" in reading
        assert "power_draw" in reading
        assert "vibration" in reading
        assert isinstance(reading["temperature"], float)

    def test_get_statistics(self):
        """Test calculating statistics for a sensor."""
        adapter = SensorAdapter(SENSOR_DIR)
        stats = adapter.get_statistics("CT-001", "temperature", SENSOR_DIR, window_hours=24)

        assert "mean" in stats
        assert "std" in stats
        assert "min" in stats
        assert "max" in stats
        assert "median" in stats
        assert "count" in stats
        assert stats["count"] > 0
        assert stats["mean"] is not None

    def test_get_statistics_power_draw(self):
        """Test calculating statistics for power_draw sensor."""
        adapter = SensorAdapter(SENSOR_DIR)
        stats = adapter.get_statistics("CT-001", "power_draw", SENSOR_DIR, window_hours=24)

        assert stats["mean"] is not None
        assert stats["mean"] > 0  # power_draw should be positive

    def test_get_statistics_invalid_column(self):
        """Test that invalid sensor column raises ValueError."""
        adapter = SensorAdapter(SENSOR_DIR)
        with pytest.raises(ValueError):
            adapter.get_statistics("CT-001", "invalid_column", SENSOR_DIR)

    def test_timeseries_has_valid_values(self):
        """Test that loaded timeseries data is in reasonable range."""
        adapter = SensorAdapter(SENSOR_DIR)
        df = adapter.load_device("CT-001", SENSOR_DIR)

        # CT equipment temperature should be in realistic range (20-60 C)
        assert df["temperature"].min() > 0
        assert df["temperature"].max() < 100

        # power_draw should be positive
        assert df["power_draw"].min() > 0

        # vibration should be within reasonable range (-5 to 10 for this simulation)
        assert df["vibration"].min() > -5
        assert df["vibration"].max() < 15

    def test_timeseries_time_order(self):
        """Test that timeseries data is sorted by time."""
        adapter = SensorAdapter(SENSOR_DIR)
        df = adapter.load_device("CT-001", SENSOR_DIR)

        timestamps = df.index.to_pydatetime()
        for i in range(1, len(timestamps)):
            assert timestamps[i] >= timestamps[i - 1]
