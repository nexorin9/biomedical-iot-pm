"""优先级计算器 — 综合故障概率、维修紧迫度、临床影响三个维度计算设备维护优先级。"""

from typing import Optional


class PriorityCalculator:
    """综合三个子评分器计算设备维护优先级。

    优先级分数 = (failure_score * w_failure + urgency_score * w_urgency + impact_score * w_impact) * 100

    风险等级:
    - score >= 70: high
    - score >= 40: medium
    - else: low

    建议操作:
    - high: 立即安排维护
    - medium: 本周内安排
    - low: 按周期安排
    """

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
    ):
        """初始化优先级计算器。

        Args:
            weights: 评分权重字典，键为 'failure'、'urgency'、'impact'。
                     默认: {'failure': 0.4, 'urgency': 0.3, 'impact': 0.3}
        """
        if weights is None:
            weights = {"failure": 0.4, "urgency": 0.3, "impact": 0.3}
        self.weights = weights

        # Validate weights sum to approximately 1.0
        total = sum(weights.values())
        if abs(total - 1.0) > 0.01:
            raise ValueError(f"Weights must sum to 1.0, got {total}")

    def calculate(
        self,
        device_id: str,
        failure_score: float,
        urgency_score: float,
        impact_score: float,
    ) -> dict:
        """计算设备维护优先级。

        Args:
            device_id: 设备唯一标识。
            failure_score: 故障概率评分 (0-1)。
            urgency_score: 维修紧迫度评分 (0-1)。
            impact_score: 临床影响评分 (0-1)。

        Returns:
            包含以下键的字典:
            - device_id: 设备ID
            - priority_score: 优先级分数 (0-100)
            - risk_level: 风险等级 ('high'/'medium'/'low')
            - recommendation: 维护建议
            - failure_score: 原始故障评分
            - urgency_score: 原始紧迫度评分
            - impact_score: 原始影响评分
        """
        w = self.weights

        # Compute weighted priority score
        priority_score = (
            failure_score * w["failure"]
            + urgency_score * w["urgency"]
            + impact_score * w["impact"]
        ) * 100

        priority_score = round(priority_score, 2)

        # Determine risk level
        if priority_score >= 70:
            risk_level = "high"
            recommendation = "立即安排维护"
        elif priority_score >= 40:
            risk_level = "medium"
            recommendation = "本周内安排"
        else:
            risk_level = "low"
            recommendation = "按周期安排"

        return {
            "device_id": device_id,
            "priority_score": priority_score,
            "risk_level": risk_level,
            "recommendation": recommendation,
            "failure_score": round(failure_score, 4),
            "urgency_score": round(urgency_score, 4),
            "impact_score": round(impact_score, 4),
        }

    def calculate_batch(
        self,
        scores: list[dict],
    ) -> list[dict]:
        """批量计算多个设备的优先级。

        Args:
            scores: 列表，每个元素包含 device_id, failure_score, urgency_score, impact_score。

        Returns:
            按 priority_score 降序排列的结果列表。
        """
        results = [
            self.calculate(
                item["device_id"],
                item["failure_score"],
                item["urgency_score"],
                item["impact_score"],
            )
            for item in scores
        ]
        # Sort by priority_score descending
        results.sort(key=lambda x: x["priority_score"], reverse=True)
        return results
