"""评分引擎主类 — 整合故障概率、维修紧迫度、临床影响三个子评分器，输出设备维护优先级清单。"""

from datetime import datetime
from typing import Optional

import pandas as pd

from .clinical_impact import ClinicalImpactScorer
from .failure_probability import FailureProbabilityScorer
from .maintenance_urgency import MaintenanceUrgencyScorer
from .priority_calculator import PriorityCalculator


class ScorerEngine:
    """设备维护优先级评分引擎主类。

    整合三个子评分器：
    - FailureProbabilityScorer: 故障概率评分
    - MaintenanceUrgencyScorer: 维修紧迫度评分
    - ClinicalImpactScorer: 临床影响评分

    输出按优先级降序排列的设备维护清单。
    """

    def __init__(
        self,
        equipment_adapter,
        work_order_adapter,
        feature_engine=None,
        detection_engine=None,
        weights: Optional[dict[str, float]] = None,
        clinical_impact_factors: Optional[dict[str, float]] = None,
        current_date: Optional[datetime] = None,
    ):
        """初始化评分引擎。

        Args:
            equipment_adapter: EquipmentLedgerAdapter 实例，已加载台账数据。
            work_order_adapter: WorkOrderAdapter 实例，已加载工单数据。
            feature_engine: FeatureEngine 实例（可选），用于获取传感器特征。
            detection_engine: DetectionEngine 实例（可选），用于获取异常事件。
            weights: 优先级权重，默认为 {'failure': 0.4, 'urgency': 0.3, 'impact': 0.3}。
            clinical_impact_factors: 设备影响系数覆盖字典。
            current_date: 参考日期，默认为当前时间。
        """
        self.equipment_adapter = equipment_adapter
        self.work_order_adapter = work_order_adapter
        self.feature_engine = feature_engine
        self.detection_engine = detection_engine
        self.current_date = current_date or datetime.now()

        # Initialize sub-scorers
        self.failure_scorer = FailureProbabilityScorer()
        self.urgency_scorer = MaintenanceUrgencyScorer()
        self.impact_scorer = ClinicalImpactScorer(
            device_impact_factors=clinical_impact_factors
        )
        self.priority_calculator = PriorityCalculator(weights=weights)

        # Cached data
        self._ledger_df: Optional[pd.DataFrame] = None
        self._work_orders_df: Optional[pd.DataFrame] = None

    def run(
        self,
        device_ids: Optional[list[str]] = None,
        dept_surgery: Optional[dict[str, int]] = None,
        dept_beds: Optional[dict[str, int]] = None,
    ) -> pd.DataFrame:
        """运行评分引擎，生成设备维护优先级清单。

        Args:
            device_ids: 要评分的设备ID列表，None 表示全部设备。
            dept_surgery: 科室月均手术量字典，key 为 dept 名称，value 为手术量。
                         默认为全 100。
            dept_beds: 科室床位数字典，key 为 dept 名称，value 为床位数。
                       默认为全 50。

        Returns:
            按 priority_score 降序排列的 DataFrame，包含列：
            device_id, device_type, dept, priority_score, risk_level,
            recommendation, failure_score, urgency_score, impact_score,
            last_maintenance_date
        """
        # Load equipment ledger
        if self._ledger_df is None:
            self._ledger_df = self.equipment_adapter._ledger_df

        if self._ledger_df is None:
            raise ValueError("Equipment ledger not loaded. Call load() on adapter first.")

        # Filter by device_ids if provided
        devices_df = self._ledger_df
        if device_ids is not None:
            devices_df = devices_df[devices_df["device_id"].isin(device_ids)]

        # Default dept data
        if dept_surgery is None:
            dept_surgery = {}
        if dept_beds is None:
            dept_beds = {}

        # Get default values for missing dept data
        default_surgery = 100
        default_beds = 50

        results = []

        for _, device_row in devices_df.iterrows():
            device_id = device_row["device_id"]
            device_type = device_row["device_type"]
            dept = device_row["dept"]
            maintenance_cycle_days = device_row["maintenance_cycle_days"]

            # 1. Get failure score
            failure_score, sensor_trend = self._get_failure_score(device_id, device_type)

            # 2. Get urgency score
            urgency_score, last_maintenance_date = self._get_urgency_score(
                device_id, maintenance_cycle_days
            )

            # 3. Get impact score
            impact_score = self._get_impact_score(
                device_id, device_type, dept, dept_surgery, dept_beds,
                default_surgery, default_beds
            )

            # 4. Calculate priority
            priority_result = self.priority_calculator.calculate(
                device_id, failure_score, urgency_score, impact_score
            )

            results.append({
                "device_id": device_id,
                "device_type": device_type,
                "dept": dept,
                "priority_score": priority_result["priority_score"],
                "risk_level": priority_result["risk_level"],
                "recommendation": priority_result["recommendation"],
                "failure_score": priority_result["failure_score"],
                "urgency_score": priority_result["urgency_score"],
                "impact_score": priority_result["impact_score"],
                "last_maintenance_date": last_maintenance_date,
            })

        # Create DataFrame and sort by priority_score descending
        results_df = pd.DataFrame(results)
        if not results_df.empty:
            results_df = results_df.sort_values(
                "priority_score", ascending=False
            ).reset_index(drop=True)

        return results_df

    def _get_failure_score(
        self, device_id: str, device_type: str
    ) -> tuple[float, dict]:
        """获取设备的故障概率评分。

        Args:
            device_id: 设备ID。
            device_type: 设备类型。

        Returns:
            (failure_score, sensor_trend) 元组。
        """
        # Try to get sensor trend from feature engine
        sensor_trend = {"direction": "stable", "slope": 0.0, "sensor_col": None}

        if self.feature_engine is not None:
            try:
                feature_summary = self.feature_engine.get_feature_summary(device_id)
                if feature_summary and "trends" in feature_summary:
                    trends = feature_summary["trends"]
                    # Get the worst trend (highest slope)
                    worst_trend = None
                    max_slope = -999
                    worst_sensor = None
                    for sensor_col, trend_info in trends.items():
                        slope = trend_info.get("slope", 0.0)
                        if slope > max_slope:
                            max_slope = slope
                            worst_trend = trend_info
                            worst_sensor = sensor_col

                    if worst_trend is not None:
                        sensor_trend = {
                            "direction": worst_trend.get("direction", "stable"),
                            "slope": worst_trend.get("slope", 0.0),
                            "sensor_col": worst_sensor,
                        }
            except Exception:
                pass

        # Get anomaly events from detection engine
        anomaly_events = []
        if self.detection_engine is not None:
            try:
                active_alerts = self.detection_engine.get_active_alerts(
                    device_id=device_id, hours=30
                )
                anomaly_events = [
                    {"timestamp": alert.get("start_time"), "severity": alert.get("severity")}
                    for alert in active_alerts
                ]
            except Exception:
                pass

        # Get maintenance history
        maintenance_history = self._get_maintenance_history(device_id)

        # Calculate failure score
        failure_score = self.failure_scorer.score(
            device_id, sensor_trend, anomaly_events, maintenance_history
        )

        return failure_score, sensor_trend

    def _get_urgency_score(
        self, device_id: str, maintenance_cycle_days: int
    ) -> tuple[float, Optional[datetime]]:
        """获取设备的维修紧迫度评分。

        Args:
            device_id: 设备ID。
            maintenance_cycle_days: 维保周期天数。

        Returns:
            (urgency_score, last_maintenance_date) 元组。
        """
        try:
            last_order = self.work_order_adapter.get_last_maintenance(device_id)
            if last_order:
                last_maintenance_date = last_order.get("completed_at")
                if isinstance(last_maintenance_date, pd.Timestamp):
                    last_maintenance_date = last_maintenance_date.to_pydatetime()
                elif not isinstance(last_maintenance_date, datetime):
                    last_maintenance_date = None

                if last_maintenance_date is not None:
                    urgency_score = self.urgency_scorer.score(
                        device_id,
                        last_maintenance_date,
                        maintenance_cycle_days,
                        self.current_date,
                    )
                    return urgency_score, last_maintenance_date
        except Exception:
            pass

        # Fallback: use equipment purchase date as proxy
        try:
            device = self.equipment_adapter.get_device(device_id)
            purchase_date = device.get("purchase_date")
            if purchase_date:
                if isinstance(purchase_date, str):
                    purchase_date = datetime.strptime(purchase_date, "%Y-%m-%d")
                elif isinstance(purchase_date, datetime):
                    pass
                else:
                    purchase_date = None

                if purchase_date is not None:
                    urgency_score = self.urgency_scorer.score(
                        device_id,
                        purchase_date,
                        maintenance_cycle_days,
                        self.current_date,
                    )
                    return urgency_score, purchase_date
        except Exception:
            pass

        # No maintenance data available
        return 0.0, None

    def _get_impact_score(
        self,
        device_id: str,
        device_type: str,
        dept: str,
        dept_surgery: dict[str, int],
        dept_beds: dict[str, int],
        default_surgery: int,
        default_beds: int,
    ) -> float:
        """获取设备的临床影响评分。

        Args:
            device_id: 设备ID。
            device_type: 设备类型。
            dept: 科室名称。
            dept_surgery: 科室月均手术量字典。
            dept_beds: 科室床位数字典。
            default_surgery: 手术量默认值。
            default_beds: 床位数默认值。

        Returns:
            临床影响评分 (0-1)。
        """
        monthly_surgery = dept_surgery.get(dept, default_surgery)
        beds = dept_beds.get(dept, default_beds)

        return self.impact_scorer.score(
            device_id, device_type, monthly_surgery, beds
        )

    def _get_maintenance_history(self, device_id: str) -> dict:
        """获取设备的维修历史。

        Args:
            device_id: 设备ID。

        Returns:
            维修历史字典，包含 is_overdue, failure_count_180d 等字段。
        """
        try:
            stats = self.work_order_adapter.get_order_statistics(device_id)
            is_overdue = self.equipment_adapter.is_overdue_maintenance(device_id)
            failure_count_180d = self.work_order_adapter.get_failure_count(device_id, days=180)

            return {
                "is_overdue": is_overdue,
                "failure_count_180d": failure_count_180d,
            }
        except Exception:
            return {"is_overdue": False, "failure_count_180d": 0}

    def get_top_priority_devices(
        self,
        n: int = 10,
        risk_level: Optional[str] = None,
    ) -> pd.DataFrame:
        """获取前N个最高优先级设备。

        Args:
            n: 返回设备数量，默认10。
            risk_level: 可选的风险等级过滤 ('high'/'medium'/'low')。

        Returns:
            设备优先级 DataFrame。
        """
        results_df = self.run()

        if risk_level is not None:
            results_df = results_df[results_df["risk_level"] == risk_level]

        return results_df.head(n)

    def get_device_priority(self, device_id: str) -> dict:
        """获取单个设备的优先级详情。

        Args:
            device_id: 设备ID。

        Returns:
            包含优先级详情的字典。
        """
        results_df = self.run(device_ids=[device_id])
        if results_df.empty:
            raise ValueError(f"Device not found: {device_id}")

        row = results_df.iloc[0]
        return row.to_dict()
