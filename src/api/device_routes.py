"""设备相关API路由处理函数。"""

from datetime import datetime
from typing import Optional

from flask import request

from .response import error_response, success_response


def register_device_routes(app, adapters, engines):
    """注册设备相关的API路由。

    Args:
        app: Flask应用实例。
        adapters: 数据适配器字典，包含 equipment_adapter, sensor_adapter, work_order_adapter。
        engines: 引擎字典，包含 feature_engine, detection_engine, scorer_engine。
    """
    equipment_adapter = adapters.get("equipment_adapter")
    sensor_adapter = adapters.get("sensor_adapter")
    work_order_adapter = adapters.get("work_order_adapter")
    feature_engine = engines.get("feature_engine")
    detection_engine = engines.get("detection_engine")
    scorer_engine = engines.get("scorer_engine")

    # GET /api/devices - 返回所有设备基本信息列表
    @app.route("/api/devices", methods=["GET"])
    def get_devices():
        """获取所有设备基本信息列表。

        Returns:
            设备列表，每条包含 device_id, device_type, dept, status, purchase_date。
        """
        try:
            if equipment_adapter is None or equipment_adapter._ledger_df is None:
                return error_response("Equipment ledger not loaded", "NOT_LOADED"), 500

            ledger_df = equipment_adapter._ledger_df

            devices = []
            for _, row in ledger_df.iterrows():
                purchase_date = row.get("purchase_date")
                if purchase_date:
                    if hasattr(purchase_date, "isoformat"):
                        purchase_date = purchase_date.isoformat()
                    else:
                        purchase_date = str(purchase_date)

                devices.append({
                    "device_id": row.get("device_id"),
                    "device_type": row.get("device_type"),
                    "dept": row.get("dept"),
                    "status": row.get("status"),
                    "purchase_date": purchase_date,
                })

            return success_response(devices)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    # GET /api/device/<device_id> - 返回单台设备详细信息
    @app.route("/api/device/<device_id>", methods=["GET"])
    def get_device(device_id: str):
        """获取单台设备详细信息。

        Args:
            device_id: 设备ID。

        Returns:
            设备详细信息，包含基本信息、当前状态、告警计数摘要、传感器最新读数。
        """
        try:
            if equipment_adapter is None or equipment_adapter._ledger_df is None:
                return error_response("Equipment ledger not loaded", "NOT_LOADED"), 500

            # 获取设备基本信息
            try:
                device_info = equipment_adapter.get_device(device_id)
            except ValueError:
                return error_response(f"Device not found: {device_id}", "NOT_FOUND"), 404

            # 获取传感器最新读数
            latest_reading = None
            try:
                if sensor_adapter is not None:
                    latest_reading = sensor_adapter.get_latest_reading(
                        device_id, sensor_adapter.sensor_dir
                    )
            except Exception:
                pass

            # 获取告警统计
            alert_count = {"critical": 0, "warning": 0, "info": 0}
            try:
                if detection_engine is not None:
                    active_alerts = detection_engine.get_active_alerts(
                        device_id=device_id, hours=24 * 7
                    )
                    for alert in active_alerts:
                        severity = alert.get("severity", "info")
                        if severity in alert_count:
                            alert_count[severity] += 1
            except Exception:
                pass

            # 获取当前状态
            current_state = "unknown"
            try:
                if feature_engine is not None:
                    summary = feature_engine.get_feature_summary(device_id)
                    current_state = summary.get("state", "unknown")
            except Exception:
                pass

            # 格式化响应数据
            purchase_date = device_info.get("purchase_date")
            if purchase_date:
                if hasattr(purchase_date, "isoformat"):
                    purchase_date = purchase_date.isoformat()
                else:
                    purchase_date = str(purchase_date)

            response_data = {
                "device_id": device_info.get("device_id"),
                "device_type": device_info.get("device_type"),
                "model": device_info.get("model"),
                "dept": device_info.get("dept"),
                "status": device_info.get("status"),
                "purchase_date": purchase_date,
                "maintenance_cycle_days": device_info.get("maintenance_cycle_days"),
                "current_state": current_state,
                "alert_counts_7d": alert_count,
                "latest_reading": latest_reading,
            }

            return success_response(response_data)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    # GET /api/device/<device_id>/features - 返回指定时间范围传感器特征数据
    @app.route("/api/device/<device_id>/features", methods=["GET"])
    def get_device_features(device_id: str):
        """获取设备传感器特征数据。

        Query params:
            start: 开始时间（ISO格式）。
            end: 结束时间（ISO格式）。

        Args:
            device_id: 设备ID。

        Returns:
            特征数据列表。
        """
        try:
            start_str = request.args.get("start")
            end_str = request.args.get("end")

            start_date = None
            end_date = None

            if start_str:
                try:
                    start_date = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                except ValueError:
                    return error_response("Invalid start date format", "INVALID_PARAM"), 400

            if end_str:
                try:
                    end_date = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
                except ValueError:
                    return error_response("Invalid end date format", "INVALID_PARAM"), 400

            # 检查设备是否存在
            if equipment_adapter is not None and equipment_adapter._ledger_df is not None:
                try:
                    equipment_adapter.get_device(device_id)
                except ValueError:
                    return error_response(f"Device not found: {device_id}", "NOT_FOUND"), 404

            # 获取特征数据
            features_data = []

            if feature_engine is not None and sensor_adapter is not None:
                try:
                    features_df = feature_engine.run_single(
                        device_id, sensor_adapter, equipment_adapter, start_date, end_date
                    )

                    if features_df is not None and not features_df.empty:
                        # 重置索引获取timestamp列
                        features_df = features_df.reset_index()
                        if "timestamp" in features_df.columns:
                            features_df["timestamp"] = features_df["timestamp"].apply(
                                lambda x: x.isoformat() if hasattr(x, "isoformat") else str(x)
                            )
                        features_data = features_df.to_dict(orient="records")
                except Exception as e:
                    return error_response(f"Error extracting features: {str(e)}", "INTERNAL_ERROR"), 500
            else:
                return error_response("Feature engine not available", "NOT_AVAILABLE"), 503

            return success_response(features_data)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    # GET /api/device/<device_id>/history - 返回近N天的状态变化历史
    @app.route("/api/device/<device_id>/history", methods=["GET"])
    def get_device_history(device_id: str):
        """获取设备状态变化历史。

        Query params:
            days: 天数（默认30）。

        Args:
            device_id: 设备ID。

        Returns:
            状态变化历史列表。
        """
        try:
            days = request.args.get("days", 30, type=int)

            if days <= 0 or days > 365:
                return error_response("Days must be between 1 and 365", "INVALID_PARAM"), 400

            # 检查设备是否存在
            if equipment_adapter is not None and equipment_adapter._ledger_df is not None:
                try:
                    equipment_adapter.get_device(device_id)
                except ValueError:
                    return error_response(f"Device not found: {device_id}", "NOT_FOUND"), 404

            # 获取状态变化历史
            history_data = []

            if feature_engine is not None:
                try:
                    summary = feature_engine.get_feature_summary(device_id)
                    if summary:
                        # 构建状态历史记录
                        timestamp = summary.get("timestamp")
                        if timestamp:
                            if hasattr(timestamp, "isoformat"):
                                timestamp = timestamp.isoformat()
                            elif isinstance(timestamp, str) and "T" in timestamp:
                                # Already ISO format
                                pass
                            else:
                                timestamp = str(timestamp)

                            history_data.append({
                                "timestamp": timestamp,
                                "state": summary.get("state", "unknown"),
                                "device_id": device_id,
                            })
                except Exception as e:
                    return error_response(f"Error getting history: {str(e)}", "INTERNAL_ERROR"), 500
            else:
                return error_response("Feature engine not available", "NOT_AVAILABLE"), 503

            return success_response(history_data)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500

    # GET /api/stats - 返回系统统计
    @app.route("/api/stats", methods=["GET"])
    def get_stats():
        """获取系统统计信息。

        Returns:
            设备总数、告警统计等。
        """
        try:
            stats = {
                "total_devices": 0,
                "active_alerts": {"total": 0, "critical": 0, "warning": 0, "info": 0},
                "device_status": {"running": 0, "maintenance": 0, "idle": 0},
            }

            # 设备统计
            if equipment_adapter is not None and equipment_adapter._ledger_df is not None:
                ledger_df = equipment_adapter._ledger_df
                stats["total_devices"] = len(ledger_df)

                # 状态分布
                status_counts = ledger_df["status"].value_counts().to_dict()
                stats["device_status"]["running"] = status_counts.get("running", 0)
                stats["device_status"]["maintenance"] = status_counts.get("maintenance", 0)
                stats["device_status"]["idle"] = status_counts.get("idle", 0)

            # 告警统计
            if detection_engine is not None:
                summary = detection_engine.get_alerts_summary()
                stats["active_alerts"] = summary

            return success_response(stats)
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500
