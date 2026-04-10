"""告警相关API路由处理函数。"""

from datetime import datetime

from flask import request

from .response import error_response, success_response


def register_alert_routes(app, adapters, engines):
    """注册告警相关的API路由。

    Args:
        app: Flask应用实例。
        adapters: 数据适配器字典。
        engines: 引擎字典。
    """
    detection_engine = engines.get("detection_engine")
    sensor_adapter = adapters.get("sensor_adapter")
    equipment_adapter = adapters.get("equipment_adapter")

    @app.route("/api/alerts", methods=["GET"])
    def get_alerts():
        """获取活跃告警列表。

        Query params:
            severity: 过滤严重等级 (critical/warning/info)。
            hours: 时间范围（小时），默认24。
            device_id: 可选的设备ID过滤。

        Returns:
            告警列表。
        """
        try:
            severity = request.args.get("severity")
            hours = request.args.get("hours", 24, type=int)
            device_id = request.args.get("device_id")

            if detection_engine is None:
                return error_response("Detection engine not available", "NOT_AVAILABLE"), 503

            # 运行检测以更新告警
            try:
                if sensor_adapter is not None and equipment_adapter is not None:
                    import pandas as pd
                    from feature_engine.engine import FeatureEngine

                    feature_engine = FeatureEngine()
                    device_ids = equipment_adapter._ledger_df["device_id"].tolist() if equipment_adapter._ledger_df is not None else []

                    if device_ids:
                        # 加载传感器数据
                        end_date = datetime.now()
                        start_date = end_date - pd.Timedelta(days=7)

                        features_df = feature_engine.run_all(
                            equipment_adapter,
                            sensor_adapter,
                            device_ids,
                            start_date,
                            end_date,
                            save_features=False,
                        )

                        if not features_df.empty:
                            detection_engine.run(features_df)
            except Exception as e:
                print(f"[API] Warning: Detection run error: {e}")

            # 获取告警
            alerts = detection_engine.get_active_alerts(
                severity=severity,
                hours=hours,
                device_id=device_id,
            )

            # 格式化告警数据
            formatted_alerts = []
            for alert in alerts:
                start_time = alert.get("start_time")
                end_time = alert.get("end_time")

                if hasattr(start_time, "isoformat"):
                    start_time = start_time.isoformat()
                if hasattr(end_time, "isoformat"):
                    end_time = end_time.isoformat()

                formatted_alerts.append({
                    "alert_id": f"{alert.get('device_id')}_{alert.get('sensor_col')}_{alert.get('start_time')}",
                    "device_id": alert.get("device_id"),
                    "sensor_col": alert.get("sensor_col"),
                    "severity": alert.get("severity", "info"),
                    "start_time": start_time,
                    "end_time": end_time,
                    "event_count": alert.get("event_count", 1),
                    "max_excess_ratio": alert.get("max_excess_ratio", 0.0),
                })

            return success_response(formatted_alerts)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    @app.route("/api/alerts/<alert_id>", methods=["GET"])
    def get_alert_detail(alert_id: str):
        """获取指定告警详情。

        Args:
            alert_id: 告警ID。

        Returns:
            告警详情。
        """
        try:
            if detection_engine is None:
                return error_response("Detection engine not available", "NOT_AVAILABLE"), 503

            alerts = detection_engine.get_active_alerts(hours=24 * 7)

            # 解析alert_id（格式: device_id_sensor_col_timestamp）
            parts = alert_id.rsplit("_", 2)
            if len(parts) >= 3:
                device_id = parts[0]
                # sensor_col might have underscores
                sensor_col = "_".join(parts[1:-1]) if len(parts) > 2 else parts[1]

                for alert in alerts:
                    if alert.get("device_id") == device_id and alert.get("sensor_col") == sensor_col:
                        start_time = alert.get("start_time")
                        end_time = alert.get("end_time")

                        if hasattr(start_time, "isoformat"):
                            start_time = start_time.isoformat()
                        if hasattr(end_time, "isoformat"):
                            end_time = end_time.isoformat()

                        return success_response({
                            "alert_id": alert_id,
                            "device_id": alert.get("device_id"),
                            "sensor_col": alert.get("sensor_col"),
                            "severity": alert.get("severity", "info"),
                            "start_time": start_time,
                            "end_time": end_time,
                            "event_count": alert.get("event_count", 1),
                            "max_excess_ratio": alert.get("max_excess_ratio", 0.0),
                            "event_types": alert.get("event_types", []),
                        })

            return error_response(f"Alert not found: {alert_id}", "NOT_FOUND"), 404
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    @app.route("/api/alerts/count", methods=["GET"])
    def get_alert_count():
        """获取告警统计。

        Query params:
            today: 如果设置，只统计今天的告警。

        Returns:
            告警统计。
        """
        try:
            today = request.args.get("today", type=bool, default=False)

            if detection_engine is None:
                return error_response("Detection engine not available", "NOT_AVAILABLE"), 503

            hours = 24 if today else 24 * 7
            alerts = detection_engine.get_active_alerts(hours=hours)

            count = {
                "total": len(alerts),
                "critical": 0,
                "warning": 0,
                "info": 0,
            }

            for alert in alerts:
                severity = alert.get("severity", "info")
                if severity in count:
                    count[severity] += 1

            return success_response(count)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500