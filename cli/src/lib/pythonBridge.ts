import { spawn } from 'child_process';
import axios, { AxiosInstance } from 'axios';

const DEFAULT_HOST = process.env.PYTHON_API_HOST || 'http://localhost:8765';
const HTTP_TIMEOUT = 10000; // 10 seconds

/**
 * Python Bridge - 通过 HTTP 调用 Python Flask API
 * 支持模拟模式（无真实API时返回模拟数据）
 */
export class PythonBridge {
  private host: string;
  private client: AxiosInstance;
  private mockMode: boolean = false;

  constructor(host: string = DEFAULT_HOST) {
    this.host = host;
    this.client = axios.create({
      baseURL: host,
      timeout: HTTP_TIMEOUT,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  /**
   * 启用模拟模式
   */
  enableMock(): void {
    this.mockMode = true;
  }

  /**
   * 禁用模拟模式
   */
  disableMock(): void {
    this.mockMode = false;
  }

  /**
   * 检查 API 服务是否可用
   */
  async checkHealth(): Promise<boolean> {
    if (this.mockMode) {
      return true;
    }
    try {
      const response = await this.client.get('/api/health');
      return response.data?.status === 'ok';
    } catch (error) {
      return false;
    }
  }

  /**
   * 获取设备列表
   */
  async getDevices(): Promise<any[]> {
    if (this.mockMode) {
      return this.getMockDevices();
    }
    try {
      const response = await this.client.get('/api/devices');
      return response.data?.data || [];
    } catch (error: any) {
      throw new Error(
        `获取设备列表失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取设备详情
   */
  async getDevice(deviceId: string): Promise<any> {
    if (this.mockMode) {
      return this.getMockDeviceDetail(deviceId);
    }
    try {
      const response = await this.client.get(`/api/device/${deviceId}`);
      return response.data?.data || response.data;
    } catch (error: any) {
      if (error.response?.status === 404) {
        throw new Error(`设备 ${deviceId} 不存在`);
      }
      throw new Error(
        `获取设备详情失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取设备特征数据
   */
  async getDeviceFeatures(
    deviceId: string,
    start?: string,
    end?: string
  ): Promise<any[]> {
    if (this.mockMode) {
      return this.getMockFeatures(deviceId);
    }
    try {
      const params: Record<string, string> = {};
      if (start) params.start = start;
      if (end) params.end = end;

      const response = await this.client.get(
        `/api/device/${deviceId}/features`,
        { params }
      );
      return response.data?.data || [];
    } catch (error: any) {
      throw new Error(
        `获取设备特征失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取告警列表
   */
  async getAlerts(severity?: string, hours?: number): Promise<any[]> {
    if (this.mockMode) {
      return this.getMockAlerts(severity);
    }
    try {
      const params: Record<string, any> = {};
      if (severity) params.severity = severity;
      if (hours) params.hours = hours;

      const response = await this.client.get('/api/alerts', { params });
      return response.data?.data || [];
    } catch (error: any) {
      throw new Error(
        `获取告警列表失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取告警详情
   */
  async getAlert(alertId: string): Promise<any> {
    if (this.mockMode) {
      return this.getMockAlert(alertId);
    }
    try {
      const response = await this.client.get(`/api/alerts/${alertId}`);
      return response.data?.data || response.data;
    } catch (error: any) {
      if (error.response?.status === 404) {
        throw new Error(`告警 ${alertId} 不存在`);
      }
      throw new Error(
        `获取告警详情失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取今日告警统计
   */
  async getAlertCountToday(): Promise<{
    today_total: number;
    today_critical: number;
    today_warning: number;
    today_info: number;
  }> {
    if (this.mockMode) {
      return this.getMockAlertCountToday();
    }
    try {
      const response = await this.client.get('/api/alerts/count/today');
      return response.data?.data || response.data;
    } catch (error: any) {
      throw new Error(
        `获取告警统计失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取维护建议
   */
  async getRecommendations(top?: number): Promise<any[]> {
    if (this.mockMode) {
      return this.getMockRecommendations();
    }
    try {
      const params: Record<string, number> = {};
      if (top) params.top = top;

      const response = await this.client.get('/api/recommendations', { params });
      return response.data?.data || [];
    } catch (error: any) {
      throw new Error(
        `获取维护建议失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  /**
   * 获取设备诊断报告
   */
  async getDeviceDiagnosis(deviceId: string): Promise<any> {
    if (this.mockMode) {
      return this.getMockDiagnosis(deviceId);
    }
    try {
      const response = await this.client.get(
        `/api/device/${deviceId}/diagnose`
      );
      return response.data?.data || response.data;
    } catch (error: any) {
      throw new Error(
        `获取诊断报告失败: ${error.response?.data?.message || error.message}`
      );
    }
  }

  // ==================== 模拟数据 ====================

  private getMockDevices(): any[] {
    return [
      {
        device_id: 'CT-001',
        device_type: 'CT',
        model: 'Revolution Apex',
        department: '放射科',
        status: 'running',
        purchase_date: '2020-05-15',
        design_life_years: 10,
        maintenance_cycle_days: 180,
      },
      {
        device_id: 'CT-002',
        device_type: 'CT',
        model: 'SOMATOM Force',
        department: '放射科',
        status: 'running',
        purchase_date: '2019-03-20',
        design_life_years: 10,
        maintenance_cycle_days: 180,
      },
      {
        device_id: 'MRI-001',
        device_type: 'MRI',
        model: 'SIGNA Premier',
        department: '放射科',
        status: 'running',
        purchase_date: '2021-08-10',
        design_life_years: 12,
        maintenance_cycle_days: 365,
      },
      {
        device_id: 'MRI-002',
        device_type: 'MRI',
        model: 'MAGNETOM Vida',
        department: '放射科',
        status: 'maintenance',
        purchase_date: '2018-12-01',
        design_life_years: 12,
        maintenance_cycle_days: 365,
      },
      {
        device_id: 'US-001',
        device_type: '超声',
        model: 'LOGIQ S8',
        department: '超声科',
        status: 'running',
        purchase_date: '2022-01-15',
        design_life_years: 8,
        maintenance_cycle_days: 90,
      },
      {
        device_id: 'DR-001',
        device_type: 'DR',
        model: 'DigitalDiagnost',
        department: '放射科',
        status: 'running',
        purchase_date: '2020-11-30',
        design_life_years: 10,
        maintenance_cycle_days: 180,
      },
      {
        device_id: 'DR-002',
        device_type: 'DR',
        model: 'Luminos Fusion',
        department: '放射科',
        status: 'idle',
        purchase_date: '2017-06-15',
        design_life_years: 10,
        maintenance_cycle_days: 180,
      },
      {
        device_id: 'AN-001',
        device_type: '麻醉机',
        model: 'Apollo A500',
        department: '手术室',
        status: 'running',
        purchase_date: '2021-04-20',
        design_life_years: 10,
        maintenance_cycle_days: 90,
      },
      {
        device_id: 'AN-002',
        device_type: '麻醉机',
        model: 'Fabius Tiro',
        department: '手术室',
        status: 'running',
        purchase_date: '2019-09-01',
        design_life_years: 10,
        maintenance_cycle_days: 90,
      },
      {
        device_id: 'MON-001',
        device_type: '监护仪',
        model: 'BeneVision N17',
        department: 'ICU',
        status: 'running',
        purchase_date: '2022-03-10',
        design_life_years: 8,
        maintenance_cycle_days: 90,
      },
    ];
  }

  private getMockDeviceDetail(deviceId: string): any {
    const devices = this.getMockDevices();
    const device = devices.find((d) => d.device_id === deviceId);
    if (!device) {
      throw new Error(`设备 ${deviceId} 不存在`);
    }

    return {
      ...device,
      current_state: 'warning',
      alert_count: 3,
      latest_reading: {
        temperature: 38.5 + Math.random() * 2,
        pressure: 101.0 + Math.random() * 0.5,
        power_draw: 85000 + Math.random() * 5000,
        vibration: 0.6 + Math.random() * 0.2,
        operating_hours: 15000 + Math.random() * 1000,
        timestamp: new Date().toISOString(),
      },
    };
  }

  private getMockFeatures(deviceId: string): any[] {
    const now = new Date();
    const features = [];

    for (let i = 0; i < 10; i++) {
      const ts = new Date(now.getTime() - i * 3600000);
      features.push({
        timestamp: ts.toISOString(),
        device_id: deviceId,
        state: i < 3 ? 'warning' : 'normal',
        temperature_mean: 36.5 + Math.random() * 3,
        temperature_std: 0.5 + Math.random() * 0.5,
        pressure_mean: 101.0 + Math.random() * 1,
        pressure_std: 0.3 + Math.random() * 0.3,
        power_draw_mean: 80000 + Math.random() * 10000,
        power_draw_std: 5000 + Math.random() * 3000,
        vibration_mean: 0.5 + Math.random() * 0.3,
        vibration_std: 0.1 + Math.random() * 0.1,
      });
    }

    return features;
  }

  private getMockAlerts(severity?: string): any[] {
    const alerts = [
      {
        alert_id: 'ALT-001',
        device_id: 'CT-001',
        sensor_col: 'temperature',
        severity: 'warning',
        start_time: new Date(Date.now() - 3600000).toISOString(),
        end_time: new Date(Date.now() - 1800000).toISOString(),
        event_count: 5,
        max_excess_ratio: 0.25,
      },
      {
        alert_id: 'ALT-002',
        device_id: 'MRI-001',
        sensor_col: 'power_draw',
        severity: 'critical',
        start_time: new Date(Date.now() - 7200000).toISOString(),
        end_time: null,
        event_count: 12,
        max_excess_ratio: 0.55,
      },
      {
        alert_id: 'ALT-003',
        device_id: 'US-001',
        sensor_col: 'vibration',
        severity: 'info',
        start_time: new Date(Date.now() - 1800000).toISOString(),
        end_time: null,
        event_count: 2,
        max_excess_ratio: 0.08,
      },
    ];

    if (severity) {
      return alerts.filter((a) => a.severity === severity);
    }
    return alerts;
  }

  private getMockRecommendations(): any[] {
    return [
      {
        device_id: 'MRI-001',
        device_type: 'MRI',
        priority_score: 85,
        risk_level: 'high',
        failure_prob: 0.72,
        urgency_score: 0.65,
        impact_score: 0.81,
        recommendation: '立即安排维护',
        last_maintenance_date: '2025-10-15',
      },
      {
        device_id: 'CT-001',
        device_type: 'CT',
        priority_score: 68,
        risk_level: 'high',
        failure_prob: 0.55,
        urgency_score: 0.45,
        impact_score: 0.72,
        recommendation: '本周内安排',
        last_maintenance_date: '2025-12-01',
      },
      {
        device_id: 'DR-002',
        device_type: 'DR',
        priority_score: 52,
        risk_level: 'medium',
        failure_prob: 0.40,
        urgency_score: 0.60,
        impact_score: 0.35,
        recommendation: '本周内安排',
        last_maintenance_date: '2024-06-20',
      },
      {
        device_id: 'AN-001',
        device_type: '麻醉机',
        priority_score: 78,
        risk_level: 'high',
        failure_prob: 0.62,
        urgency_score: 0.55,
        impact_score: 0.90,
        recommendation: '立即安排维护',
        last_maintenance_date: '2026-01-10',
      },
      {
        device_id: 'US-001',
        device_type: '超声',
        priority_score: 35,
        risk_level: 'medium',
        failure_prob: 0.30,
        urgency_score: 0.25,
        impact_score: 0.45,
        recommendation: '按周期安排',
        last_maintenance_date: '2026-02-15',
      },
    ];
  }

  private getMockDiagnosis(deviceId: string): any {
    return {
      device_id: deviceId,
      current_state: 'warning',
      degradation_stage: '中期衰退',
      key_indicators: [
        {
          sensor: 'temperature',
          current_value: 38.7,
          baseline: 35.0,
          excess_ratio: 0.106,
          severity: 'warning',
        },
        {
          sensor: 'power_draw',
          current_value: 92000,
          baseline: 80000,
          excess_ratio: 0.15,
          severity: 'warning',
        },
        {
          sensor: 'vibration',
          current_value: 1.2,
          baseline: 0.5,
          excess_ratio: 1.4,
          severity: 'critical',
        },
      ],
      maintenance_history: [
        {
          date: '2025-12-01',
          type: 'preventive',
          result: 'success',
          description: '常规保养',
        },
        {
          date: '2025-10-15',
          type: 'corrective',
          result: 'success',
          description: '故障维修-冷却系统',
        },
        {
          date: '2025-08-20',
          type: 'inspection',
          result: 'success',
          description: '例行巡检',
        },
      ],
      recommendations: [
        '建议本周内进行预防性维护',
        '检查冷却系统运行状态',
        '监测功率曲线变化趋势',
      ],
    };
  }

  private getMockAlert(alertId: string): any {
    const mockAlerts = [
      {
        alert_id: 'ALT-001',
        device_id: 'CT-001',
        sensor_col: 'temperature',
        severity: 'warning',
        start_time: new Date(Date.now() - 3600000).toISOString(),
        end_time: new Date(Date.now() - 1800000).toISOString(),
        event_count: 5,
        max_excess_ratio: 0.25,
        event_types: ['threshold', 'CUSUM'],
      },
      {
        alert_id: 'ALT-002',
        device_id: 'MRI-001',
        sensor_col: 'power_draw',
        severity: 'critical',
        start_time: new Date(Date.now() - 7200000).toISOString(),
        end_time: null,
        event_count: 12,
        max_excess_ratio: 0.55,
        event_types: ['threshold', 'PELT', 'CUSUM'],
      },
      {
        alert_id: 'ALT-003',
        device_id: 'US-001',
        sensor_col: 'vibration',
        severity: 'info',
        start_time: new Date(Date.now() - 1800000).toISOString(),
        end_time: null,
        event_count: 2,
        max_excess_ratio: 0.08,
        event_types: ['threshold'],
      },
    ];

    const alert = mockAlerts.find((a) => a.alert_id === alertId);
    if (!alert) {
      throw new Error(`告警 ${alertId} 不存在`);
    }
    return alert;
  }

  private getMockAlertCountToday(): {
    today_total: number;
    today_critical: number;
    today_warning: number;
    today_info: number;
  } {
    return {
      today_total: 15,
      today_critical: 3,
      today_warning: 7,
      today_info: 5,
    };
  }
}

export default PythonBridge;
