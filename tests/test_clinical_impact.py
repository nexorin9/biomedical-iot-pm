"""Unit tests for ClinicalImpactScorer."""

import pytest
from src.scorer.clinical_impact import (
    ClinicalImpactScorer,
    DEFAULT_DEVICE_IMPACT_FACTORS,
)


class TestClinicalImpactScorer:
    """Test suite for ClinicalImpactScorer."""

    def setup_method(self):
        """Set up test fixtures."""
        self.scorer = ClinicalImpactScorer()

    # ---- get_default_factor tests ----

    def test_get_default_factor_anesthesia(self):
        """Test 麻醉机 has highest default factor (1.0)."""
        assert self.scorer.get_default_factor("麻醉机") == 1.0

    def test_get_default_factor_mri(self):
        """Test MRI has factor 0.9."""
        assert self.scorer.get_default_factor("MRI") == 0.9

    def test_get_default_factor_ct(self):
        """Test CT has factor 0.8."""
        assert self.scorer.get_default_factor("CT") == 0.8

    def test_get_default_factor_laparoscopy(self):
        """Test 腔镜 has factor 0.7."""
        assert self.scorer.get_default_factor("腔镜") == 0.7

    def test_get_default_factor_ultrasound(self):
        """Test 超声 has factor 0.5."""
        assert self.scorer.get_default_factor("超声") == 0.5

    def test_get_default_factor_dr(self):
        """Test DR has factor 0.4."""
        assert self.scorer.get_default_factor("DR") == 0.4

    def test_get_default_factor_monitor(self):
        """Test 监护仪 has factor 0.3."""
        assert self.scorer.get_default_factor("监护仪") == 0.3

    def test_get_default_factor_unknown(self):
        """Test unknown device type defaults to 0.5."""
        assert self.scorer.get_default_factor("未知设备") == 0.5

    # ---- score tests ----

    def test_score_high_impact_device_large_dept(self):
        """Test 麻醉机 + large department = high score close to 1.0."""
        # dept_monthly_surgery=100 (surgery_ratio=1.0), dept_beds=50 (beds_ratio=1.0)
        # impact = 1.0 * 1.0 * 1.0 = 1.0
        score = self.scorer.score("ANE-001", "麻醉机", 100, 50)
        assert score == 1.0

    def test_score_anesthesia_partial_workload(self):
        """Test 麻醉机 with partial workload."""
        # dept_monthly_surgery=50 (surgery_ratio=0.5), dept_beds=25 (beds_ratio=0.5)
        # impact = 1.0 * 0.5 * 0.5 = 0.25
        score = self.scorer.score("ANE-002", "麻醉机", 50, 25)
        assert score == 0.25

    def test_score_ct_large_dept(self):
        """Test CT in large department."""
        # device_factor=0.8, surgery_ratio=1.0, beds_ratio=1.0
        # impact = 0.8 * 1.0 * 1.0 = 0.8
        score = self.scorer.score("CT-001", "CT", 100, 50)
        assert score == 0.8

    def test_score_mri_medium_dept(self):
        """Test MRI in medium department."""
        # device_factor=0.9, surgery_ratio=0.5, beds_ratio=0.4
        # impact = 0.9 * 0.5 * 0.4 = 0.18
        score = self.scorer.score("MRI-001", "MRI", 50, 20)
        assert score == 0.18

    def test_score_monitor_small_dept(self):
        """Test 监护仪 in small department = very low score."""
        # device_factor=0.3, surgery_ratio=0.1, beds_ratio=0.2
        # impact = 0.3 * 0.1 * 0.2 = 0.006
        score = self.scorer.score("MON-001", "监护仪", 10, 10)
        assert score == 0.006

    def test_score_dr_low_volume(self):
        """Test DR with low surgery volume."""
        # device_factor=0.4, surgery_ratio=0.2, beds_ratio=0.3
        # impact = 0.4 * 0.2 * 0.3 = 0.024
        score = self.scorer.score("DR-001", "DR", 20, 15)
        assert score == 0.024

    def test_score_surgery_caps_at_1(self):
        """Test surgery ratio caps at 1.0 when exceeding weight."""
        # dept_monthly_surgery=200 (> 100), dept_beds=100 (> 50)
        # Both ratios cap at 1.0
        # impact = 1.0 * 1.0 * 1.0 = 1.0 (for 麻醉机)
        score = self.scorer.score("ANE-003", "麻醉机", 200, 100)
        assert score == 1.0

    def test_score_zero_surgery(self):
        """Test zero surgery volume = zero score."""
        # impact = device_factor * 0 * beds_ratio = 0
        score = self.scorer.score("CT-002", "CT", 0, 30)
        assert score == 0.0

    def test_score_zero_beds(self):
        """Test zero beds = zero score."""
        score = self.scorer.score("MRI-002", "MRI", 50, 0)
        assert score == 0.0

    def test_score_unknown_device_type(self):
        """Test unknown device type uses default factor 0.5."""
        # device_factor=0.5, surgery_ratio=1.0, beds_ratio=1.0
        # impact = 0.5 * 1.0 * 1.0 = 0.5
        score = self.scorer.score("UNK-001", "未知设备", 100, 50)
        assert score == 0.5

    def test_score_custom_factors(self):
        """Test custom device impact factors override defaults (merged with defaults)."""
        custom_factors = {"CT": 0.99, "MRI": 0.99}
        scorer = ClinicalImpactScorer(device_impact_factors=custom_factors)
        # Both CT and MRI should use custom values
        assert scorer.score("CT-X", "CT", 100, 50) == 0.99
        assert scorer.score("MRI-X", "MRI", 100, 50) == 0.99
        # 麻醉机 not in custom factors, falls back to default 1.0 (merged behavior)
        assert scorer.score("ANE-X", "麻醉机", 100, 50) == 1.0

    def test_score_custom_weights(self):
        """Test custom surgery/beds weights."""
        scorer = ClinicalImpactScorer(surgery_weight=50, beds_weight=25)
        # surgery_ratio = min(25/50, 1.0) = 0.5
        # beds_ratio = min(25/25, 1.0) = 1.0
        # impact = 0.8 * 0.5 * 1.0 = 0.4
        assert scorer.score("CT-X", "CT", 25, 25) == 0.4

    # ---- get_impact_breakdown tests ----

    def test_breakdown_contains_all_fields(self):
        """Test breakdown dict has all required fields."""
        breakdown = self.scorer.get_impact_breakdown("CT-001", "CT", 80, 40)
        assert "device_id" in breakdown
        assert "device_type" in breakdown
        assert "device_factor" in breakdown
        assert "dept_monthly_surgery" in breakdown
        assert "dept_beds" in breakdown
        assert "surgery_ratio" in breakdown
        assert "beds_ratio" in breakdown
        assert "impact_score" in breakdown

    def test_breakdown_values_correct(self):
        """Test breakdown computed values are correct."""
        breakdown = self.scorer.get_impact_breakdown("MRI-001", "MRI", 60, 30)
        assert breakdown["device_id"] == "MRI-001"
        assert breakdown["device_type"] == "MRI"
        assert breakdown["device_factor"] == 0.9
        assert breakdown["dept_monthly_surgery"] == 60
        assert breakdown["dept_beds"] == 30
        assert breakdown["surgery_ratio"] == 0.6
        assert breakdown["beds_ratio"] == 0.6
        assert breakdown["impact_score"] == 0.324  # 0.9 * 0.6 * 0.6

    # ---- score_from_dict tests ----

    def test_score_from_dict_valid(self):
        """Test convenience method with valid dict."""
        device_info = {
            "device_id": "CT-001",
            "device_type": "CT",
            "dept_monthly_surgery": 100,
            "dept_beds": 50,
        }
        assert self.scorer.score_from_dict(device_info) == 0.8

    # ---- DEFAULT_DEVICE_IMPACT_FACTORS tests ----

    def test_default_factors_complete(self):
        """Test all major device types have defined factors."""
        major_types = ["麻醉机", "MRI", "CT", "腔镜", "超声", "DR", "监护仪"]
        for dtype in major_types:
            assert dtype in DEFAULT_DEVICE_IMPACT_FACTORS
            assert 0 <= DEFAULT_DEVICE_IMPACT_FACTORS[dtype] <= 1.0
