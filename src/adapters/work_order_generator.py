"""维修工单模拟数据生成器

为医疗设备IoT预测性维护系统生成维修工单模拟数据
工单类型：预防性维护、故障维修、巡检
与传感器衰退事件关联生成故障维修工单
"""

import csv
import os
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd


class WorkOrderGenerator:
    """生成医疗设备维修工单模拟数据"""

    ORDER_TYPES = ["preventive", "corrective", "inspection"]
    ORDER_TYPE_WEIGHTS = [0.4, 0.35, 0.25]  # 40% preventive, 35% corrective, 25% inspection

    RESULTS = ["success", "failure", "pending"]
    RESULT_WEIGHTS = [0.7, 0.1, 0.2]  # 70% success, 10% failure, 20% pending

    TECHNICIANS = [
        "张三", "李四", "王五", "赵六", "钱七",
        "孙八", "周九", "吴十", "郑工程师", "陈技师"
    ]

    # 故障描述模板
    CORRECTIVE_DESCRIPTIONS = [
        "传感器读数异常，检测到温度超标",
        "设备运行振动异常增大，疑似轴承磨损",
        "功率消耗异常升高，需检查核心部件",
        "压力传感器数据波动超出正常范围",
        "设备报警停机，初步排查为冷却系统故障",
        "运行声音异常，检查发现散热风扇故障",
        "成像质量下降，疑似探测器老化",
        "控制面板显示故障代码，需深度诊断",
    ]

    PREVENTIVE_DESCRIPTIONS = [
        "例行保养，更换滤网和润滑",
        "季度维护检查，校验传感器精度",
        "年度全面检修，清洁和校准",
        "预防性更换易损件",
        "设备性能评估与调整",
        "安全检查与电气测试",
    ]

    INSPECTION_DESCRIPTIONS = [
        "日常巡检，设备运行状态确认",
        "使用前检查，设备功能验证",
        "科室报修后初检",
        "备用设备定期检查",
        "维修后跟踪检查",
    ]

    def __init__(self, random_seed: Optional[int] = None):
        """初始化生成器

        Args:
            random_seed: 随机种子，用于复现
        """
        if random_seed is not None:
            random.seed(random_seed)

    def _get_degradation_timestamps(self, sensor_dir: str, device_id: str) -> list:
        """从传感器数据中提取衰退事件时间戳

        Args:
            sensor_dir: 传感器数据目录
            device_id: 设备ID

        Returns:
            list of datetime: 衰退事件开始时间列表
        """
        sensor_file = os.path.join(sensor_dir, f"sensor_{device_id}.csv")
        if not os.path.exists(sensor_file):
            return []

        try:
            df = pd.read_csv(sensor_file, parse_dates=["timestamp"])
            # 找出 is_degradation=True 且之前是 False 的时间点（衰退开始）
            degradation_starts = []
            prev_is_deg = False
            for _, row in df.iterrows():
                if row.get("is_degradation", False) and not prev_is_deg:
                    degradation_starts.append(row["timestamp"])
                prev_is_deg = row.get("is_degradation", False)
            return degradation_starts
        except Exception:
            return []

    def _generate_preventive_orders(
        self, device_id: str, purchase_date: datetime,
        maintenance_cycle_days: int, start_date: datetime, end_date: datetime
    ) -> list:
        """生成预防性维护工单

        Args:
            device_id: 设备ID
            purchase_date: 购入日期
            maintenance_cycle_days: 维保周期（天）
            start_date: 数据开始日期
            end_date: 数据结束日期

        Returns:
            list of work order dicts
        """
        orders = []

        # 从购入日期开始，按维保周期生成工单
        current_date = purchase_date
        order_counter = 1

        while current_date < end_date:
            if current_date >= start_date:
                # 80% 已完成，20% 待处理
                is_pending = random.random() < 0.2
                completed_at = None if is_pending else current_date + timedelta(
                    hours=random.randint(1, 8)
                )
                result = "pending" if is_pending else random.choices(
                    ["success", "failure"], weights=[0.9, 0.1]
                )[0]

                order_id = f"WO-{device_id}-P{order_counter:03d}"
                orders.append({
                    "order_id": order_id,
                    "device_id": device_id,
                    "order_type": "preventive",
                    "created_at": current_date.isoformat(),
                    "completed_at": completed_at.isoformat() if completed_at else "",
                    "result": result,
                    "technician": random.choice(self.TECHNICIANS),
                    "description": random.choice(self.PREVENTIVE_DESCRIPTIONS),
                })
                order_counter += 1

            # 前进到下一个维保周期
            current_date += timedelta(days=maintenance_cycle_days)

        return orders

    def _generate_corrective_orders(
        self, device_id: str, degradation_timestamps: list
    ) -> list:
        """生成故障维修工单

        Args:
            device_id: 设备ID
            degradation_timestamps: 衰退事件时间戳列表

        Returns:
            list of work order dicts
        """
        orders = []
        order_counter = 1

        for deg_timestamp in degradation_timestamps:
            # 衰退事件后1-2天生成工单
            created_at = deg_timestamp + timedelta(days=random.randint(1, 2))

            # 如果在数据时间范围内
            is_pending = random.random() < 0.2
            completed_at = None if is_pending else created_at + timedelta(
                hours=random.randint(1, 6)
            )
            result = "pending" if is_pending else random.choices(
                ["success", "failure"], weights=[0.85, 0.15]
            )[0]

            order_id = f"WO-{device_id}-C{order_counter:03d}"
            orders.append({
                "order_id": order_id,
                "device_id": device_id,
                "order_type": "corrective",
                "created_at": created_at.isoformat(),
                "completed_at": completed_at.isoformat() if completed_at else "",
                "result": result,
                "technician": random.choice(self.TECHNICIANS),
                "description": random.choice(self.CORRECTIVE_DESCRIPTIONS),
            })
            order_counter += 1

        return orders

    def _generate_inspection_orders(
        self, device_id: str, start_date: datetime, end_date: datetime
    ) -> list:
        """生成巡检工单

        Args:
            device_id: 设备ID
            start_date: 数据开始日期
            end_date: 数据结束日期

        Returns:
            list of work order dicts
        """
        orders = []

        # 随机生成1-3个巡检工单
        num_inspections = random.randint(1, 3)

        for i in range(num_inspections):
            # 在时间范围内随机日期
            days_range = (end_date - start_date).days
            random_days = random.randint(0, max(0, days_range - 1))
            created_at = start_date + timedelta(days=random_days)

            is_pending = random.random() < 0.2
            completed_at = None if is_pending else created_at + timedelta(
                hours=random.randint(1, 4)
            )
            result = "pending" if is_pending else random.choices(
                ["success", "failure"], weights=[0.95, 0.05]
            )[0]

            order_id = f"WO-{device_id}-I{i + 1:03d}"
            orders.append({
                "order_id": order_id,
                "device_id": device_id,
                "order_type": "inspection",
                "created_at": created_at.isoformat(),
                "completed_at": completed_at.isoformat() if completed_at else "",
                "result": result,
                "technician": random.choice(self.TECHNICIANS),
                "description": random.choice(self.INSPECTION_DESCRIPTIONS),
            })

        return orders

    def generate(
        self,
        equipment_df: pd.DataFrame,
        sensor_data_dir: str,
        output_path: str
    ) -> list:
        """生成所有设备的维修工单

        Args:
            equipment_df: 设备台账DataFrame
            sensor_data_dir: 传感器数据目录
            output_path: 输出CSV文件路径

        Returns:
            list: 所有工单记录
        """
        all_orders = []
        start_date = datetime(2026, 3, 1, 0, 0, 0)  # 与传感器数据时间一致
        end_date = datetime(2026, 3, 31, 23, 59, 59)  # 30天数据

        for _, device in equipment_df.iterrows():
            device_id = device["device_id"]

            # 获取衰退事件时间戳
            degradation_timestamps = self._get_degradation_timestamps(
                sensor_data_dir, device_id
            )

            # 生成各类型工单
            preventive_orders = self._generate_preventive_orders(
                device_id,
                datetime.fromisoformat(device["purchase_date"]),
                int(device["maintenance_cycle_days"]),
                start_date,
                end_date
            )

            corrective_orders = self._generate_corrective_orders(
                device_id, degradation_timestamps
            )

            inspection_orders = self._generate_inspection_orders(
                device_id, start_date, end_date
            )

            # 合并所有工单
            device_orders = preventive_orders + corrective_orders + inspection_orders

            # 限制在3-8个工单（按时间排序后截取）
            if len(device_orders) > 8:
                device_orders = sorted(device_orders, key=lambda x: x["created_at"])[:8]
            elif len(device_orders) < 3:
                # 如果太少，补充巡检工单
                while len(device_orders) < 3:
                    extra_order = self._generate_inspection_orders(
                        device_id, start_date, end_date
                    )[0]
                    device_orders.append(extra_order)

            all_orders.extend(device_orders)

        # 按时间排序
        all_orders.sort(key=lambda x: x["created_at"])

        # 写入CSV
        self._write_csv(all_orders, output_path)

        return all_orders

    def _write_csv(self, orders: list, output_path: str) -> None:
        """写入工单到CSV文件

        Args:
            orders: 工单列表
            output_path: 输出文件路径
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "order_id", "device_id", "order_type", "created_at",
            "completed_at", "result", "technician", "description"
        ]

        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(orders)

    def validate(self, orders: list, equipment_ids: set) -> tuple:
        """验证工单数据

        Args:
            orders: 工单列表
            equipment_ids: 设备ID集合

        Returns:
            (is_valid, errors): 是否有效，错误列表
        """
        errors = []

        for order in orders:
            # 检查工单时间逻辑
            if order["completed_at"]:
                created = datetime.fromisoformat(order["created_at"])
                completed = datetime.fromisoformat(order["completed_at"])
                if created > completed:
                    errors.append(
                        f"Order {order['order_id']}: completed_at before created_at"
                    )

            # 检查设备ID存在
            if order["device_id"] not in equipment_ids:
                errors.append(
                    f"Order {order['order_id']}: unknown device_id {order['device_id']}"
                )

            # 检查工单类型
            if order["order_type"] not in self.ORDER_TYPES:
                errors.append(
                    f"Order {order['order_id']}: invalid order_type {order['order_type']}"
                )

            # 检查结果
            if order["result"] not in self.RESULTS:
                errors.append(
                    f"Order {order['order_id']}: invalid result {order['result']}"
                )

        return len(errors) == 0, errors


def main():
    """独立运行时生成所有工单数据"""
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

    project_root = Path(__file__).parent.parent.parent
    equipment_path = project_root / "data" / "equipment_sample" / "equipment_ledger.csv"
    sensor_dir = project_root / "data" / "sensor_sample"
    output_path = project_root / "data" / "workorder_sample" / "work_orders.csv"

    # 读取设备台账
    equipment_df = pd.read_csv(equipment_path)
    equipment_ids = set(equipment_df["device_id"].tolist())

    # 生成工单
    generator = WorkOrderGenerator(random_seed=42)
    orders = generator.generate(equipment_df, str(sensor_dir), str(output_path))

    print(f"Generated {len(orders)} work orders")
    print(f"Output: {output_path}")

    # 验证
    is_valid, errors = generator.validate(orders, equipment_ids)
    if not is_valid:
        print(f"Validation errors: {errors}")
    else:
        print("Validation passed")

    # 统计
    type_counts = {}
    result_counts = {}
    for order in orders:
        ot = order["order_type"]
        type_counts[ot] = type_counts.get(ot, 0) + 1
        res = order["result"]
        result_counts[res] = result_counts.get(res, 0) + 1

    print("\nOrder type distribution:")
    for ot, count in sorted(type_counts.items()):
        print(f"  {ot}: {count}")

    print("\nResult distribution:")
    for res, count in sorted(result_counts.items()):
        print(f"  {res}: {count}")


if __name__ == "__main__":
    main()