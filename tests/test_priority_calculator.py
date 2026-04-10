"""单元测试: PriorityCalculator."""

import pytest

from src.scorer.priority_calculator import PriorityCalculator


class TestPriorityCalculator:
    """PriorityCalculator 单元测试。"""

    def setup_method(self):
        """每个测试方法前初始化计算器。"""
        self.calc = PriorityCalculator()

    def test_calculate_basic(self):
        """测试基本优先级计算。"""
        result = self.calc.calculate(
            "CT-001",
            failure_score=0.8,
            urgency_score=0.6,
            impact_score=0.5,
        )

        # priority_score = (0.8*0.4 + 0.6*0.3 + 0.5*0.3) * 100 = (0.32+0.18+0.15)*100 = 65.0
        assert result["device_id"] == "CT-001"
        assert result["priority_score"] == 65.0
        assert result["risk_level"] == "medium"  # 65 >= 40 but < 70
        assert result["recommendation"] == "本周内安排"
        assert result["failure_score"] == 0.8
        assert result["urgency_score"] == 0.6
        assert result["impact_score"] == 0.5

    def test_calculate_high_priority(self):
        """测试高优先级设备。"""
        result = self.calc.calculate(
            "MRI-001",
            failure_score=0.9,
            urgency_score=0.9,
            impact_score=0.9,
        )

        # priority_score = (0.9*0.4 + 0.9*0.3 + 0.9*0.3) * 100 = 90.0
        assert result["priority_score"] == 90.0
        assert result["risk_level"] == "high"
        assert result["recommendation"] == "立即安排维护"

    def test_calculate_low_priority(self):
        """测试低优先级设备。"""
        result = self.calc.calculate(
            "监护仪-001",
            failure_score=0.1,
            urgency_score=0.0,
            impact_score=0.2,
        )

        # priority_score = (0.1*0.4 + 0.0*0.3 + 0.2*0.3) * 100 = (0.04+0+0.06)*100 = 10.0
        assert result["priority_score"] == 10.0
        assert result["risk_level"] == "low"
        assert result["recommendation"] == "按周期安排"

    def test_calculate_boundary_70(self):
        """测试边界值 70（high vs medium）。"""
        # priority_score = 70 should be 'high'
        result = self.calc.calculate(
            "CT-002",
            failure_score=0.7,
            urgency_score=0.7,
            impact_score=0.7,
        )
        # (0.7*0.4 + 0.7*0.3 + 0.7*0.3) * 100 = 70.0
        assert result["priority_score"] == 70.0
        assert result["risk_level"] == "high"

    def test_calculate_boundary_40(self):
        """测试边界值 40（medium vs low）。"""
        # priority_score = 40 should be 'medium'
        result = self.calc.calculate(
            "DR-001",
            failure_score=0.4,
            urgency_score=0.4,
            impact_score=0.4,
        )
        # (0.4*0.4 + 0.4*0.3 + 0.4*0.3) * 100 = 40.0
        assert result["priority_score"] == 40.0
        assert result["risk_level"] == "medium"

    def test_calculate_boundary_69(self):
        """测试边界值 69（medium）。"""
        # 69 should be 'medium' (not high)
        result = self.calc.calculate(
            "超声-001",
            failure_score=0.69,
            urgency_score=0.69,
            impact_score=0.69,
        )
        assert result["priority_score"] == 69.0
        assert result["risk_level"] == "medium"

    def test_calculate_boundary_39(self):
        """测试边界值 39（low）。"""
        result = self.calc.calculate(
            "腔镜-001",
            failure_score=0.39,
            urgency_score=0.39,
            impact_score=0.39,
        )
        assert result["priority_score"] == 39.0
        assert result["risk_level"] == "low"

    def test_calculate_zero_scores(self):
        """测试所有评分为零的情况。"""
        result = self.calc.calculate(
            "麻醉机-001",
            failure_score=0.0,
            urgency_score=0.0,
            impact_score=0.0,
        )
        assert result["priority_score"] == 0.0
        assert result["risk_level"] == "low"

    def test_calculate_custom_weights(self):
        """测试自定义权重。"""
        calc_custom = PriorityCalculator(
            weights={"failure": 0.5, "urgency": 0.3, "impact": 0.2}
        )
        result = calc_custom.calculate(
            "CT-003",
            failure_score=0.8,
            urgency_score=0.6,
            impact_score=0.5,
        )
        # (0.8*0.5 + 0.6*0.3 + 0.5*0.2) * 100 = (0.4+0.18+0.1)*100 = 68.0
        assert result["priority_score"] == 68.0

    def test_calculate_weights_must_sum_to_one(self):
        """测试权重必须之和为1。"""
        with pytest.raises(ValueError, match="Weights must sum to 1.0"):
            PriorityCalculator(weights={"failure": 0.5, "urgency": 0.5, "impact": 0.5})

    def test_calculate_batch(self):
        """测试批量计算。"""
        scores = [
            {"device_id": "CT-001", "failure_score": 0.8, "urgency_score": 0.6, "impact_score": 0.5},
            {"device_id": "MRI-001", "failure_score": 0.9, "urgency_score": 0.9, "impact_score": 0.9},
            {"device_id": "超声-001", "failure_score": 0.1, "urgency_score": 0.0, "impact_score": 0.2},
        ]
        results = self.calc.calculate_batch(scores)

        assert len(results) == 3
        # Should be sorted by priority_score descending
        assert results[0]["device_id"] == "MRI-001"  # 90.0
        assert results[1]["device_id"] == "CT-001"    # 65.0
        assert results[2]["device_id"] == "超声-001"  # 10.0

        # Verify scores
        assert results[0]["priority_score"] == 90.0
        assert results[1]["priority_score"] == 65.0
        assert results[2]["priority_score"] == 10.0

    def test_calculate_batch_empty(self):
        """测试空批量计算。"""
        results = self.calc.calculate_batch([])
        assert len(results) == 0

    def test_rounding_precision(self):
        """测试分数四舍五入精度。"""
        result = self.calc.calculate(
            "TEST-001",
            failure_score=0.333,
            urgency_score=0.333,
            impact_score=0.333,
        )
        # (0.333*0.4 + 0.333*0.3 + 0.333*0.3) * 100 = 0.333*100 = 33.3
        assert result["priority_score"] == 33.3
        assert result["failure_score"] == 0.333
        assert result["urgency_score"] == 0.333
        assert result["impact_score"] == 0.333
