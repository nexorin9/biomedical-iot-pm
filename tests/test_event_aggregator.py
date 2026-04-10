"""Unit tests for EventAggregator."""

import pandas as pd
import pytest

from src.detection.event_aggregator import EventAggregator


class TestEventAggregator:
    """Test suite for EventAggregator."""

    @pytest.fixture
    def aggregator(self):
        """Create an EventAggregator instance."""
        return EventAggregator(gap_hours=6)

    def test_aggregate_empty_list(self, aggregator):
        """Test aggregation with empty event list."""
        result = aggregator.aggregate([])
        assert result == []

    def test_aggregate_single_event(self, aggregator):
        """Test aggregation with a single event."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            }
        ]
        result = aggregator.aggregate(events)
        assert len(result) == 1
        assert result[0]["device_id"] == "CT-001"
        assert result[0]["sensor_col"] == "temperature"
        assert result[0]["event_count"] == 1
        assert result[0]["severity"] == "warning"

    def test_aggregate_multiple_events_same_group(self, aggregator):
        """Test aggregation of multiple events within gap."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 12:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.4,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 14:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.6,
            },
        ]
        result = aggregator.aggregate(events)
        # All events within 6 hours should merge
        assert len(result) == 1
        assert result[0]["event_count"] == 3
        assert result[0]["max_excess_ratio"] == 0.6
        assert result[0]["severity"] == "critical"

    def test_aggregate_events_exceed_gap(self, aggregator):
        """Test that events beyond gap are not merged."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 20:00:00"),  # 10 hours later
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.4,
            },
        ]
        result = aggregator.aggregate(events)
        # Should create two separate alerts
        assert len(result) == 2

    def test_aggregate_different_devices_not_merged(self, aggregator):
        """Test that events from different devices are not merged."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 10:30:00"),
                "device_id": "MRI-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.4,
            },
        ]
        result = aggregator.aggregate(events)
        assert len(result) == 2

    def test_aggregate_different_sensors_not_merged(self, aggregator):
        """Test that events from different sensors are not merged."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 10:30:00"),
                "device_id": "CT-001",
                "sensor_col": "pressure",
                "excess_ratio": 0.4,
            },
        ]
        result = aggregator.aggregate(events)
        assert len(result) == 2

    def test_aggregate_mixed_event_types(self, aggregator):
        """Test aggregation with mixed event types (threshold, CUSUM, PELT)."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
                # Threshold event
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 11:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "cumulative_sum": 5.5,
                "direction": "rising",
                # CUSUM event
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 12:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "segment_start": 100,
                "segment_end": 200,
                # PELT event
            },
        ]
        result = aggregator.aggregate(events)
        assert len(result) == 1
        assert result[0]["event_count"] == 3
        assert "threshold" in result[0]["event_types"]
        assert "cusum" in result[0]["event_types"]
        assert "pelt" in result[0]["event_types"]

    def test_severity_critical(self, aggregator):
        """Test critical severity for high excess_ratio."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.6,  # > 0.5
            },
        ]
        result = aggregator.aggregate(events)
        assert result[0]["severity"] == "critical"

    def test_severity_warning(self, aggregator):
        """Test warning severity for medium excess_ratio."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,  # 0.2 < x <= 0.5
            },
        ]
        result = aggregator.aggregate(events)
        assert result[0]["severity"] == "warning"

    def test_severity_info(self, aggregator):
        """Test info severity for low excess_ratio."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.1,  # <= 0.2
            },
        ]
        result = aggregator.aggregate(events)
        assert result[0]["severity"] == "info"

    def test_aggregate_custom_gap_hours(self, aggregator):
        """Test aggregation with custom gap hours."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.3,
            },
            {
                "timestamp": pd.Timestamp("2024-01-01 14:00:00"),  # 4 hours later
                "device_id": "CT-001",
                "sensor_col": "temperature",
                "excess_ratio": 0.4,
            },
        ]
        # With gap=6, these should merge
        result = aggregator.aggregate(events, gap_hours=6)
        assert len(result) == 1

        # With gap=2, these should not merge
        result = aggregator.aggregate(events, gap_hours=2)
        assert len(result) == 2

    def test_aggregate_normalizes_missing_excess_ratio(self, aggregator):
        """Test that missing excess_ratio is treated as 0."""
        events = [
            {
                "timestamp": pd.Timestamp("2024-01-01 10:00:00"),
                "device_id": "CT-001",
                "sensor_col": "temperature",
                # No excess_ratio
            },
        ]
        result = aggregator.aggregate(events)
        assert result[0]["max_excess_ratio"] == 0.0
        assert result[0]["severity"] == "info"
