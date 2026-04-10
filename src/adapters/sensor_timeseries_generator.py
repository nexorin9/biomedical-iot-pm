"""
传感器时序模拟数据生成器
为医疗设备IoT预测性维护系统生成传感器时序模拟数据
每台设备生成30天×每5分钟一条的传感器数据
包含正常基线和注入的衰退事件
"""
import os
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional


class SensorTimeseriesGenerator:
    """生成医疗设备传感器时序模拟数据"""

    # 各设备类型的正常基线参数
    BASELINE_PARAMS = {
        'CT': {
            'temperature': (35, 2),      # (mean, std)
            'pressure': (101.3, 0.5),
            'power_draw': (80000, 5000),
            'vibration': (0.5, 0.2),
        },
        'MRI': {
            'temperature': (32, 1.5),
            'pressure': (101.0, 0.3),
            'power_draw': (60000, 4000),
            'vibration': (0.3, 0.1),
        },
        '超声': {
            'temperature': (30, 1.5),
            'pressure': (100.8, 0.4),
            'power_draw': (2000, 300),
            'vibration': (0.2, 0.1),
        },
        'DR': {
            'temperature': (28, 1.0),
            'pressure': (101.5, 0.3),
            'power_draw': (30000, 2000),
            'vibration': (0.4, 0.15),
        },
        '腔镜': {
            'temperature': (33, 1.0),
            'pressure': (100.5, 0.3),
            'power_draw': (500, 100),
            'vibration': (0.3, 0.1),
        },
        '麻醉机': {
            'temperature': (31, 1.0),
            'pressure': (100.0, 0.2),
            'power_draw': (800, 150),
            'vibration': (0.15, 0.05),
        },
        '监护仪': {
            'temperature': (28, 0.8),
            'pressure': (100.5, 0.2),
            'power_draw': (100, 20),
            'vibration': (0.05, 0.02),
        },
    }

    def __init__(self, random_seed: Optional[int] = None):
        """初始化生成器

        Args:
            random_seed: 随机种子，用于复现
        """
        if random_seed is not None:
            random.seed(random_seed)
            np.random.seed(random_seed)
        self.random_seed = random_seed

    def _get_baseline(self, device_type: str) -> dict:
        """获取设备类型的基线参数"""
        return self.BASELINE_PARAMS.get(
            device_type,
            self.BASELINE_PARAMS['监护仪']  # 默认参数
        )

    def _generate_degradation_events(self, num_events: int = 3) -> list:
        """生成衰退事件列表

        Args:
            num_events: 事件数量

        Returns:
            list of {start_day, duration_days, severity} 衰退事件
        """
        events = []
        used_days = set()

        for _ in range(num_events):
            # 避免重叠
            max_attempts = 20
            for _ in range(max_attempts):
                start_day = random.randint(2, 27)  # 第2-27天开始
                duration = random.randint(1, 3)    # 持续1-3天

                # 检查是否与已有事件重叠
                event_days = set(range(start_day, start_day + duration))
                if not event_days & used_days:
                    used_days.update(event_days)
                    events.append({
                        'start_day': start_day,
                        'duration_days': duration,
                        'severity': random.uniform(0.3, 1.0)  # 衰退幅度系数
                    })
                    break

        return events

    def _is_in_degradation(self, day: int, events: list) -> tuple:
        """检查指定日期是否处于衰退事件中

        Args:
            day: 天数 (1-30)
            events: 衰退事件列表

        Returns:
            (bool, float): 是否衰退中，衰退严重程度
        """
        for event in events:
            if event['start_day'] <= day < event['start_day'] + event['duration_days']:
                return True, event['severity']
        return False, 0.0

    def generate(self, equipment_df: pd.DataFrame, output_dir: str) -> dict:
        """生成所有设备的传感器时序数据

        Args:
            equipment_df: 设备台账DataFrame
            output_dir: 输出目录

        Returns:
            dict: {device_id: filepath} 生成的文件路径映射
        """
        os.makedirs(output_dir, exist_ok=True)

        generated_files = {}
        start_date = datetime(2026, 3, 1, 0, 0, 0)  # 2026年3月1日开始

        for _, device in equipment_df.iterrows():
            device_id = device['device_id']
            device_type = device['device_type']

            baseline = self._get_baseline(device_type)

            # 生成30天数据，每5分钟一条 = 288条/天 × 30天 = 8640条
            num_days = 30
            records_per_day = 288  # 1440分钟 / 5分钟
            total_records = num_days * records_per_day

            # 生成衰退事件 (2-3个)
            num_events = random.randint(2, 3)
            events = self._generate_degradation_events(num_events)

            # 生成时间戳
            timestamps = [
                start_date + timedelta(minutes=5 * i)
                for i in range(total_records)
            ]

            # 预生成随机噪声
            temperature_noise = np.random.normal(0, baseline['temperature'][1], total_records)
            pressure_noise = np.random.normal(0, baseline['pressure'][1], total_records)
            power_noise = np.random.normal(0, baseline['power_draw'][1], total_records)
            vibration_noise = np.random.normal(0, baseline['vibration'][1], total_records)

            # 初始化数据列
            temperatures = []
            pressures = []
            power_draws = []
            vibrations = []
            operating_hours = []

            for i in range(total_records):
                day = i // records_per_day + 1  # 第几天 (1-30)
                minute_of_day = i % records_per_day

                in_deg, severity = self._is_in_degradation(day, events)

                # 正常基线值
                temp_base = baseline['temperature'][0] + temperature_noise[i]
                press_base = baseline['pressure'][0] + pressure_noise[i]
                power_base = baseline['power_draw'][0] + power_noise[i]
                vib_base = baseline['vibration'][0] + vibration_noise[i]

                if in_deg:
                    # 注入衰退事件
                    # 温度升高 3-8度 (根据严重程度)
                    temp_deg = temp_base + (3 + 5 * severity)
                    # 功率上升 10-20%
                    power_deg = power_base * (1 + 0.1 + 0.1 * severity)
                    # 振动增大 3-8倍
                    vib_deg = vib_base * (3 + 5 * severity)
                    # 压力波动加剧
                    press_deg = press_base + random.uniform(-1, 1) * severity

                    temperatures.append(round(temp_deg, 2))
                    pressures.append(round(press_deg, 2))
                    power_draws.append(round(power_deg, 0))
                    vibrations.append(round(vib_deg, 3))
                else:
                    temperatures.append(round(temp_base, 2))
                    pressures.append(round(press_base, 2))
                    power_draws.append(round(power_base, 0))
                    vibrations.append(round(vib_base, 3))

                # 计算运行小时数 (假设设备每天运行8-10小时，非连续)
                if random.random() < 0.35:  # 大约1/3的时间在运行
                    operating_hours.append(round(random.uniform(8, 10) * (day - 1) + minute_of_day * 5 / 60, 1))
                else:
                    operating_hours.append(0.0)

            # 创建DataFrame
            df = pd.DataFrame({
                'timestamp': timestamps,
                'device_id': device_id,
                'temperature': temperatures,
                'pressure': pressures,
                'power_draw': power_draws,
                'vibration': vibrations,
                'operating_hours': operating_hours
            })

            # 添加传感器异常标记列 (用于测试验证)
            df['is_degradation'] = df.apply(
                lambda row: self._is_in_degradation(
                    (timestamps.index(row['timestamp']) // records_per_day) + 1,
                    events
                )[0],
                axis=1
            )

            # 保存到CSV
            output_path = os.path.join(output_dir, f'sensor_{device_id}.csv')
            df.to_csv(output_path, index=False, encoding='utf-8')
            generated_files[device_id] = output_path

        return generated_files


if __name__ == '__main__':
    # 独立运行时生成所有设备的传感器数据
    equipment_path = os.path.join(
        os.path.dirname(__file__), '..', '..', 'data', 'equipment_sample', 'equipment_ledger.csv'
    )
    output_dir = os.path.join(
        os.path.dirname(__file__), '..', '..', 'data', 'sensor_sample'
    )

    # 读取设备台账
    equipment_df = pd.read_csv(equipment_path)

    # 生成传感器数据
    generator = SensorTimeseriesGenerator(random_seed=42)
    files = generator.generate(equipment_df, output_dir)

    print(f"已生成 {len(files)} 个设备传感器文件:")
    for device_id, filepath in files.items():
        print(f"  {device_id}: {filepath}")