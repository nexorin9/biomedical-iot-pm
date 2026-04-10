"""Flask API服务器主模块。

提供医疗设备IoT预测性维护预警系统的REST API服务。
"""

import os
import sys
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from .device_routes import register_device_routes
from .alert_routes import register_alert_routes
from .recommendation_routes import register_recommendation_routes
from .realtime_routes import register_realtime_routes
from .response import error_response


def load_config(config_path: str = None) -> dict:
    """加载配置文件。

    Args:
        config_path: 配置文件路径，默认从项目根目录加载config.yaml。

    Returns:
        配置字典。
    """
    if config_path is None:
        config_path = os.path.join(
            os.path.dirname(__file__), "..", "..", "config.yaml"
        )
    config_path = os.path.abspath(config_path)

    if not os.path.exists(config_path):
        print(f"[Config] Warning: Config file not found at {config_path}, using defaults")
        return {}

    try:
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        print(f"[Config] Loaded config from {config_path}")
        return config or {}
    except Exception as e:
        print(f"[Config] Error loading config: {e}, using defaults")
        return {}


def get_config_value(config: dict, key_path: str, default=None):
    """从配置字典中获取嵌套值。

    Args:
        config: 配置字典。
        key_path: 点分隔的键路径，如 'flask.port'。
        default: 默认值。

    Returns:
        配置值或默认值。
    """
    keys = key_path.split(".")
    value = config
    for key in keys:
        if isinstance(value, dict):
            value = value.get(key)
        else:
            return default
        if value is None:
            return default
    return value


def create_app(
    equipment_path: str = None,
    sensor_path: str = None,
    workorder_path: str = None,
    port: int = None,
    host: str = None,
    config_path: str = None,
) -> Flask:
    """创建并配置Flask应用。

    Args:
        equipment_path: 设备台账CSV路径。
        sensor_path: 传感器数据目录路径。
        workorder_path: 维修工单CSV路径。
        port: 服务端口。
        host: 服务主机地址。
        config_path: 配置文件路径。

    Returns:
        配置好的Flask应用实例。
    """
    # Load configuration from config.yaml
    config = load_config(config_path)

    # Get config values with fallbacks
    if port is None:
        port = get_config_value(config, "flask.port", 8765)
    if host is None:
        host = get_config_value(config, "flask.host", "0.0.0.0")

    # Resolve project root and static/template paths
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    templates_path = os.path.join(project_root, "templates")
    static_path = os.path.join(project_root, "cli", "web", "static")

    app = Flask(__name__, template_folder=templates_path, static_folder=static_path, static_url_path="/static")

    # CORS configuration
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Store config and runtime info
    app.config["PORT"] = port
    app.config["HOST"] = host
    app.config["START_TIME"] = datetime.now()
    app.config["CONFIG"] = config

    # Resolve data paths relative to project root
    if equipment_path is None:
        equipment_path = get_config_value(
            config, "data.equipment_path",
            os.path.join(project_root, "data", "equipment_sample", "equipment_ledger.csv")
        )
    if sensor_path is None:
        sensor_path = get_config_value(
            config, "data.sensor_path",
            os.path.join(project_root, "data", "sensor_sample")
        )
    if workorder_path is None:
        workorder_path = get_config_value(
            config, "data.workorder_path",
            os.path.join(project_root, "data", "workorder_sample", "work_orders.csv")
        )

    # Resolve paths
    equipment_path = os.path.abspath(equipment_path)
    sensor_path = os.path.abspath(sensor_path)
    workorder_path = os.path.abspath(workorder_path)

    # Initialize adapters
    adapters = _initialize_adapters(equipment_path, sensor_path, workorder_path)

    # Initialize engines
    engines = _initialize_engines(adapters)

    # Register routes
    register_device_routes(app, adapters, engines)
    register_alert_routes(app, adapters, engines)
    register_recommendation_routes(app, adapters, engines)
    register_realtime_routes(app, adapters, engines)

    # Register web routes (static files and templates)
    @app.route("/")
    def index():
        """渲染仪表盘总览页面."""
        from flask import render_template
        return render_template("dashboard.html")

    @app.route("/alerts")
    def alerts_page():
        """渲染告警管理页面."""
        from flask import render_template
        return render_template("alerts.html")

    @app.route("/recommendations")
    def recommendations_page():
        """渲染维护建议页面."""
        from flask import render_template
        return render_template("recommendations.html")

    @app.route("/device/<device_id>")
    def device_detail_page(device_id):
        """渲染设备详情页面."""
        from flask import render_template
        return render_template("device_detail.html", device_id=device_id)

    @app.route("/favicon.ico")
    def favicon():
        """返回网站图标."""
        from flask import send_from_directory
        return send_from_directory(app.static_folder, "favicon.ico")

    # Register health check
    @app.route("/api/health", methods=["GET"])
    def health_check():
        """健康检查端点。"""
        uptime = (datetime.now() - app.config["START_TIME"]).total_seconds()
        return jsonify({
            "status": "ok",
            "version": "1.0.0",
            "uptime": uptime,
        })

    # Global error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify(error_response("Resource not found", "NOT_FOUND")), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify(error_response("Internal server error", "INTERNAL_ERROR")), 500

    @app.errorhandler(Exception)
    def handle_exception(error):
        # Don't expose internal errors
        app.logger.error(f"Unhandled exception: {error}")
        return jsonify(error_response("An unexpected error occurred", "INTERNAL_ERROR")), 500

    return app


def _initialize_adapters(equipment_path: str, sensor_path: str, workorder_path: str) -> dict:
    """初始化数据适配器。

    Args:
        equipment_path: 设备台账路径。
        sensor_path: 传感器数据目录。
        workorder_path: 维修工单路径。

    Returns:
        适配器字典。
    """
    adapters = {}

    # Equipment adapter
    try:
        from adapters.equipment_ledger_adapter import EquipmentLedgerAdapter

        equipment_adapter = EquipmentLedgerAdapter()
        if os.path.exists(equipment_path):
            equipment_adapter.load(equipment_path)
            adapters["equipment_adapter"] = equipment_adapter
            print(f"[API] Loaded equipment ledger: {equipment_path}")
        else:
            print(f"[API] Warning: Equipment ledger not found: {equipment_path}")
    except Exception as e:
        print(f"[API] Error loading equipment adapter: {e}")

    # Sensor adapter
    try:
        from adapters.sensor_adapter import SensorAdapter

        sensor_adapter = SensorAdapter(sensor_path)
        adapters["sensor_adapter"] = sensor_adapter
        print(f"[API] Initialized sensor adapter: {sensor_path}")
    except Exception as e:
        print(f"[API] Error initializing sensor adapter: {e}")

    # Work order adapter
    try:
        from adapters.work_order_adapter import WorkOrderAdapter

        work_order_adapter = WorkOrderAdapter()
        if os.path.exists(workorder_path):
            work_order_adapter.load(workorder_path)
            adapters["work_order_adapter"] = work_order_adapter
            print(f"[API] Loaded work orders: {workorder_path}")
        else:
            print(f"[API] Warning: Work orders not found: {workorder_path}")
    except Exception as e:
        print(f"[API] Error loading work order adapter: {e}")

    return adapters


def _initialize_engines(adapters: dict) -> dict:
    """初始化业务引擎。

    Args:
        adapters: 已初始化的适配器字典。

    Returns:
        引擎字典。
    """
    engines = {}

    equipment_adapter = adapters.get("equipment_adapter")
    sensor_adapter = adapters.get("sensor_adapter")
    work_order_adapter = adapters.get("work_order_adapter")

    # Feature engine
    try:
        from feature_engine.engine import FeatureEngine

        feature_engine = FeatureEngine()
        engines["feature_engine"] = feature_engine
        print("[API] Initialized feature engine")
    except Exception as e:
        print(f"[API] Error initializing feature engine: {e}")

    # Detection engine
    try:
        from detection.engine import DetectionEngine

        detection_engine = DetectionEngine()
        engines["detection_engine"] = detection_engine
        print("[API] Initialized detection engine")
    except Exception as e:
        print(f"[API] Error initializing detection engine: {e}")

    # Scorer engine
    try:
        from scorer.engine import ScorerEngine

        scorer_engine = ScorerEngine(
            equipment_adapter=equipment_adapter,
            work_order_adapter=work_order_adapter,
            feature_engine=engines.get("feature_engine"),
            detection_engine=engines.get("detection_engine"),
        )
        engines["scorer_engine"] = scorer_engine
        print("[API] Initialized scorer engine")
    except Exception as e:
        print(f"[API] Error initializing scorer engine: {e}")

    return engines


if __name__ == "__main__":
    app = create_app()
    app.run(host=app.config["HOST"], port=app.config["PORT"], debug=True)
