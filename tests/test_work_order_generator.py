"""单元测试：维修工单生成器"""

import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from src.adapters.work_order_generator import WorkOrderGenerator


class TestWorkOrderGenerator(unittest.TestCase):
    """测试 WorkOrderGenerator 类"""

    def setUp(self):
        """创建测试数据和临时目录"""
        self.temp_dir = tempfile.mkdtemp()

        # 创建模拟设备台账
        self.equipment_data = pd.DataFrame([
            {
                "device_id": "CT-001",
                "device_type": "CT",
                "model": "GE Revolution",
                "department": "放射科",
                "purchase_date": "2024-01-15",
                "design_life_years": 10,
                "maintenance_cycle_days": 90,
                "status": "running",
            },
            {
                "device_id": "MRI-001",
                "device_type": "MRI",
                "model": "Siemens Vida",
                "department": "放射科",
                "purchase_date": "2023-06-01",
                "design_life_years": 12,
                "maintenance_cycle_days": 180,
                "status": "running",
            },
        ])

        # 创建模拟传感器目录和文件
        self.sensor_dir = os.path.join(self.temp_dir, "sensors")
        os.makedirs(self.sensor_dir, exist_ok=True)

        # 创建一个有衰退标记的传感器文件
        sensor_file = os.path.join(self.sensor_dir, "sensor_CT-001.csv")
        start = datetime(2026, 3, 1)
        records = []
        for i in range(1440):  # 5天数据
            ts = start + timedelta(minutes=5 * i)
            is_deg = i // 288 == 2  # 第3天标记为衰退
            records.append({
                "timestamp": ts,
                "device_id": "CT-001",
                "temperature": 40 if is_deg else 35,
                "pressure": 101.3,
                "power_draw": 80000,
                "vibration": 0.5,
                "operating_hours": 8.0,
                "is_degradation": is_deg,
            })

        df = pd.DataFrame(records)
        df.to_csv(sensor_file, index=False)

        # 创建无衰退的传感器文件
        sensor_file2 = os.path.join(self.sensor_dir, "sensor_MRI-001.csv")
        records2 = []
        for i in range(1440):
            ts = start + timedelta(minutes=5 * i)
            records2.append({
                "timestamp": ts,
                "device_id": "MRI-001",
                "temperature": 32,
                "pressure": 101.0,
                "power_draw": 60000,
                "vibration": 0.3,
                "operating_hours": 8.0,
                "is_degradation": False,
            })
        df2 = pd.DataFrame(records2)
        df2.to_csv(sensor_file2, index=False)

        self.output_path = os.path.join(self.temp_dir, "work_orders.csv")

    def test_get_degradation_timestamps(self):
        """测试从传感器数据提取衰退事件"""
        gen = WorkOrderGenerator()
        timestamps = gen._get_degradation_timestamps(self.sensor_dir, "CT-001")

        # 应该找到第3天的衰退开始
        self.assertEqual(len(timestamps), 1)
        self.assertEqual(timestamps[0].day, 3)

    def test_get_degradation_timestamps_no_file(self):
        """测试不存在的设备文件"""
        gen = WorkOrderGenerator()
        timestamps = gen._get_degradation_timestamps(self.sensor_dir, "NONEXISTENT")
        self.assertEqual(len(timestamps), 0)

    def test_get_degradation_timestamps_no_degradation(self):
        """测试无衰退的设备"""
        gen = WorkOrderGenerator()
        timestamps = gen._get_degradation_timestamps(self.sensor_dir, "MRI-001")
        self.assertEqual(len(timestamps), 0)

    def test_generate_preventive_orders(self):
        """测试预防性维护工单生成"""
        gen = WorkOrderGenerator()
        # 使用足够近的购入日期和足够短的周期，使预防性工单落在数据窗口内
        # 2026-01-15 购入，90天周期，则下次维保在 2026-04-15（超出窗口）
        # 改用 2025-12-01 购入，90天周期：下次维保在 2026-03-01（在窗口边界）
        orders = gen._generate_preventive_orders(
            "CT-001",
            datetime(2025, 12, 1),
            90,
            datetime(2026, 3, 1),
            datetime(2026, 3, 31)
        )

        self.assertGreater(len(orders), 0)
        for order in orders:
            self.assertEqual(order["device_id"], "CT-001")
            self.assertEqual(order["order_type"], "preventive")
            self.assertIn(order["result"], ["success", "failure", "pending"])

    def test_generate_corrective_orders(self):
        """测试故障维修工单生成"""
        gen = WorkOrderGenerator()
        deg_times = [datetime(2026, 3, 10, 10, 0)]
        orders = gen._generate_corrective_orders("CT-001", deg_times)

        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["device_id"], "CT-001")
        self.assertEqual(orders[0]["order_type"], "corrective")
        # 工单应该在衰退后1-2天创建
        created = datetime.fromisoformat(orders[0]["created_at"])
        self.assertGreaterEqual((created - deg_times[0]).days, 1)
        self.assertLessEqual((created - deg_times[0]).days, 2)

    def test_generate_inspection_orders(self):
        """测试巡检工单生成"""
        gen = WorkOrderGenerator()
        orders = gen._generate_inspection_orders(
            "CT-001",
            datetime(2026, 3, 1),
            datetime(2026, 3, 31)
        )

        # 1-3个巡检工单
        self.assertGreaterEqual(len(orders), 1)
        self.assertLessEqual(len(orders), 3)
        for order in orders:
            self.assertEqual(order["device_id"], "CT-001")
            self.assertEqual(order["order_type"], "inspection")
            self.assertIn(order["result"], ["success", "failure", "pending"])

    def test_generate_workflow(self):
        """测试完整生成流程"""
        gen = WorkOrderGenerator(random_seed=42)
        orders = gen.generate(
            self.equipment_data,
            self.sensor_dir,
            self.output_path
        )

        # 应该有工单生成
        self.assertGreater(len(orders), 0)

        # 文件应该存在
        self.assertTrue(os.path.exists(self.output_path))

        # 验证结果分布
        results = {"success": 0, "failure": 0, "pending": 0}
        for order in orders:
            results[order["result"]] += 1

        # 应该有 pending 工单（约20%）
        self.assertGreater(results["pending"], 0)

    def test_validate_valid_orders(self):
        """测试有效工单验证"""
        gen = WorkOrderGenerator(random_seed=42)
        orders = gen.generate(
            self.equipment_data,
            self.sensor_dir,
            self.output_path
        )

        equipment_ids = set(self.equipment_data["device_id"].tolist())
        is_valid, errors = gen.validate(orders, equipment_ids)

        self.assertTrue(is_valid)
        self.assertEqual(len(errors), 0)

    def test_validate_invalid_orders(self):
        """测试无效工单验证"""
        gen = WorkOrderGenerator()
        invalid_orders = [
            {
                "order_id": "WO-TEST-001",
                "device_id": "CT-001",
                "order_type": "preventive",
                "created_at": "2026-03-15T10:00:00",
                "completed_at": "2026-03-14T10:00:00",  # 完成时间早于创建时间
                "result": "success",
                "technician": "张三",
                "description": "测试",
            }
        ]

        equipment_ids = {"CT-001", "MRI-001"}
        is_valid, errors = gen.validate(invalid_orders, equipment_ids)

        self.assertFalse(is_valid)
        self.assertGreater(len(errors), 0)

    def test_validate_unknown_device(self):
        """测试未知设备ID验证"""
        gen = WorkOrderGenerator()
        orders = [
            {
                "order_id": "WO-TEST-001",
                "device_id": "UNKNOWN-DEVICE",
                "order_type": "preventive",
                "created_at": "2026-03-15T10:00:00",
                "completed_at": "2026-03-15T12:00:00",
                "result": "success",
                "technician": "张三",
                "description": "测试",
            }
        ]

        equipment_ids = {"CT-001", "MRI-001"}
        is_valid, errors = gen.validate(orders, equipment_ids)

        self.assertFalse(is_valid)
        self.assertTrue(any("unknown device" in e.lower() for e in errors))

    def test_order_count_per_device(self):
        """测试每台设备工单数量在3-8范围内"""
        # 创建更多设备的台账
        devices = []
        for i in range(5):
            devices.append({
                "device_id": f"TEST-{i:03d}",
                "device_type": "CT",
                "model": "Test Model",
                "department": "放射科",
                "purchase_date": "2025-01-01",
                "design_life_years": 10,
                "maintenance_cycle_days": 90,
                "status": "running",
            })

        equipment_df = pd.DataFrame(devices)

        # 为每台设备创建传感器文件
        for device in devices:
            sensor_file = os.path.join(self.sensor_dir, f"sensor_{device['device_id']}.csv")
            df = pd.DataFrame([{
                "timestamp": datetime(2026, 3, 1),
                "device_id": device["device_id"],
                "temperature": 35,
                "pressure": 101.3,
                "power_draw": 80000,
                "vibration": 0.5,
                "operating_hours": 8.0,
                "is_degradation": False,
            }])
            df.to_csv(sensor_file, index=False)

        gen = WorkOrderGenerator(random_seed=42)
        orders = gen.generate(equipment_df, self.sensor_dir, self.output_path)

        # 统计每台设备的工单数
        device_order_counts = {}
        for order in orders:
            did = order["device_id"]
            device_order_counts[did] = device_order_counts.get(did, 0) + 1

        # 每台设备应该在3-8个工单
        for did, count in device_order_counts.items():
            self.assertGreaterEqual(count, 3, f"Device {did} has too few orders")
            self.assertLessEqual(count, 8, f"Device {did} has too many orders")

    def tearDown(self):
        """清理临时目录"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()