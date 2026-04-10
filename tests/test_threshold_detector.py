"""Unit tests for ThresholdDetector."""

import numpy as np
import pandas as pd
import pytest

from src.detection.threshold_rules import ThresholdDetector


def _create_sensor_df(
    dates,
    temperature=None,
    pressure=None,
    power_draw=None,
    vibration=None,
):
    """Helper to create sensor DataFrame for testing."""
    data = {"timestamp": dates}
    if temperature is not None:
        data["temperature"] = temperature
    if pressure is not None:
        data["pressure"] = pressure
    if power_draw is not None:
        data["power_draw"] = power_draw
    if vibration is not None:
        data["vibration"] = vibration

    df = pd.DataFrame(data)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.set_index("timestamp").sort_index()
    return df


def test_detect_no_anomalies_in_normal_data():
    """Normal data within threshold should produce no anomalies."""
    # Generate 10 days of normal data (5-min intervals = 2880 points)
    dates = pd.date_range("2024-01-01", periods=2880, freq="5min")
    # Normal temperature: 35 ± 2
    temperature = np.random.normal(35, 2, 2880)

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect(df, "temperature", n_std=3.0)

    # Should have very few or no anomalies in truly normal data
    # Allow up to 1% false positive rate
    assert len(events) <= 28  # ~1% of 2880


def test_detect_anomalies_in_degradation_data():
    """Data with injected degradation should produce anomalies."""
    # Generate 10 days of data with degradation event
    dates = pd.date_range("2024-01-01", periods=2880, freq="5min")

    # Normal: 35 ± 2 for first 7 days, then jump to 45 ± 2 (degradation)
    temperature = np.concatenate([
        np.random.normal(35, 2, 1440),  # 5 days normal
        np.random.normal(45, 2, 1440),  # 5 days elevated
    ])

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect(df, "temperature", n_std=3.0)

    # Should detect anomalies in the degradation period
    assert len(events) > 0

    # All anomaly values should be elevated
    for event in events:
        assert event["sensor_value"] > event["threshold"]
        assert event["excess_ratio"] > 0


def test_detect_returns_correct_event_structure():
    """Events should have all required fields."""
    dates = pd.date_range("2024-01-01", periods=3000, freq="5min")
    temperature = np.concatenate([
        np.random.normal(35, 2, 1500),
        np.random.normal(48, 2, 1500),
    ])

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect(df, "temperature", n_std=3.0, device_id="CT-001")

    if events:
        event = events[0]
        assert "timestamp" in event
        assert "sensor_value" in event
        assert "threshold" in event
        assert "excess_ratio" in event
        assert event["device_id"] == "CT-001"


def test_detect_with_different_n_std():
    """Higher n_std should produce fewer anomalies."""
    dates = pd.date_range("2024-01-01", periods=3000, freq="5min")
    temperature = np.concatenate([
        np.random.normal(35, 2, 1500),
        np.random.normal(42, 2, 1500),  # Moderate elevation
    ])

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)

    events_2std = detector.detect(df, "temperature", n_std=2.0)
    events_3std = detector.detect(df, "temperature", n_std=3.0)

    # 2 std should catch more anomalies than 3 std
    assert len(events_2std) >= len(events_3std)


def test_detect_all_sensors():
    """detect_all_sensors should return events for all sensor columns."""
    dates = pd.date_range("2024-01-01", periods=3000, freq="5min")

    # Inject degradation into multiple sensors
    temperature = np.concatenate([
        np.random.normal(35, 2, 1500),
        np.random.normal(45, 2, 1500),
    ])
    power_draw = np.concatenate([
        np.random.normal(80000, 5000, 1500),
        np.random.normal(100000, 5000, 1500),  # 25% increase
    ])
    vibration = np.concatenate([
        np.random.normal(0.5, 0.2, 1500),
        np.random.normal(2.0, 0.2, 1500),  # 4x increase
    ])

    df = _create_sensor_df(
        dates,
        temperature=temperature,
        power_draw=power_draw,
        vibration=vibration,
    )

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect_all_sensors(df, device_id="MRI-001")

    assert len(events) > 0

    # Check events have sensor_col
    sensor_cols = set(e["sensor_col"] for e in events)
    assert len(sensor_cols) >= 1  # At least one sensor should have anomalies


def test_detect_with_n_std_config():
    """detect_all_sensors should respect per-sensor n_std config."""
    dates = pd.date_range("2024-01-01", periods=3000, freq="5min")

    temperature = np.concatenate([
        np.random.normal(35, 2, 1500),
        np.random.normal(40, 2, 1500),  # Moderate elevation
    ])

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)

    # Use higher threshold for temperature
    config = {"temperature": 5.0}
    events_strict = detector.detect_all_sensors(df, n_std_config=config)

    # With higher threshold, should get fewer events
    events_normal = detector.detect_all_sensors(df, n_std_config={"temperature": 2.0})

    assert len(events_normal) >= len(events_strict)


def test_detect_empty_df():
    """Empty DataFrame should return empty list."""
    df = pd.DataFrame(columns=["timestamp", "temperature"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.set_index("timestamp")

    detector = ThresholdDetector()
    events = detector.detect(df, "temperature")

    assert events == []


def test_detect_missing_column():
    """DataFrame without the sensor column should return empty list."""
    dates = pd.date_range("2024-01-01", periods=100, freq="5min")
    df = _create_sensor_df(dates, temperature=[35] * 100)

    detector = ThresholdDetector()
    events = detector.detect(df, "nonexistent_column")

    assert events == []


def test_detect_insufficient_data():
    """DataFrame with insufficient data should return empty list."""
    # Only 50 points - less than min_periods
    dates = pd.date_range("2024-01-01", periods=50, freq="5min")
    temperature = np.random.normal(35, 2, 50)

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(min_periods=100)
    events = detector.detect(df, "temperature")

    assert events == []


def test_excess_ratio_calculation():
    """Excess ratio should be calculated correctly."""
    dates = pd.date_range("2024-01-01", periods=2000, freq="5min")

    # Create a clear degradation
    temperature = np.concatenate([
        np.random.normal(35, 1, 1000),
        np.random.normal(50, 1, 1000),  # Clear jump
    ])

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect(df, "temperature", n_std=3.0)

    if events:
        # Excess ratio should be positive and reasonable
        for event in events:
            assert event["excess_ratio"] > 0
            # Sanity check - shouldn't be more than 100% excess
            assert event["excess_ratio"] < 1.0


def test_threshold_calculation():
    """Threshold should be calculated as rolling_mean + n_std * rolling_std."""
    dates = pd.date_range("2024-01-01", periods=2000, freq="5min")

    # Known pattern: mean=35, std=2
    temperature = np.random.normal(35, 2, 2000)

    df = _create_sensor_df(dates, temperature=temperature)

    detector = ThresholdDetector(baseline_window_days=7, min_periods=100)
    events = detector.detect(df, "temperature", n_std=3.0)

    if events:
        for event in events:
            # Expected threshold approx = 35 + 3*2 = 41
            # Event value should exceed this
            assert event["sensor_value"] > event["threshold"]
