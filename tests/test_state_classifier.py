"""Unit tests for EquipmentStateClassifier."""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta

from src.feature_engine.state_classifier import EquipmentStateClassifier


class TestEquipmentStateClassifier:
    """Test cases for EquipmentStateClassifier class."""

    @pytest.fixture
    def classifier(self):
        """Create an EquipmentStateClassifier instance with default config."""
        return EquipmentStateClassifier()

    @pytest.fixture
    def normal_features(self):
        """Normal sensor features within acceptable range."""
        return {
            "temperature": {"mean": 35.0, "std": 0.5, "min": 34.0, "max": 36.0},
            "pressure": {"mean": 101.3, "std": 0.2, "min": 101.0, "max": 101.6},
            "power_draw": {"mean": 80000.0, "std": 2000.0, "min": 78000.0, "max": 82000.0},
            "vibration": {"mean": 0.5, "std": 0.1, "min": 0.4, "max": 0.6},
        }

    @pytest.fixture
    def warning_features(self):
        """Sensor features at warning level."""
        return {
            "temperature": {"mean": 42.0, "std": 0.5, "min": 41.0, "max": 43.0},
            "pressure": {"mean": 101.3, "std": 0.2, "min": 101.0, "max": 101.6},
            "power_draw": {"mean": 92000.0, "std": 2000.0, "min": 90000.0, "max": 94000.0},  # +15% from 80000
            "vibration": {"mean": 1.5, "std": 0.1, "min": 1.4, "max": 1.6},  # 3x from 0.5
        }

    @pytest.fixture
    def critical_features(self):
        """Sensor features at critical level."""
        return {
            "temperature": {"mean": 46.0, "std": 0.5, "min": 45.0, "max": 47.0},  # above 45
            "pressure": {"mean": 101.3, "std": 0.2, "min": 101.0, "max": 101.6},
            "power_draw": {"mean": 105000.0, "std": 2000.0, "min": 103000.0, "max": 107000.0},  # +31% from 80000
            "vibration": {"mean": 3.0, "std": 0.1, "min": 2.9, "max": 3.1},  # 6x from 0.5
        }

    # Test: Normal device should classify as 'normal'
    def test_normal_device_returns_normal(self, classifier, normal_features):
        """Test that a device with normal sensor values returns 'normal' state."""
        result = classifier.classify("CT-001", "CT", normal_features)
        assert result == "normal"

    # Test: Warning features should classify as 'warning'
    def test_warning_features_returns_warning(self, classifier, warning_features):
        """Test that a device with warning-level sensor values returns 'warning' state."""
        result = classifier.classify("CT-001", "CT", warning_features)
        assert result == "warning"

    # Test: Critical features should classify as 'critical'
    def test_critical_features_returns_critical(self, classifier, critical_features):
        """Test that a device with critical sensor values returns 'critical' state."""
        result = classifier.classify("CT-001", "CT", critical_features)
        assert result == "critical"

    # Test: Empty sensor features should classify as 'fault'
    def test_empty_features_returns_fault(self, classifier):
        """Test that a device with no sensor data returns 'fault' state."""
        result = classifier.classify("CT-001", "CT", {})
        assert result == "fault"

    # Test: None sensor features should classify as 'fault'
    def test_none_features_returns_fault(self, classifier):
        """Test that a device with None sensor data returns 'fault' state."""
        result = classifier.classify("CT-001", "CT", None)
        assert result == "fault"

    # Test: Fault detection for obviously wrong values
    def test_negative_temperature_returns_fault(self, classifier):
        """Test that obviously wrong temperature values return 'fault' state."""
        features = {
            "temperature": {"mean": -100.0, "std": 0.5, "min": -101.0, "max": -99.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "fault"

    # Test: Fault detection for negative pressure
    def test_negative_pressure_returns_fault(self, classifier):
        """Test that obviously wrong pressure values return 'fault' state."""
        features = {
            "pressure": {"mean": -10.0, "std": 0.5, "min": -11.0, "max": -9.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "fault"

    # Test: Fault detection for all NaN values
    def test_all_nan_returns_fault(self, classifier):
        """Test that all-NaN sensor features return 'fault' state."""
        features = {
            "temperature": {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "max": float("nan")},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "fault"

    # Test: get_state_transitions with empty DataFrame
    def test_state_transitions_empty_df(self, classifier):
        """Test state transitions with empty DataFrame returns empty list."""
        result = classifier.get_state_transitions(pd.DataFrame(columns=["timestamp", "state"]))
        assert result == []

    # Test: get_state_transitions with no transitions
    def test_state_transitions_no_change(self, classifier):
        """Test state transitions when state doesn't change."""
        df = pd.DataFrame({
            "timestamp": [datetime(2026, 3, 1), datetime(2026, 3, 2), datetime(2026, 3, 3)],
            "state": ["normal", "normal", "normal"],
        })
        result = classifier.get_state_transitions(df)
        assert result == []

    # Test: get_state_transitions detects changes
    def test_state_transitions_detects_changes(self, classifier):
        """Test state transitions correctly detects state changes."""
        df = pd.DataFrame({
            "timestamp": [datetime(2026, 3, 1), datetime(2026, 3, 2), datetime(2026, 3, 3), datetime(2026, 3, 4)],
            "state": ["normal", "warning", "warning", "critical"],
        })
        result = classifier.get_state_transitions(df)
        # Should have 2 transitions: normal->warning and warning->critical
        # (warning->warning is no change, no transition recorded)
        assert len(result) == 2
        assert result[0] == {"timestamp": datetime(2026, 3, 2), "from_state": "normal", "to_state": "warning"}
        assert result[1] == {"timestamp": datetime(2026, 3, 4), "from_state": "warning", "to_state": "critical"}

    # Test: classify_history returns correct states
    def test_classify_history(self, classifier):
        """Test classifying state over a history of features."""
        # Create mock features history
        # For CT: baseline power_draw=80000, so 93000 is warning (+16.25%)
        normal_df = pd.DataFrame(
            {"mean": [35.0, 35.0, 35.0], "std": [0.5, 0.5, 0.5], "min": [34.0, 34.0, 34.0], "max": [36.0, 36.0, 36.0]},
            index=[datetime(2026, 3, 1), datetime(2026, 3, 2), datetime(2026, 3, 3)],
        )
        warning_df = pd.DataFrame(
            {"mean": [93000.0, 93000.0, 93000.0], "std": [1000.0, 1000.0, 1000.0], "min": [92000.0, 92000.0, 92000.0], "max": [94000.0, 94000.0, 94000.0]},  # +16.25% from baseline 80000
            index=[datetime(2026, 3, 1), datetime(2026, 3, 2), datetime(2026, 3, 3)],
        )

        features_history = {
            "temperature": normal_df,
            "power_draw": warning_df,  # This triggers warning (+16.25% > +15%)
        }

        result = classifier.classify_history("CT-001", "CT", features_history)
        assert len(result) == 3
        # All should be warning because power_draw is at warning level
        for _, row in result.iterrows():
            assert row["state"] == "warning"

    # Test: classify with custom thresholds
    def test_custom_thresholds(self):
        """Test classifier with custom thresholds in config."""
        config = {
            "thresholds": {
                "temperature": {"warn": 38.0, "crit": 43.0},  # Lower thresholds
                "pressure": {"warn": 102.0, "crit": 103.0},
                "power_draw": {"warn": 0.10, "crit": 0.20},  # More sensitive
                "vibration": {"warn": 2.0, "crit": 4.0},
            }
        }
        classifier = EquipmentStateClassifier(config)

        # Temperature at 39 should be warning with custom threshold (warn=38)
        features = {
            "temperature": {"mean": 39.0, "std": 0.5, "min": 38.0, "max": 40.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "warning"

        # Temperature at 44 should be critical with custom threshold (crit=43)
        features = {
            "temperature": {"mean": 44.0, "std": 0.5, "min": 43.0, "max": 45.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "critical"

    # Test: power_draw relative threshold calculation
    def test_power_draw_relative_threshold(self, classifier):
        """Test power_draw threshold is calculated relative to baseline."""
        # For CT, baseline power_draw is 80000
        # Warning at +15% = 92000, Critical at +25% = 100000

        # At 90000 (+12.5%), should be normal
        features = {
            "power_draw": {"mean": 90000.0, "std": 1000.0, "min": 89000.0, "max": 91000.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "normal"

        # At 93000 (+16.25%), should be warning
        features = {
            "power_draw": {"mean": 93000.0, "std": 1000.0, "min": 92000.0, "max": 94000.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "warning"

        # At 101000 (+26.25%), should be critical
        features = {
            "power_draw": {"mean": 101000.0, "std": 1000.0, "min": 100000.0, "max": 102000.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "critical"

    # Test: vibration relative threshold calculation
    def test_vibration_relative_threshold(self, classifier):
        """Test vibration threshold is calculated as multiplier from baseline."""
        # For CT, baseline vibration is 0.5
        # Warning at 3x = 1.5, Critical at 5x = 2.5

        # At 1.2 (2.4x), should be normal
        features = {
            "vibration": {"mean": 1.2, "std": 0.1, "min": 1.1, "max": 1.3},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "normal"

        # At 1.6 (3.2x), should be warning
        features = {
            "vibration": {"mean": 1.6, "std": 0.1, "min": 1.5, "max": 1.7},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "warning"

        # At 2.6 (5.2x), should be critical
        features = {
            "vibration": {"mean": 2.6, "std": 0.1, "min": 2.5, "max": 2.7},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "critical"

    # Test: pressure absolute threshold
    def test_pressure_absolute_threshold(self, classifier):
        """Test pressure uses absolute thresholds."""
        # Warning at 102.0, Critical at 103.0

        # At 101.9, should be normal
        features = {
            "pressure": {"mean": 101.9, "std": 0.1, "min": 101.8, "max": 102.0},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "normal"

        # At 102.1, should be warning
        features = {
            "pressure": {"mean": 102.1, "std": 0.1, "min": 102.0, "max": 102.2},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "warning"

        # At 103.1, should be critical
        features = {
            "pressure": {"mean": 103.1, "std": 0.1, "min": 103.0, "max": 103.2},
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "critical"

    # Test: Mixed sensors - critical takes precedence
    def test_mixed_sensors_critical_precedence(self, classifier):
        """Test that when multiple sensors are abnormal, critical takes precedence."""
        # temperature is critical, but power_draw is only warning
        features = {
            "temperature": {"mean": 46.0, "std": 0.5, "min": 45.0, "max": 47.0},  # critical
            "power_draw": {"mean": 90000.0, "std": 2000.0, "min": 88000.0, "max": 92000.0},  # warning (+12.5%)
        }
        result = classifier.classify("CT-001", "CT", features)
        assert result == "critical"

    # Test: classify_history with empty features_history
    def test_classify_history_empty(self, classifier):
        """Test classify_history with empty features returns empty DataFrame."""
        result = classifier.classify_history("CT-001", "CT", {})
        assert len(result) == 0
        assert list(result.columns) == ["timestamp", "state"]
