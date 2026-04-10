"""维护建议相关API路由处理函数。"""

from flask import request

from .response import error_response, success_response


def register_recommendation_routes(app, adapters, engines):
    """注册维护建议相关的API路由。

    Args:
        app: Flask应用实例。
        adapters: 数据适配器字典。
        engines: 引擎字典。
    """
    scorer_engine = engines.get("scorer_engine")
    equipment_adapter = adapters.get("equipment_adapter")

    @app.route("/api/recommendations", methods=["GET"])
    def get_recommendations():
        """获取维护优先级建议列表。

        Query params:
            top: 返回前N条，默认为全部。

        Returns:
            维护建议列表，按优先级降序排列。
        """
        try:
            top = request.args.get("top", type=int, default=None)

            if scorer_engine is None:
                return error_response("Scorer engine not available", "NOT_AVAILABLE"), 503

            # 运行评分
            try:
                recommendations_df = scorer_engine.run()
            except Exception as e:
                return error_response(f"Error running scorer: {str(e)}", "INTERNAL_ERROR"), 500

            if recommendations_df is None or recommendations_df.empty:
                return success_response([])

            # 格式化输出
            recommendations = []
            for _, row in recommendations_df.iterrows():
                last_maint = row.get("last_maintenance_date")
                if last_maint is not None:
                    if hasattr(last_maint, "isoformat"):
                        last_maint = last_maint.isoformat()
                    else:
                        last_maint = str(last_maint)

                recommendations.append({
                    "device_id": row.get("device_id"),
                    "device_type": row.get("device_type"),
                    "priority_score": row.get("priority_score"),
                    "risk_level": row.get("risk_level"),
                    "failure_prob": row.get("failure_score"),
                    "urgency_score": row.get("urgency_score"),
                    "impact_score": row.get("impact_score"),
                    "recommendation": row.get("recommendation"),
                    "last_maintenance_date": last_maint,
                })

            # 限制返回数量
            if top is not None and top > 0:
                recommendations = recommendations[:top]

            return success_response(recommendations)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    @app.route("/api/device/<device_id>/diagnose", methods=["GET"])
    def get_device_diagnosis(device_id: str):
        """获取设备详细诊断报告。

        Args:
            device_id: 设备ID。

        Returns:
            设备诊断报告。
        """
        try:
            if scorer_engine is None or equipment_adapter is None:
                return error_response("Engines not available", "NOT_AVAILABLE"), 503

            # 检查设备是否存在
            try:
                device_info = equipment_adapter.get_device(device_id)
            except ValueError:
                return error_response(f"Device not found: {device_id}", "NOT_FOUND"), 404

            # 获取设备优先级详情
            try:
                priority_detail = scorer_engine.get_device_priority(device_id)
            except ValueError:
                return error_response(f"Device priority not found: {device_id}", "NOT_FOUND"), 404

            # 获取故障预测
            failure_score, sensor_trend = scorer_engine._get_failure_score(
                device_id, device_info.get("device_type")
            )

            # 估算故障时间
            failure_horizon = "unknown"
            try:
                from scorer.failure_probability import FailureProbabilityScorer
                fps = FailureProbabilityScorer()
                horizon_days = fps.get_failure_horizon_days(failure_score)
                failure_horizon = f"约{horizon_days}天"
            except Exception:
                pass

            # 获取异常指标
            anomaly_indicators = []
            detection_engine = engines.get("detection_engine")
            if detection_engine is not None:
                try:
                    alerts = detection_engine.get_active_alerts(device_id=device_id, hours=24 * 7)
                    for alert in alerts[:5]:  # 最多5条
                        start_time = alert.get("start_time")
                        if hasattr(start_time, "isoformat"):
                            start_time = start_time.isoformat()

                        anomaly_indicators.append({
                            "sensor": alert.get("sensor_col"),
                            "severity": alert.get("severity"),
                            "start_time": start_time,
                            "excess_ratio": alert.get("max_excess_ratio", 0.0),
                        })
                except Exception:
                    pass

            # 获取历史工单摘要
            work_order_adapter = adapters.get("work_order_adapter")
            workorder_summary = {}
            if work_order_adapter is not None:
                try:
                    stats = work_order_adapter.get_order_statistics(device_id)
                    workorder_summary = stats
                except Exception:
                    pass

            # 构建诊断报告
            diagnosis = {
                "device_id": device_id,
                "device_type": device_info.get("device_type"),
                "current_state": priority_detail.get("risk_level", "unknown"),
                "degradation_stage": _estimate_degradation_stage(failure_score),
                "failure_probability": round(failure_score, 4),
                "failure_horizon_estimate": failure_horizon,
                "sensor_trend": sensor_trend,
                "anomaly_indicators": anomaly_indicators,
                "workorder_summary": workorder_summary,
                "maintenance_recommendation": priority_detail.get("recommendation"),
                "priority_score": priority_detail.get("priority_score"),
            }

            return success_response(diagnosis)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500


def _estimate_degradation_stage(failure_score: float) -> str:
    """估算设备衰退阶段。

    Args:
        failure_score: 故障概率评分 (0-1)。

    Returns:
        衰退阶段描述。
    """
    if failure_score < 0.3:
        return "正常运行"
    elif failure_score < 0.5:
        return "轻度衰退"
    elif failure_score < 0.7:
        return "中度衰退"
    else:
        return "严重衰退"