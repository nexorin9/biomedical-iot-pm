"""Unit tests for FailureProbabilityScorer."""

from datetime import datetime, timedelta

import pytest

from src.scorer.failure_probability import FailureProbabilityScorer


class TestFailureProbabilityScorer:
    """Test suite for FailureProbabilityScorer."""

    @pytest.fixture
    def scorer(self):
        """Create a FailureProbabilityScorer instance."""
        return FailureProbabilityScorer()

    @pytest.fixture
    def normal_maintenance_history(self):
        """Create a normal (non-overdue) maintenance history."""
        return {
            "last_maintenance_date": datetime.now() - timedelta(days=30),
            "maintenance_cycle_days": 90,
            "is_overdue": False,
            "failure_count_180d": 0,
        }

    @pytest.fixture
    def overdue_maintenance_history(self):
        """Create an overdue maintenance history."""
        return {
            "last_maintenance_date": datetime.now() - timedelta(days=120),
            "maintenance_cycle_days": 90,
            "is_overdue": True,
            "failure_count_180d": 0,
        }

    @pytest.fixture
    def frequent_failure_history(self):
        """Create a maintenance history with frequent failures."""
        return {
            "last_maintenance_date": datetime.now() - timedelta(days=30),
            "maintenance_cycle_days": 90,
            "is_overdue": False,
            "failure_count_180d": 5,
        }

    def test_score_with_no_trend_no_events_no_penalty(self, scorer, normal_maintenance_history):
        """Test score with no trend, no events, and no penalties."""
        sensor_trend = {"direction": "stable", "slope": 0.0}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score == 0.0

    def test_score_with_rising_trend(self, scorer, normal_maintenance_history):
        """Test score with a rising trend increases score."""
        sensor_trend = {"direction": "rising", "slope": 0.05}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        # Slope 0.05 * 10 = 0.5 normalized, * 0.4 = 0.2
        assert 0.15 <= score <= 0.25

    def test_score_with_falling_trend(self, scorer, normal_maintenance_history):
        """Test score with a falling trend does not increase score."""
        sensor_trend = {"direction": "falling", "slope": -0.05}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score == 0.0

    def test_score_with_anomaly_events(self, scorer, normal_maintenance_history):
        """Test score increases with anomaly events."""
        sensor_trend = {"direction": "stable", "slope": 0.0}
        anomaly_events = [
            {"timestamp": datetime.now() - timedelta(days=1), "severity": "warning"},
            {"timestamp": datetime.now() - timedelta(days=5), "severity": "critical"},
        ]
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        # 2 events * 0.1 = 0.2
        assert 0.15 <= score <= 0.25

    def test_score_event_cap_at_max_weight(self, scorer, normal_maintenance_history):
        """Test that event score is capped at event_weight."""
        sensor_trend = {"direction": "stable", "slope": 0.0}
        # More than 4 events should not exceed event_weight (0.4)
        anomaly_events = [
            {"timestamp": datetime.now() - timedelta(days=i), "severity": "warning"}
            for i in range(10)
        ]
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score <= scorer.event_weight

    def test_score_with_overdue_maintenance_penalty(self, scorer, overdue_maintenance_history):
        """Test that overdue maintenance applies penalty."""
        sensor_trend = {"direction": "stable", "slope": 0.0}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, overdue_maintenance_history)
        # Score should be negative but clamped to 0
        assert score == 0.0

    def test_score_with_frequent_failure_penalty(self, scorer, frequent_failure_history):
        """Test that frequent failures apply penalty."""
        sensor_trend = {"direction": "rising", "slope": 0.08}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, frequent_failure_history)
        # Trend score ~0.32, penalty -0.2 = 0.12
        assert 0.1 <= score <= 0.15

    def test_score_combined_trend_and_events(self, scorer, normal_maintenance_history):
        """Test score combines trend and event scores."""
        sensor_trend = {"direction": "rising", "slope": 0.05}
        anomaly_events = [
            {"timestamp": datetime.now() - timedelta(days=1), "severity": "warning"},
        ]
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        # Trend score ~0.2 + Event score 0.1 = ~0.3
        assert 0.25 <= score <= 0.35

    def test_score_clamped_at_one(self, scorer):
        """Test that score is clamped at 1.0 with extreme inputs."""
        sensor_trend = {"direction": "rising", "slope": 1.0}
        # Custom scorer: trend_weight=0.6, event_weight=0.6, penalties=0.2
        # trend_score: 1.0 * 0.6 = 0.6
        # event_score: capped at 0.6 (10 events * 0.1 = 1.0, capped)
        # penalties: 0.1 + 0.1 = 0.2
        # total = 0.6 + 0.6 - 0.2 = 1.0
        scorer_custom = FailureProbabilityScorer(
            trend_weight=0.6, event_weight=0.6, overdue_penalty=0.1, history_penalty=0.1
        )
        anomaly_events = [
            {"timestamp": datetime.now() - timedelta(days=i), "severity": "critical"}
            for i in range(10)
        ]
        maintenance_history = {
            "is_overdue": True,
            "failure_count_180d": 5,
        }
        score = scorer_custom.score("CT-001", sensor_trend, anomaly_events, maintenance_history)
        assert score == 1.0

    def test_score_old_events_not_counted(self, scorer, normal_maintenance_history):
        """Test that events older than 30 days are not counted."""
        sensor_trend = {"direction": "stable", "slope": 0.0}
        anomaly_events = [
            {"timestamp": datetime.now() - timedelta(days=60), "severity": "critical"},
        ]
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score == 0.0

    def test_get_failure_horizon_days_high_score(self, scorer):
        """Test failure horizon for high scores."""
        assert scorer.get_failure_horizon_days(0.8) == 3
        assert scorer.get_failure_horizon_days(0.71) == 3

    def test_get_failure_horizon_days_medium_high_score(self, scorer):
        """Test failure horizon for medium-high scores."""
        assert scorer.get_failure_horizon_days(0.7) == 7
        assert scorer.get_failure_horizon_days(0.51) == 7

    def test_get_failure_horizon_days_medium_score(self, scorer):
        """Test failure horizon for medium scores."""
        assert scorer.get_failure_horizon_days(0.5) == 14
        assert scorer.get_failure_horizon_days(0.31) == 14

    def test_get_failure_horizon_days_low_score(self, scorer):
        """Test failure horizon for low scores."""
        assert scorer.get_failure_horizon_days(0.3) == 30
        assert scorer.get_failure_horizon_days(0.1) == 30

    def test_get_risk_level(self, scorer):
        """Test risk level classification."""
        assert scorer.get_risk_level(0.8) == "critical"
        assert scorer.get_risk_level(0.6) == "high"
        assert scorer.get_risk_level(0.4) == "medium"
        assert scorer.get_risk_level(0.2) == "low"

    def test_score_from_features_with_trends(self, scorer, normal_maintenance_history):
        """Test score_from_features extracts trend correctly."""
        feature_summary = {
            "trends": {
                "temperature": {"direction": "rising", "slope": 0.06, "state": "warning"},
                "pressure": {"direction": "stable", "slope": 0.0, "state": "normal"},
            },
            "current_state": "warning",
        }
        anomaly_events = []
        score = scorer.score_from_features(
            "CT-001", feature_summary, anomaly_events, normal_maintenance_history
        )
        # Should use temperature trend (worst state)
        assert score > 0.0

    def test_score_from_features_fallback_to_state(self, scorer, normal_maintenance_history):
        """Test score_from_features falls back to state when no trends."""
        feature_summary = {
            "trends": {},
            "current_state": "critical",
        }
        anomaly_events = []
        score = scorer.score_from_features(
            "CT-001", feature_summary, anomaly_events, normal_maintenance_history
        )
        # Should fall back to critical state = 0.6
        assert score == 0.6

    def test_score_empty_trend_dict(self, scorer, normal_maintenance_history):
        """Test score handles empty trend dict."""
        sensor_trend = {}
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score == 0.0

    def test_score_none_values(self, scorer, normal_maintenance_history):
        """Test score handles None trend gracefully."""
        sensor_trend = None
        anomaly_events = []
        score = scorer.score("CT-001", sensor_trend, anomaly_events, normal_maintenance_history)
        assert score == 0.0

    def test_custom_weights(self):
        """Test scorer with custom weights."""
        scorer = FailureProbabilityScorer(
            trend_weight=0.5,
            event_weight=0.3,
            overdue_penalty=0.3,
            history_penalty=0.3,
        )
        sensor_trend = {"direction": "rising", "slope": 0.08}
        anomaly_events = [{"timestamp": datetime.now() - timedelta(days=1), "severity": "warning"}]
        maintenance_history = {
            "is_overdue": False,
            "failure_count_180d": 0,
        }
        score = scorer.score("CT-001", sensor_trend, anomaly_events, maintenance_history)
        # Trend score: 0.08 * 10 = 0.8 * 0.5 = 0.4, Event score: 0.1
        assert 0.45 <= score <= 0.55
