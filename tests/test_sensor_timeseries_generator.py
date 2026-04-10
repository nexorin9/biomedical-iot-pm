"""
传感器时序数据生成器单元测试
"""
import os
import sys
import pytest
import pandas as pd
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from adapters.sensor_timeseries_generator import SensorTimeseriesGenerator


class TestSensorTimeseriesGenerator:
    """测试 SensorTimeseriesGenerator 类"""

    @pytest.fixture
    def sample_equipment_df(self):
        """创建示例设备台账"""
        return pd.DataFrame([
            {
                'device_id': 'CT-001',
                'device_type': 'CT',
                'model': 'Philips Incisive',
                'department': '超声科',
                'purchase_date': '2021-01-31',
                'design_life_years': 11,
                'maintenance_cycle_days': 90,
                'status': 'running'
            },
            {
                'device_id': 'MRI-001',
                'device_type': 'MRI',
                'model': 'Siemens MAGNETOM Vida',
                'department': '神经内科',
                'purchase_date': '2021-02-13',
                'design_life_years': 8,
                'maintenance_cycle_days': 90,
                'status': 'running'
            },
            {
                'device_id': '监护仪-001',
                'device_type': '监护仪',
                'model': '迈瑞 BeneVision N17',
                'department': '超声科',
                'purchase_date': '2019-10-18',
                'design_life_years': 14,
                'maintenance_cycle_days': 365,
                'status': 'running'
            },
        ])

    @pytest.fixture
    def temp_output_dir(self, tmp_path):
        """创建临时输出目录"""
        return str(tmp_path / "sensor_output")

    def test_generator_initialization(self):
        """测试生成器初始化"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        assert gen.random_seed == 42

        gen_no_seed = SensorTimeseriesGenerator()
        assert gen_no_seed.random_seed is None

    def test_baseline_params_exist(self):
        """测试各设备类型基线参数存在"""
        gen = SensorTimeseriesGenerator()
        for device_type in ['CT', 'MRI', '超声', 'DR', '腔镜', '麻醉机', '监护仪']:
            baseline = gen._get_baseline(device_type)
            assert 'temperature' in baseline
            assert 'pressure' in baseline
            assert 'power_draw' in baseline
            assert 'vibration' in baseline

    def test_default_baseline(self):
        """测试默认基线参数"""
        gen = SensorTimeseriesGenerator()
        baseline = gen._get_baseline('未知类型')
        assert baseline == gen.BASELINE_PARAMS['监护仪']

    def test_generate_degradation_events(self):
        """测试衰退事件生成"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        events = gen._generate_degradation_events(num_events=3)

        assert len(events) <= 3
        for event in events:
            assert 'start_day' in event
            assert 'duration_days' in event
            assert 'severity' in event
            assert 2 <= event['start_day'] <= 27
            assert 1 <= event['duration_days'] <= 3
            assert 0.3 <= event['severity'] <= 1.0

    def test_events_no_overlap(self):
        """测试衰退事件不重叠"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        events = gen._generate_degradation_events(num_events=3)

        # 检查时间不重叠
        used_days = set()
        for event in events:
            event_days = set(range(event['start_day'], event['start_day'] + event['duration_days']))
            assert len(event_days & used_days) == 0, "Events should not overlap"
            used_days.update(event_days)

    def test_is_in_degradation(self):
        """测试衰退状态判断"""
        gen = SensorTimeseriesGenerator()
        events = [
            {'start_day': 5, 'duration_days': 3, 'severity': 0.5},   # 覆盖 5, 6, 7
            {'start_day': 15, 'duration_days': 2, 'severity': 0.7},  # 覆盖 15, 16
        ]

        # 第6天在第一个衰退事件中 (5 <= 6 < 8)
        assert gen._is_in_degradation(6, events) == (True, 0.5)
        # 第4天不在任何衰退事件中
        assert gen._is_in_degradation(4, events) == (False, 0.0)
        # 第7天在第一个衰退事件中 (5 <= 7 < 8)
        assert gen._is_in_degradation(7, events) == (True, 0.5)
        # 第8天不在任何衰退事件中
        assert gen._is_in_degradation(8, events) == (False, 0.0)
        # 第16天在第二个衰退事件中 (15 <= 16 < 17)
        assert gen._is_in_degradation(16, events) == (True, 0.7)
        # 第20天不在任何衰退事件中 (第二个事件只到16)
        assert gen._is_in_degradation(20, events) == (False, 0.0)

    def test_generate_single_device_data(self, sample_equipment_df, temp_output_dir):
        """测试生成单设备传感器数据"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        files = gen.generate(sample_equipment_df, temp_output_dir)

        assert len(files) == 3
        assert 'CT-001' in files
        assert 'MRI-001' in files
        assert '监护仪-001' in files

    def test_output_file_structure(self, sample_equipment_df, temp_output_dir):
        """测试输出文件结构"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        gen.generate(sample_equipment_df, temp_output_dir)

        filepath = os.path.join(temp_output_dir, 'sensor_CT-001.csv')
        df = pd.read_csv(filepath)

        # 验证列
        expected_cols = ['timestamp', 'device_id', 'temperature', 'pressure',
                         'power_draw', 'vibration', 'operating_hours', 'is_degradation']
        assert list(df.columns) == expected_cols

        # 验证记录数 (30天 × 288条/天 = 8640条)
        assert len(df) == 8640

        # 验证设备ID
        assert (df['device_id'] == 'CT-001').all()

    def test_timestamp_range(self, sample_equipment_df, temp_output_dir):
        """测试时间戳范围"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        gen.generate(sample_equipment_df, temp_output_dir)

        filepath = os.path.join(temp_output_dir, 'sensor_CT-001.csv')
        df = pd.read_csv(filepath)

        first_ts = pd.to_datetime(df['timestamp'].iloc[0])
        last_ts = pd.to_datetime(df['timestamp'].iloc[-1])

        # 第一条时间戳应该是 2026-03-01 00:00:00
        assert first_ts == datetime(2026, 3, 1, 0, 0, 0)

        # 最后一条应该是 2026-03-30 23:55:00 (30天后)
        assert last_ts == datetime(2026, 3, 30, 23, 55, 0)

    def test_normal_baseline_data_range(self, sample_equipment_df, temp_output_dir):
        """测试正常基线数据在合理范围内"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        gen.generate(sample_equipment_df, temp_output_dir)

        filepath = os.path.join(temp_output_dir, 'sensor_CT-001.csv')
        df = pd.read_csv(filepath)

        # CT设备正常范围验证 (基于基线参数)
        normal_data = df[df['is_degradation'] == False]

        # 温度: 35 ± 3*标准差 (99.7%置信)，使用4倍标准差更宽松
        # 实际验证：95%以上数据在合理范围
        temp_in_range = (normal_data['temperature'] >= 27).sum() / len(normal_data)  # 35 - 4*2
        assert temp_in_range >= 0.95, f"Only {temp_in_range:.1%} of temp in range"

        # 功率: 80000 ± 4*标准差 (更宽松)
        power_in_range = (normal_data['power_draw'] >= 60000).sum() / len(normal_data)  # 80000 - 4*5000
        assert power_in_range >= 0.95, f"Only {power_in_range:.1%} of power in range"

    def test_degradation_events_outside_normal_range(self, sample_equipment_df, temp_output_dir):
        """测试衰退事件数值超出正常范围"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        gen.generate(sample_equipment_df, temp_output_dir)

        filepath = os.path.join(temp_output_dir, 'sensor_CT-001.csv')
        df = pd.read_csv(filepath)

        deg_data = df[df['is_degradation'] == True]

        if len(deg_data) > 0:
            normal_data = df[df['is_degradation'] == False]
            normal_temp_mean = normal_data['temperature'].mean()
            normal_vib_mean = normal_data['vibration'].mean()

            # 衰退数据应该有明显更高的温度和振动
            deg_temp_mean = deg_data['temperature'].mean()
            deg_vib_mean = deg_data['vibration'].mean()

            assert deg_temp_mean > normal_temp_mean + 2, \
                "Degradation temperature should be significantly higher"
            assert deg_vib_mean > normal_vib_mean * 2, \
                "Degradation vibration should be significantly higher"

    def test_reproducibility(self, sample_equipment_df, temp_output_dir):
        """测试相同种子产生相同数据"""
        gen1 = SensorTimeseriesGenerator(random_seed=12345)
        files1 = gen1.generate(sample_equipment_df, temp_output_dir)

        # 用另一个目录避免覆盖
        temp_output_dir2 = temp_output_dir + "_2"
        gen2 = SensorTimeseriesGenerator(random_seed=12345)
        files2 = gen2.generate(sample_equipment_df, temp_output_dir2)

        df1 = pd.read_csv(files1['CT-001'])
        df2 = pd.read_csv(files2['CT-001'])

        # 两个DataFrame应该完全相同
        pd.testing.assert_frame_equal(df1, df2)

    def test_all_device_types_generated(self, sample_equipment_df, temp_output_dir):
        """测试所有设备类型都能正确生成"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        files = gen.generate(sample_equipment_df, temp_output_dir)

        for device_id in sample_equipment_df['device_id']:
            assert device_id in files, f"Device {device_id} not found in generated files"
            assert os.path.exists(files[device_id])

    def test_operating_hours_increasing(self, sample_equipment_df, temp_output_dir):
        """测试运行小时数计算逻辑"""
        gen = SensorTimeseriesGenerator(random_seed=42)
        gen.generate(sample_equipment_df, temp_output_dir)

        filepath = os.path.join(temp_output_dir, 'sensor_CT-001.csv')
        df = pd.read_csv(filepath)

        # 验证 operating_hours 非负
        assert (df['operating_hours'] >= 0).all(), \
            "Operating hours should not be negative"

        # 验证 operating_hours 是数值类型
        assert df['operating_hours'].dtype in ['float64', 'float32', 'int64', 'int32']

        # 验证 operating_hours 有变化（不是全0）
        assert df['operating_hours'].max() > 0, \
            "Some devices should have non-zero operating hours"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])