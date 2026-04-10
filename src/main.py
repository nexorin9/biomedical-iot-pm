"""Flask API服务器入口脚本。

启动医疗设备IoT预测性维护预警系统的REST API服务。
"""

import argparse
import os
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    """主入口函数。"""
    parser = argparse.ArgumentParser(
        description="医疗设备IoT预测性维护预警系统 API服务"
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="配置文件路径（默认: config.yaml）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="服务端口（默认: 从config.yaml读取或8765）",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="服务主机地址（默认: 从config.yaml读取或0.0.0.0）",
    )
    parser.add_argument(
        "--equipment",
        type=str,
        default=None,
        help="设备台账CSV路径（默认: 从config.yaml读取）",
    )
    parser.add_argument(
        "--sensor",
        type=str,
        default=None,
        help="传感器数据目录路径（默认: 从config.yaml读取）",
    )
    parser.add_argument(
        "--workorder",
        type=str,
        default=None,
        help="维修工单CSV路径（默认: 从config.yaml读取）",
    )

    args = parser.parse_args()

    # Create and run app
    from api.server import create_app

    print(f"[Main] Starting API server...")
    if args.config:
        print(f"[Main] Config path: {args.config}")
    print(f"[Main] Equipment path: {args.equipment or 'from config/default'}")
    print(f"[Main] Sensor path: {args.sensor or 'from config/default'}")
    print(f"[Main] Workorder path: {args.workorder or 'from config/default'}")

    app = create_app(
        equipment_path=args.equipment,
        sensor_path=args.sensor,
        workorder_path=args.workorder,
        port=args.port,
        host=args.host,
        config_path=args.config,
    )

    try:
        app.run(
            host=app.config["HOST"],
            port=app.config["PORT"],
            debug=get_config_value(app.config.get("CONFIG") or {}, "flask.debug", False)
        )
    except KeyboardInterrupt:
        print("\n[Main] Server stopped by user")


def get_config_value(config: dict, key_path: str, default=None):
    """从配置字典中获取嵌套值。"""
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


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()
