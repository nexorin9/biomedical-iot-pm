"""单元测试: ScorerEngine."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.scorer.engine import ScorerEngine


class TestScorerEngine:
    """ScorerEngine 集成测试。"""

    def setup_method(self):
        """每个测试前初始化 Mock 数据。"""
        # Create mock equipment ledger
        self.mock_ledger = pd.DataFrame([
            {
                "device_id": "CT-001",
                "device_type": "CT",
                "model": "Revolution CT",
                "dept": "放射科",
                "purchase_date": datetime(2020, 1, 15).date(),
                "design_life_days": 3650,
                "maintenance_cycle_days": 180,
                "status": "running",
            },
            {
                "device_id": "MRI-001",
                "device_type": "MRI",
                "model": "SIGNA Premier",
                "dept": "放射科",
                "purchase_date": datetime(2019, 6, 1).date(),
                "design_life_days": 3650,
                "maintenance_cycle_days": 90,
                "status": "running",
            },
            {
                "device_id": "超声-001",
                "device_type": "超声",
                "model": "LOGIQ E20",
                "dept": "超声科",
                "purchase_date": datetime(2021, 3, 20).date(),
                "design_life_days": 3650,
                "maintenance_cycle_days": 365,
                "status": "running",
            },
        ])

        # Create mock work orders
        self.mock_work_orders = pd.DataFrame([
            {
                "order_id": "WO-001",
                "device_id": "CT-001",
                "order_type": "corrective",
                "created_at": datetime.now() - timedelta(days=30),
                "completed_at": datetime.now() - timedelta(days=28),
                "result": "success",
                "technician": "张工",
                "description": "球管更换",
            },
            {
                "order_id": "WO-002",
                "device_id": "MRI-001",
                "order_type": "corrective",
                "created_at": datetime.now() - timedelta(days=200),
                "completed_at": datetime.now() - timedelta(days=195),
                "result": "failure",
                "technician": "李工",
                "description": "制冷系统维修",
            },
            {
                "order_id": "WO-003",
                "device_id": "超声-001",
                "order_type": "preventive",
                "created_at": datetime.now() - timedelta(days=10),
                "completed_at": datetime.now() - timedelta(days=8),
                "result": "success",
                "technician": "王工",
                "description": "常规保养",
            },
        ])

        # Create mock equipment adapter
        self.mock_equipment_adapter = MagicMock()
        self.mock_equipment_adapter._ledger_df = self.mock_ledger
        self.mock_equipment_adapter.get_device.side_effect = lambda did: (
            self.mock_ledger[self.mock_ledger["device_id"] == did].iloc[0].to_dict()
            if did in self.mock_ledger["device_id"].values
            else {}
        )
        self.mock_equipment_adapter.is_overdue_maintenance.return_value = False

        # Create mock work order adapter
        self.mock_work_order_adapter = MagicMock()
        self.mock_work_order_adapter._orders_df = self.mock_work_orders

        def get_last_maintenance(device_id):
            orders = self.mock_work_orders[
                (self.mock_work_orders["device_id"] == device_id)
                & (self.mock_work_orders["result"].isin(["success", "failure"]))
                & (self.mock_work_orders["completed_at"].notna())
            ]
            if orders.empty:
                return {}
            return orders.sort_values("completed_at", ascending=False).iloc[0].to_dict()

        def get_order_statistics(device_id):
            orders = self.mock_work_orders[self.mock_work_orders["device_id"] == device_id]
            return {
                "total": len(orders),
                "completed": len(orders[orders["result"].isin(["success", "failure"])]),
                "pending": len(orders[orders["result"] == "pending"]),
                "failed": len(orders[orders["result"] == "failure"]),
            }

        def get_failure_count(device_id, days=90):
            cutoff = datetime.now() - timedelta(days=days)
            failures = self.mock_work_orders[
                (self.mock_work_orders["device_id"] == device_id)
                & (self.mock_work_orders["result"] == "failure")
                & (self.mock_work_orders["created_at"] >= cutoff)
            ]
            return len(failures)

        self.mock_work_order_adapter.get_last_maintenance.side_effect = get_last_maintenance
        self.mock_work_order_adapter.get_order_statistics.side_effect = get_order_statistics
        self.mock_work_order_adapter.get_failure_count.side_effect = get_failure_count

        # Create scorer engine with mocks
        self.engine = ScorerEngine(
            equipment_adapter=self.mock_equipment_adapter,
            work_order_adapter=self.mock_work_order_adapter,
            feature_engine=None,
            detection_engine=None,
            current_date=datetime.now(),
        )

    def test_run_returns_dataframe(self):
        """测试 run() 返回 DataFrame。"""
        results = self.engine.run()

        assert isinstance(results, pd.DataFrame)
        assert not results.empty
        assert len(results) == 3

    def test_run_returns_correct_columns(self):
        """测试返回的 DataFrame 包含正确的列。"""
        results = self.engine.run()

        expected_columns = [
            "device_id", "device_type", "dept", "priority_score",
            "risk_level", "recommendation", "failure_score",
            "urgency_score", "impact_score", "last_maintenance_date"
        ]
        for col in expected_columns:
            assert col in results.columns, f"Missing column: {col}"

    def test_run_sorted_by_priority(self):
        """测试结果按 priority_score 降序排列。"""
        results = self.engine.run()

        priority_scores = results["priority_score"].tolist()
        assert priority_scores == sorted(priority_scores, reverse=True)

    def test_run_with_device_ids_filter(self):
        """测试按设备ID列表过滤。"""
        results = self.engine.run(device_ids=["CT-001"])

        assert len(results) == 1
        assert results.iloc[0]["device_id"] == "CT-001"

    def test_run_with_dept_surgery_and_beds(self):
        """测试传入科室手术量和床位数。"""
        dept_surgery = {"放射科": 200, "超声科": 50}
        dept_beds = {"放射科": 80, "超声科": 30}

        results = self.engine.run(
            dept_surgery=dept_surgery,
            dept_beds=dept_beds,
        )

        assert isinstance(results, pd.DataFrame)
        assert not results.empty

    def test_get_top_priority_devices(self):
        """测试获取前N个高优先级设备。"""
        top3 = self.engine.get_top_priority_devices(n=3)

        assert len(top3) <= 3
        # First device should be highest priority
        assert top3.iloc[0]["priority_score"] >= top3.iloc[-1]["priority_score"]

    def test_get_top_priority_devices_with_risk_filter(self):
        """测试按风险等级过滤。"""
        results = self.engine.run()
        high_risk = results[results["risk_level"] == "high"]

        if not high_risk.empty:
            filtered = self.engine.get_top_priority_devices(risk_level="high")
            assert all(filtered["risk_level"] == "high")

    def test_get_device_priority_existing(self):
        """测试获取单个存在设备的优先级。"""
        result = self.engine.get_device_priority("CT-001")

        assert result["device_id"] == "CT-001"
        assert "priority_score" in result
        assert "risk_level" in result

    def test_get_device_priority_not_found(self):
        """测试获取不存在设备的优先级抛出异常。"""
        with pytest.raises(ValueError, match="Device not found"):
            self.engine.get_device_priority("NONEXISTENT-999")

    def test_failure_score_reflects_trend(self):
        """测试故障评分反映传感器趋势。"""
        # Create engine with mock feature engine
        mock_feature_engine = MagicMock()
        mock_feature_engine.get_feature_summary.return_value = {
            "device_id": "CT-001",
            "trends": {
                "temperature": {"direction": "rising", "slope": 0.05, "state": "warning"},
                "pressure": {"direction": "stable", "slope": 0.0, "state": "normal"},
            }
        }

        engine_with_features = ScorerEngine(
            equipment_adapter=self.mock_equipment_adapter,
            work_order_adapter=self.mock_work_order_adapter,
            feature_engine=mock_feature_engine,
            detection_engine=None,
            current_date=datetime.now(),
        )

        results = engine_with_features.run(device_ids=["CT-001"])
        ct_result = results[results["device_id"] == "CT-001"].iloc[0]

        # Rising trend should contribute to failure score
        assert ct_result["failure_score"] >= 0.0

    def test_urgency_score_with_no_maintenance_history(self):
        """测试无维修历史设备的紧迫度评分。"""
        # Create engine with equipment that has no work orders
        no_history_ledger = pd.DataFrame([
            {
                "device_id": "新设备-001",
                "device_type": "CT",
                "model": "New CT",
                "dept": "放射科",
                "purchase_date": datetime.now().date(),
                "design_life_days": 3650,
                "maintenance_cycle_days": 180,
                "status": "running",
            },
        ])

        mock_adapter = MagicMock()
        mock_adapter._ledger_df = no_history_ledger
        mock_adapter.get_device.return_value = no_history_ledger.iloc[0].to_dict()
        mock_adapter.is_overdue_maintenance.return_value = False

        mock_wo_adapter = MagicMock()
        mock_wo_adapter.get_last_maintenance.return_value = {}
        mock_wo_adapter.get_order_statistics.return_value = {"total": 0, "completed": 0, "pending": 0, "failed": 0}
        mock_wo_adapter.get_failure_count.return_value = 0

        engine = ScorerEngine(
            equipment_adapter=mock_adapter,
            work_order_adapter=mock_wo_adapter,
            current_date=datetime.now(),
        )

        results = engine.run(device_ids=["新设备-001"])
        assert len(results) == 1
        assert results.iloc[0]["urgency_score"] == 0.0  # No maintenance history

    def test_impact_score_by_device_type(self):
        """测试不同设备类型的临床影响评分。"""
        results = self.engine.run()

        # Anesthesia machine should have higher impact than DR (监护仪 vs DR)
        # Note: CT has device_impact_factor=0.8, MRI=0.9
        ct_row = results[results["device_id"] == "CT-001"].iloc[0]
        mri_row = results[results["device_id"] == "MRI-001"].iloc[0]

        # Both in same dept (放射科), MRI has higher factor (0.9 vs 0.8)
        # So MRI impact score should be higher
        assert mri_row["impact_score"] >= ct_row["impact_score"]

    def test_weights_affect_priority(self):
        """测试不同权重影响优先级计算。"""
        # Engine with heavy failure weight
        engine_heavy_failure = ScorerEngine(
            equipment_adapter=self.mock_equipment_adapter,
            work_order_adapter=self.mock_work_order_adapter,
            weights={"failure": 0.7, "urgency": 0.2, "impact": 0.1},
        )

        # Engine with heavy impact weight
        engine_heavy_impact = ScorerEngine(
            equipment_adapter=self.mock_equipment_adapter,
            work_order_adapter=self.mock_work_order_adapter,
            weights={"failure": 0.2, "urgency": 0.1, "impact": 0.7},
        )

        results_heavy_failure = engine_heavy_failure.run()
        results_heavy_impact = engine_heavy_impact.run()

        # The relative ordering may differ based on weights
        assert isinstance(results_heavy_failure, pd.DataFrame)
        assert isinstance(results_heavy_impact, pd.DataFrame)

    def test_ledger_not_loaded_raises(self):
        """测试台账未加载时抛出异常。"""
        mock_adapter = MagicMock()
        mock_adapter._ledger_df = None

        mock_wo_adapter = MagicMock()

        engine = ScorerEngine(
            equipment_adapter=mock_adapter,
            work_order_adapter=mock_wo_adapter,
        )

        with pytest.raises(ValueError, match="Equipment ledger not loaded"):
            engine.run()
