"""实时数据相关API路由处理函数。"""

from flask import request

from .response import error_response, success_response


def register_realtime_routes(app, adapters, engines):
    """注册实时数据相关的API路由。

    Args:
        app: Flask应用实例。
        adapters: 数据适配器字典。
        engines: 引擎字典。
    """
    sensor_adapter = adapters.get("sensor_adapter")
    detection_engine = engines.get("detection_engine")

    @app.route("/api/realtime/sensor", methods=["POST"])
    def receive_realtime_sensor():
        """接收实时传感器数据。

        Request body:
            JSON array of sensor readings:
            [{
                "device_id": "CT-001",
                "temperature": 36.5,
                "pressure": 101.3,
                "power_draw": 80000,
                "vibration": 0.5,
                "timestamp": "2024-01-01T12:00:00"
            }]

        Returns:
            确认信息。
        """
        try:
            data = request.get_json()

            if not isinstance(data, list):
                data = [data]

            received_count = 0
            for reading in data:
                device_id = reading.get("device_id")
                if device_id:
                    # 在真实环境中，这里会将数据写入时序数据库
                    # 或触发实时检测流程
                    received_count += 1

            return success_response({
                "received": received_count,
                "message": "Sensor data received",
            })
        except Exception as e:
            return error_response(str(e), "INTERNAL_ERROR"), 500