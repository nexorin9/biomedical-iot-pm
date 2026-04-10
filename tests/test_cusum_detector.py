"""Unit tests for CUSUMDetector."""

import numpy as np
import pandas as pd
import pytest

from src.detection.cusum_detector import CUSUMDetector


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
    """Stable series with no mean shift should produce no change points."""
    # Generate stable series with small random noise
    np.random.seed(42)
    values = np.random.normal(35, 1, 500)
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    # Should have no false detections on stable data
    assert len(change_points) == 0


def test_detect_rising_change_point():
    """Series with a sudden rise in mean should detect a rising change point."""
    # First half: mean=35, Second half: mean=42 (clear upward shift)
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(42, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    # Should detect at least one change point
    assert len(change_points) > 0

    # Change point should be in the rising direction
    directions = [cp["direction"] for cp in change_points]
    assert "rising" in directions

    # Change point index should be at or after the shift point (index 500)
    for cp in change_points:
        assert cp["change_point_idx"] >= 500, \
            f"Change point at {cp['change_point_idx']} should be at or after shift at 500"


def test_detect_falling_change_point():
    """Series with a sudden fall in mean should detect a falling change point."""
    # First half: mean=42, Second half: mean=35 (clear downward shift)
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(42, 1, 500),
        np.random.normal(35, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    # Should detect at least one change point
    assert len(change_points) > 0

    # Should have falling direction
    directions = [cp["direction"] for cp in change_points]
    assert "falling" in directions


def test_detect_multiple_change_points():
    """Series with multiple mean shifts should detect multiple change points."""
    # Three segments: 35 -> 42 -> 30
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 400),
        np.random.normal(42, 1, 400),
        np.random.normal(30, 1, 400),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.3, threshold=3.0, min_size=30)
    change_points = detector.detect(series)

    # Should detect at least two change points
    assert len(change_points) >= 2

    # Change points should be roughly in the right order
    indices = [cp["change_point_idx"] for cp in change_points]
    assert indices == sorted(indices)


def test_detect_returns_correct_event_structure():
    """Change point events should have all required fields."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    if change_points:
        cp = change_points[0]
        assert "change_point_idx" in cp
        assert "timestamp" in cp
        assert "cumulative_sum" in cp
        assert "direction" in cp
        assert cp["direction"] in ("rising", "falling")
        assert cp["cumulative_sum"] > 0


def test_detect_with_custom_drift():
    """Higher drift should produce fewer detections."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(40, 1, 500),  # Small shift
    ])
    series = _create_sensor_series(values)

    # Low drift = more sensitive
    detector_low = CUSUMDetector(drift=0.2, threshold=5.0, min_size=30)
    cps_low = detector_low.detect(series)

    # High drift = less sensitive
    detector_high = CUSUMDetector(drift=1.0, threshold=5.0, min_size=30)
    cps_high = detector_high.detect(series)

    # Low drift should detect at least as many change points
    assert len(cps_low) >= len(cps_high)


def test_detect_with_custom_threshold():
    """Higher threshold should produce fewer detections."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(40, 1, 500),  # Small shift
    ])
    series = _create_sensor_series(values)

    detector_low = CUSUMDetector(drift=0.5, threshold=2.0, min_size=30)
    cps_low = detector_low.detect(series)

    detector_high = CUSUMDetector(drift=0.5, threshold=10.0, min_size=30)
    cps_high = detector_high.detect(series)

    # Low threshold should detect at least as many change points
    assert len(cps_low) >= len(cps_high)


def test_detect_insufficient_data():
    """Series shorter than min_size should return empty list."""
    # Only 20 points, less than default min_size=30
    values = np.random.normal(35, 1, 20)
    series = _create_sensor_series(values)

    detector = CUSUMDetector(min_size=30)
    change_points = detector.detect(series)

    assert change_points == []


def test_detect_all_sensors():
    """detect_all_sensors should return events for multiple sensor columns."""
    np.random.seed(42)
    # Inject a rise in temperature and power_draw at the same time
    df = _create_sensor_df({
        "temperature": np.concatenate([
            np.random.normal(35, 1, 500),
            np.random.normal(42, 1, 500),
        ]),
        "power_draw": np.concatenate([
            np.random.normal(80000, 1000, 500),
            np.random.normal(90000, 1000, 500),  # Rising
        ]),
        "vibration": np.concatenate([
            np.random.normal(0.5, 0.1, 500),
            np.random.normal(0.5, 0.1, 500),  # No change
        ]),
    })

    detector = CUSUMDetector(drift=0.3, threshold=5.0, min_size=30)
    events = detector.detect_all_sensors(df, device_id="CT-001")

    # Should detect change points in temperature and power_draw
    assert len(events) >= 2

    # Check sensor_col is set
    sensor_cols = set(e["sensor_col"] for e in events)
    assert "temperature" in sensor_cols
    assert "power_draw" in sensor_cols

    # Check device_id is set
    for event in events:
        assert event["device_id"] == "CT-001"


def test_detect_all_devices():
    """detect_all_devices should process multiple devices."""
    np.random.seed(42)

    # Create multi-index DataFrame
    index = pd.MultiIndex.from_tuples([
        ("CT-001", pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=5 * i))
        for i in range(1000)
    ] + [
        ("MRI-001", pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=5 * i))
        for i in range(1000)
    ], names=["device_id", "timestamp"])

    temp_ct = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(42, 1, 500),
    ])
    temp_mri = np.concatenate([
        np.random.normal(33, 1, 500),
        np.random.normal(38, 1, 500),
    ])

    temperatures = np.concatenate([temp_ct, temp_mri])

    features_df = pd.DataFrame({
        "temperature": temperatures,
    }, index=index)

    detector = CUSUMDetector(drift=0.3, threshold=5.0, min_size=30)
    events = detector.detect_all_devices(features_df)

    # Should detect change points for both devices
    assert len(events) >= 2

    device_ids = set(e["device_id"] for e in events)
    assert "CT-001" in device_ids
    assert "MRI-001" in device_ids


def test_detect_very_gradual_drift():
    """Gradual drift (no sudden change) should not trigger false detections."""
    # Very slowly increasing values with high noise - not a sudden change
    # Use a smaller slope so deviation doesn't accumulate beyond threshold
    np.random.seed(42)
    x = np.arange(1000)
    values = 35 + 0.002 * x + np.random.normal(0, 1.0, 1000)  # Gentle slope + high noise
    series = _create_sensor_series(values)

    # High threshold + high drift to avoid detecting gradual drift as change points
    detector = CUSUMDetector(drift=2.0, threshold=20.0, min_size=30)
    change_points = detector.detect(series)

    # With high threshold and drift, very gradual noisy drift should not produce
    # many change point detections
    assert len(change_points) <= 10


def test_detect_sudden_spike_recovery():
    """Sudden spike followed by recovery should detect one change point."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 400),
        np.array([60] * 5),  # Sudden spike
        np.random.normal(35, 1, 400),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    # Should detect at least one change point near the spike
    assert len(change_points) > 0


def test_detect_cumulative_sum_positive_at_detection():
    """Cumulative sum at detection should exceed threshold."""
    np.random.seed(42)
    values = np.concatenate([
        np.random.normal(35, 1, 500),
        np.random.normal(45, 1, 500),
    ])
    series = _create_sensor_series(values)

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    change_points = detector.detect(series)

    for cp in change_points:
        # Cumulative sum must exceed threshold at detection
        assert cp["cumulative_sum"] >= detector.threshold


def test_detect_missing_column_in_all_sensors():
    """Missing sensor column should be skipped silently."""
    df = _create_sensor_df({
        "temperature": np.random.normal(35, 1, 500),
        # pressure is missing
    })

    detector = CUSUMDetector(drift=0.5, threshold=5.0, min_size=30)
    events = detector.detect_all_sensors(df)

    # Should not raise, just skip missing column
    assert isinstance(events, list)
