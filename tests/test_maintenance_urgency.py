"""Unit tests for MaintenanceUrgencyScorer."""

from datetime import datetime, timedelta

import pytest

from src.scorer.maintenance_urgency import MaintenanceUrgencyScorer


class TestMaintenanceUrgencyScorer:
    """Test suite for MaintenanceUrgencyScorer."""

    @pytest.fixture
    def scorer(self):
        """Create a MaintenanceUrgencyScorer instance."""
        return MaintenanceUrgencyScorer()

    @pytest.fixture
    def base_date(self):
        """Fixed reference date for testing."""
        return datetime(2026, 4, 10)

    def test_score_not_yet_due(self, scorer, base_date):
        """Test that equipment not yet due returns 0."""
        last_maint = base_date - timedelta(days=30)  # 30 days ago
        cycle_days = 90  # 90-day cycle
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 0.0

    def test_score_exactly_at_due_date(self, scorer, base_date):
        """Test score when exactly at due date (90 days = 1.0 ratio)."""
        last_maint = base_date - timedelta(days=90)  # exactly at due
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        # overdue_ratio = 90/90 = 1.0, within 1.0 <= ratio <= 1.2 band
        assert score == 0.1

    def test_score_0_20_percent_overdue(self, scorer, base_date):
        """Test score for 0-20% overdue (ratio 1.0 to 1.2)."""
        last_maint = base_date - timedelta(days=100)  # 10 days overdue
        cycle_days = 90
        # overdue_ratio = 100/90 = 1.11, within 1.0-1.2 band
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 0.1

    def test_score_20_50_percent_overdue(self, scorer, base_date):
        """Test score for 20-50% overdue (ratio 1.2 to 1.5)."""
        last_maint = base_date - timedelta(days=120)  # 30 days overdue
        cycle_days = 90
        # overdue_ratio = 120/90 = 1.33, within 1.2-1.5 band
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 0.3

    def test_score_50_100_percent_overdue(self, scorer, base_date):
        """Test score for 50-100% overdue (ratio 1.5 to 2.0)."""
        last_maint = base_date - timedelta(days=160)  # 70 days overdue
        cycle_days = 90
        # overdue_ratio = 160/90 = 1.78, within 1.5-2.0 band
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 0.6

    def test_score_greater_than_100_percent_overdue(self, scorer, base_date):
        """Test score for >100% overdue (ratio > 2.0)."""
        last_maint = base_date - timedelta(days=200)  # 110 days overdue
        cycle_days = 90
        # overdue_ratio = 200/90 = 2.22, > 2.0 band
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 1.0

    def test_score_extremely_overdue(self, scorer, base_date):
        """Test score for extremely overdue equipment."""
        last_maint = base_date - timedelta(days=365)  # nearly a year ago
        cycle_days = 90
        # overdue_ratio = 365/90 = 4.06, > 2.0 band
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 1.0

    def test_score_zero_maintenance_cycle(self, scorer, base_date):
        """Test handling of zero maintenance cycle (edge case)."""
        last_maint = base_date - timedelta(days=10)
        score = scorer.score("CT-001", last_maint, 0, base_date)
        # Division by zero returns inf, which should be handled
        assert score == 1.0  # inf ratio should cap at 1.0

    def test_score_future_maintenance_date(self, scorer, base_date):
        """Test handling of future maintenance date (negative days)."""
        last_maint = base_date + timedelta(days=10)  # future date
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        assert score == 0.0

    def test_get_next_maintenance_date(self, scorer, base_date):
        """Test next maintenance date calculation."""
        last_maint = datetime(2026, 1, 1)
        cycle_days = 90
        next_date = scorer.get_next_maintenance_date("CT-001", last_maint, cycle_days)
        assert next_date == datetime(2026, 4, 1)

    def test_get_days_until_due_not_overdue(self, scorer, base_date):
        """Test days until due when not yet overdue."""
        last_maint = base_date - timedelta(days=30)
        cycle_days = 90
        days = scorer.get_days_until_due(last_maint, cycle_days, base_date)
        assert days == 60  # 90 - 30 = 60 days remaining

    def test_get_days_until_due_overdue(self, scorer, base_date):
        """Test days until due when already overdue."""
        last_maint = base_date - timedelta(days=100)
        cycle_days = 90
        days = scorer.get_days_until_due(last_maint, cycle_days, base_date)
        assert days == -10  # 90 - 100 = -10 days (10 days overdue)

    def test_get_overdue_percentage_not_overdue(self, scorer, base_date):
        """Test overdue percentage when not overdue."""
        last_maint = base_date - timedelta(days=45)
        cycle_days = 90
        pct = scorer.get_overdue_percentage(last_maint, cycle_days, base_date)
        assert pct == 0.0

    def test_get_overdue_percentage_20_percent(self, scorer, base_date):
        """Test overdue percentage when 20% overdue."""
        last_maint = base_date - timedelta(days=108)  # 18 days overdue on 90-day cycle
        cycle_days = 90
        pct = scorer.get_overdue_percentage(last_maint, cycle_days, base_date)
        # overdue_ratio = 108/90 = 1.2, so 20% overdue
        assert 19.0 <= pct <= 21.0

    def test_score_with_default_current_date(self, scorer, base_date):
        """Test score uses current date when not provided."""
        last_maint = base_date - timedelta(days=120)
        cycle_days = 90
        # Manually verify it works without passing current_date
        score = scorer.score("CT-001", last_maint, cycle_days)
        assert score >= 0.0
        assert score <= 1.0

    def test_score_different_device_ids(self, scorer, base_date):
        """Test that device_id doesn't affect score calculation."""
        last_maint = base_date - timedelta(days=120)
        cycle_days = 90

        score_ct = scorer.score("CT-001", last_maint, cycle_days, base_date)
        score_mri = scorer.score("MRI-001", last_maint, cycle_days, base_date)
        score_us = scorer.score("US-001", last_maint, cycle_days, base_date)

        assert score_ct == score_mri == score_us == 0.3

    def test_score_boundary_1_0(self, scorer, base_date):
        """Test score at exactly ratio 1.0 boundary."""
        last_maint = base_date - timedelta(days=90)
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        # ratio = 1.0, within 1.0 <= ratio <= 1.2
        assert score == 0.1

    def test_score_boundary_1_2(self, scorer, base_date):
        """Test score at ratio 1.2 boundary."""
        last_maint = base_date - timedelta(days=108)
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        # ratio = 108/90 = 1.2, at boundary
        assert score == 0.1

    def test_score_boundary_1_5(self, scorer, base_date):
        """Test score at ratio 1.5 boundary."""
        last_maint = base_date - timedelta(days=135)
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        # ratio = 135/90 = 1.5, at boundary
        assert score == 0.3

    def test_score_boundary_2_0(self, scorer, base_date):
        """Test score at ratio 2.0 boundary."""
        last_maint = base_date - timedelta(days=180)
        cycle_days = 90
        score = scorer.score("CT-001", last_maint, cycle_days, base_date)
        # ratio = 180/90 = 2.0, at boundary
        assert score == 0.6
