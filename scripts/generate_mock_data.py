#!/usr/bin/env python3
"""
医疗设备IoT预测性维护系统 - 模拟数据生成脚本

用法:
    python scripts/generate_mock_data.py              # 生成全部数据
    python scripts/generate_mock_data.py --equipment   # 仅生成设备台账
    python scripts/generate_mock_data.py --sensors     # 仅生成传感器数据
    python scripts/generate_mock_data.py --workorders  # 仅生成维修工单
    python scripts/generate_mock_data.py --seed 42    # 使用指定随机种子

依赖:
    - pandas
    - numpy
"""

import argparse
import os
import sys
from pathlib import Path

# 添加 src 目录到路径
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from adapters.equipment_ledger_generator import EquipmentLedgerGenerator
from adapters.sensor_timeseries_generator import SensorTimeseriesGenerator
from adapters.work_order_generator import WorkOrderGenerator

# 数据目录
DATA_DIR = Path(__file__).parent.parent / "data"
EQUIPMENT_SAMPLE_DIR = DATA_DIR / "equipment_sample"
SENSOR_SAMPLE_DIR = DATA_DIR / "sensor_sample"
WORKORDER_SAMPLE_DIR = DATA_DIR / "workorder_sample"

EQUIPMENT_FILE = EQUIPMENT_SAMPLE_DIR / "equipment_ledger.csv"


def ensure_dirs():
    """确保数据目录存在"""
    EQUIPMENT_SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    SENSOR_SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    WORKORDER_SAMPLE_DIR.mkdir(parents=True, exist_ok=True)


def generate_equipment(seed=None):
    """生成设备台账数据"""
    print("正在生成设备台账数据...")
    generator = EquipmentLedgerGenerator(seed=seed)
    devices = generator.generate(str(EQUIPMENT_FILE))
    print(f"  已生成 {len(devices)} 台设备")
    print(f"  保存至: {EQUIPMENT_FILE}")
    return devices


def generate_sensors(seed=None):
    """生成传感器时序数据"""
    import pandas as pd

    print("正在生成传感器时序数据...")
    if not EQUIPMENT_FILE.exists():
        print("  错误: 设备台账文件不存在，请先运行 --equipment 或不指定参数")
        return None

    # 读取设备台账
    equipment_df = pd.read_csv(EQUIPMENT_FILE)
    print(f"  已读取 {len(equipment_df)} 台设备")

    generator = SensorTimeseriesGenerator(random_seed=seed)
    file_map = generator.generate(equipment_df, str(SENSOR_SAMPLE_DIR))
    print(f"  已生成 {len(file_map)} 个设备传感器数据")
    print(f"  保存至: {SENSOR_SAMPLE_DIR}/")
    return file_map


def generate_workorders(seed=None):
    """生成维修工单数据"""
    import pandas as pd

    print("正在生成维修工单数据...")
    if not EQUIPMENT_FILE.exists():
        print("  错误: 设备台账文件不存在，请先运行 --equipment")
        return None
    if not SENSOR_SAMPLE_DIR.exists() or not list(SENSOR_SAMPLE_DIR.glob("sensor_*.csv")):
        print("  错误: 传感器数据不存在，请先运行 --sensors")
        return None

    # 读取设备台账
    equipment_df = pd.read_csv(EQUIPMENT_FILE)
    print(f"  已读取 {len(equipment_df)} 台设备")

    generator = WorkOrderGenerator(random_seed=seed)
    workorders = generator.generate(equipment_df, str(SENSOR_SAMPLE_DIR), str(WORKORDER_SAMPLE_DIR / "work_orders.csv"))
    print(f"  已生成 {len(workorders)} 个维修工单")
    print(f"  保存至: {WORKORDER_SAMPLE_DIR / 'work_orders.csv'}")
    return workorders


def main():
    parser = argparse.ArgumentParser(
        description="生成医疗设备IoT预测性维护系统模拟数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python scripts/generate_mock_data.py              # 生成全部数据
    python scripts/generate_mock_data.py --equipment   # 仅生成设备台账
    python scripts/generate_mock_data.py --sensors     # 仅生成传感器数据
    python scripts/generate_mock_data.py --workorders  # 仅生成维修工单
    python scripts/generate_mock_data.py --seed 42    # 使用可复现随机种子
        """
    )
    parser.add_argument(
        "--equipment", action="store_true",
        help="仅生成设备台账数据"
    )
    parser.add_argument(
        "--sensors", action="store_true",
        help="仅生成传感器时序数据"
    )
    parser.add_argument(
        "--workorders", action="store_true",
        help="仅生成维修工单数据"
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="随机种子，用于生成可复现的数据"
    )

    args = parser.parse_args()

    # 确保目录存在
    ensure_dirs()

    # 判断执行模式
    generate_all = not (args.equipment or args.sensors or args.workorders)

    print("=" * 50)
    print("医疗设备IoT预测性维护系统 - 模拟数据生成")
    print("=" * 50)

    if args.seed:
        print(f"随机种子: {args.seed}")

    try:
        if generate_all or args.equipment:
            print()
            generate_equipment(args.seed)

        if generate_all or args.sensors:
            print()
            generate_sensors(args.seed)

        if generate_all or args.workorders:
            print()
            generate_workorders(args.seed)

        print()
        print("=" * 50)
        print("数据生成完成!")
        print("=" * 50)
        print(f"\n数据目录: {DATA_DIR}")
        print(f"  - 设备台账: {EQUIPMENT_FILE}")
        print(f"  - 传感器数据: {SENSOR_SAMPLE_DIR}/")
        print(f"  - 维修工单: {WORKORDER_SAMPLE_DIR / 'work_orders.csv'}")

    except Exception as e:
        print(f"\n错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
