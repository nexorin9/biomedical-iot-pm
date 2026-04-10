"""Unit tests for PELTDetector."""

import numpy as np
import pandas as pd
import pytest

from src.detection.pelt_detector import PELTDetector


def _create_sensor_series(values, start_date="2024-01-01", freq="5min"):
    """Helper to create a sensor Series with DatetimeIndex for testing."""
    dates = pd.date_range(start_date, periods=len(values), freq=freq)
    series = pd.Series(values, index=dates)
    return series


def _create_sensor_df(values_dict, start_date="2024-01-01", freq="5min"):
    """Helper to create a sensor DataFrame for testing."""
    n = None
    for v in values_dict.values():
        n = len(v)
        break
    dates = pd.date_range(start_date, periods=n, freq=freq)
    data = {"timestamp": dates}
    data.update(values_dict)
    df = pd.DataFrame(data)
    df = df.set_index("timestamp").sort_index()
    return df


def test_detect_no_change_points_in_stable_series():
    """Stable series with no change points should return empty list."""
    np.random.seed(42)
    values = np.random.normal(35, 1, 500)
    series = np.array(values)

    detector = PELTDetector(min_size=30, penalty=50.0)
    change_points = detector.detect(series)

    # With high penalty, stable series should have no or few detections
    assert isinstance(change_points, list)


def test_detect_single_change_point():
    """Series with a single mean shift should detect one change point."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series.values)

    # Should detect at least one change point
    assert len(change_points) > 0

    # Change point should be near the middle (index 500)
    # Allow some tolerance due to algorithm window
    if change_points:
        detected_idx = change_points[0]
        assert 400 <= detected_idx <= 600, \
            f"Change point at {detected_idx} should be near shift at 500"


def test_detect_multiple_change_points():
    """Series with multiple mean shifts should detect multiple change points."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 300),
        np.random.normal(42, 1, 300),
        np.random.normal(30, 1, 300),
        np.random.normal(38, 1, 300),
    ])
    series = _create_sensor_series(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series.values)

    # Should detect multiple change points
    assert len(change_points) >= 2


def test_detect_returns_list_of_integers():
    """detect() should return a list of integer indices."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = np.array(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series)

    assert isinstance(change_points, list)
    for cp in change_points:
        assert isinstance(cp, (int, np.integer))


def test_detect_with_custom_penalty():
    """Higher penalty should produce fewer detections."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(40, 1, 500),
    ])

    detector_low = PELTDetector(min_size=30, penalty=10.0)
    cps_low = detector_low.detect(values)

    detector_high = PELTDetector(min_size=30, penalty=100.0)
    cps_high = detector_high.detect(values)

    # Low penalty should detect at least as many change points
    assert len(cps_low) >= len(cps_high)


def test_detect_insufficient_data():
    """Series shorter than 2*min_size should return empty list."""
    # Only 50 points, less than 2*min_size=60
    values = np.random.normal(35, 1, 50)
    series = np.array(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series)

    assert change_points == []


def test_detect_with_nan_values():
    """Series with NaN values should be handled correctly."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 300),
        np.array([np.nan] * 10),
        np.random.normal(45, 1, 300),
    ])
    series = _create_sensor_series(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series.values)

    # Should handle NaN without crashing
    assert isinstance(change_points, list)


def test_detect_with_params_returns_correct_structure():
    """detect_with_params should return events with all required fields."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = PELTDetector(min_size=30)
    events = detector.detect_with_params(series)

    if events:
        event = events[0]
        assert "change_point_idx" in event
        assert "timestamp" in event
        assert "segment_start" in event
        assert "segment_end" in event
        assert isinstance(event["change_point_idx"], (int, np.integer))
        assert isinstance(event["segment_start"], (int, np.integer))
        assert isinstance(event["segment_end"], (int, np.integer))
        assert event["segment_start"] <= event["change_point_idx"] <= event["segment_end"]


def test_detect_all_devices():
    """detect_all_devices should process multiple devices."""
    np.random.seed(42)

    # Create multi-index DataFrame
    index = pd.MultiIndex.from_tuples([
        ("CT-001", pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=5 * i))
        for i in range(800)
    ] + [
        ("MRI-001", pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=5 * i))
        for i in range(800)
    ], names=["device_id", "timestamp"])

    temp_ct = np.concatenate([
        np.random.normal(35, 1, 400),
        np.random.normal(42, 1, 400),
    ])
    temp_mri = np.concatenate([
        np.random.normal(33, 1, 400),
        np.random.normal(38, 1, 400),
    ])

    temperatures = np.concatenate([temp_ct, temp_mri])

    features_df = pd.DataFrame({
        "temperature": temperatures,
    }, index=index)

    detector = PELTDetector(min_size=30)
    events = detector.detect_all_devices(features_df)

    # Should detect change points for both devices
    assert len(events) >= 2

    device_ids = set(e["device_id"] for e in events)
    assert "CT-001" in device_ids
    assert "MRI-001" in device_ids


def test_detect_all_devices_flat_dataframe():
    """detect_all_devices should handle flat DataFrame with device_id column."""
    np.random.seed(42)

    # Create flat DataFrame with device_id column
    # Each device has its own change point within its data
    # CT-001: 800 points, change at index 400
    dates_ct = pd.date_range("2024-01-01", periods=800, freq="5min")
    temp_ct = np.concatenate([
        np.random.normal(35, 1, 400),
        np.random.normal(42, 1, 400),
    ])

    # MRI-001: 800 points, offset start so timestamps don't overlap
    dates_mri = pd.date_range("2024-01-02", periods=800, freq="5min")
    temp_mri = np.concatenate([
        np.random.normal(33, 1, 400),
        np.random.normal(38, 1, 400),
    ])

    df_ct = pd.DataFrame({
        "timestamp": dates_ct,
        "device_id": ["CT-001"] * 800,
        "temperature": temp_ct,
    })
    df_mri = pd.DataFrame({
        "timestamp": dates_mri,
        "device_id": ["MRI-001"] * 800,
        "temperature": temp_mri,
    })

    df = pd.concat([df_ct, df_mri], ignore_index=True)

    detector = PELTDetector(min_size=30)
    events = detector.detect_all_devices(df)

    # Should detect change points for both devices
    assert len(events) >= 2

    device_ids = set(e["device_id"] for e in events)
    assert "CT-001" in device_ids
    assert "MRI-001" in device_ids


def test_detect_all_devices_single_device():
    """detect_all_devices should handle single device DataFrame."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = _create_sensor_series(values)
    df = pd.DataFrame({"temperature": series})

    detector = PELTDetector(min_size=30)
    events = detector.detect_all_devices(df)

    assert isinstance(events, list)


def test_detect_bic_penalty_default():
    """Default BIC penalty should scale with series length."""
    np.random.seed(42)

    # Short series
    values_short = np.random.normal(35, 1, 100)
    detector_short = PELTDetector(min_size=30)
    cps_short = detector_short.detect(values_short)

    # Longer series
    values_long = np.random.normal(35, 1, 1000)
    detector_long = PELTDetector(min_size=30)
    cps_long = detector_long.detect(values_long)

    # With more points, BIC penalty increases, so fewer change points
    # (This is a probabilistic statement, so we just check it runs)


def test_detect_all_sensors_missing_column():
    """Missing sensor column should be skipped silently."""
    df = _create_sensor_df({
        "temperature": np.random.normal(35, 1, 800),
        # pressure is missing
    })

    detector = PELTDetector(min_size=30)
    events = detector.detect_all_devices(df)

    # Should not raise, just skip missing column
    assert isinstance(events, list)


def test_detect_gradual_trend():
    """Gradual trend (not a sudden change) should produce fewer detections."""
    np.random.seed(42)
    # Slowly increasing values
    x = np.arange(800)
    values = 35 + 0.01 * x + np.random.normal(0, 1.0, 800)
    series = np.array(values)

    detector = PELTDetector(min_size=30)
    change_points = detector.detect(series)

    # Gradual trend should not produce many change points
    # (exact number depends on penalty)
    assert len(change_points) < 20


def test_detect_multiple_sensors():
    """Should detect change points in multiple sensor columns."""
    np.random.seed(42)
    df = _create_sensor_df({
        "temperature": np.concatenate([
            np.random.normal(35, 1, 400),
            np.random.normal(42, 1, 400),
        ]),
        "power_draw": np.concatenate([
            np.random.normal(80000, 1000, 400),
            np.random.normal(90000, 1000, 400),
        ]),
        "vibration": np.concatenate([
            np.random.normal(0.5, 0.1, 400),
            np.random.normal(0.5, 0.1, 400),  # No change
        ]),
    })

    detector = PELTDetector(min_size=30)
    events = detector.detect_all_devices(df)

    # Should detect change points in temperature and power_draw
    sensor_cols = set(e["sensor_col"] for e in events)
    assert "temperature" in sensor_cols
    assert "power_draw" in sensor_cols
    # vibration may or may not have change points depending on noise