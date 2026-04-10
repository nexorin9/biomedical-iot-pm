import * as fs from 'fs';
import * as path from 'path';
import { PythonBridge } from './pythonBridge.js';

/**
 * 简单模板渲染器 - 使用占位符替换
 */
export class ReportRenderer {
  private bridge: PythonBridge;

  constructor(bridge: PythonBridge) {
    this.bridge = bridge;
  }

  /**
   * 渲染周期性维护报告
   */
  async renderPeriodicReport(period: 'daily' | 'weekly' | 'monthly'): Promise<{
    html: string;
    stats: {
      totalDevices: number;
      activeAlerts: number;
      criticalAlerts: number;
      highPriorityCount: number;
    };
  }> {
    // 获取数据
    const [recommendations, alerts, stats] = await Promise.all([
      this.bridge.getRecommendations(),
      this.bridge.getAlerts(undefined, period === 'daily' ? 24 : period === 'weekly' ? 168 : 720),
      this.getStats(),
    ]);

    // 计算统计
    const highPriorityCount = recommendations.filter((r: any) => r.risk_level === 'high').length;
    const criticalAlerts = alerts.filter((a: any) => a.severity === 'critical').length;

    // 生成日期范围描述
    const now = new Date();
    let periodDesc: string;
    let startDate: Date;

    if (period === 'daily') {
      periodDesc = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
      startDate = new Date(now.getTime() - 24 * 3600000);
    } else if (period === 'weekly') {
      const dayOfWeek = now.getDay();
      const diff = dayOfWeek === 0 ? 6 : dayOfWeek - 1;
      startDate = new Date(now.getTime() - (diff + 7) * 24 * 3600000);
      periodDesc = `第${this.getWeekNumber(now)}周`;
    } else {
      periodDesc = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
      startDate = new Date(now.getFullYear(), now.getMonth(), 1);
    }

    // 生成 HTML
    const html = this.generateReportHTML({
      period,
      periodDesc,
      generatedAt: now.toISOString(),
      totalDevices: stats.totalDevices || 0,
      activeAlerts: alerts.length,
      criticalAlerts,
      highPriorityCount,
      recommendations: recommendations.slice(0, 20),
      alerts: alerts.slice(0, 30),
      riskDistribution: this.calculateRiskDistribution(recommendations),
    });

    return {
      html,
      stats: {
        totalDevices: stats.totalDevices || 0,
        activeAlerts: alerts.length,
        criticalAlerts,
        highPriorityCount,
      },
    };
  }

  private async getStats(): Promise<any> {
    try {
      const mockStats = {
        totalDevices: 20,
        activeAlerts: 12,
        criticalAlerts: 3,
      };
      return mockStats;
    } catch {
      return { totalDevices: 0, activeAlerts: 0, criticalAlerts: 0 };
    }
  }

  private calculateRiskDistribution(recommendations: any[]): { high: number; medium: number; low: number } {
    const dist = { high: 0, medium: 0, low: 0 };
    for (const r of recommendations) {
      if (r.risk_level === 'high') dist.high++;
      else if (r.risk_level === 'medium') dist.medium++;
      else dist.low++;
    }
    return dist;
  }

  private getWeekNumber(date: Date): number {
    const startOfYear = new Date(date.getFullYear(), 0, 1);
    const days = Math.floor((date.getTime() - startOfYear.getTime()) / (24 * 3600000));
    return Math.ceil((days + startOfYear.getDay() + 1) / 7);
  }

  private generateReportHTML(data: {
    period: string;
    periodDesc: string;
    generatedAt: string;
    totalDevices: number;
    activeAlerts: number;
    criticalAlerts: number;
    highPriorityCount: number;
    recommendations: any[];
    alerts: any[];
    riskDistribution: { high: number; medium: number; low: number };
  }): string {
    const {
      period,
      periodDesc,
      generatedAt,
      totalDevices,
      activeAlerts,
      criticalAlerts,
      highPriorityCount,
      recommendations,
      alerts,
      riskDistribution,
    } = data;

    // 格式化日期
    const formatDate = (iso: string) => {
      const d = new Date(iso);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    };

    // 风险等级颜色
    const getRiskColor = (level: string) => {
      if (level === 'high') return '#dc3545';
      if (level === 'medium') return '#ffc107';
      return '#28a745';
    };

    // 告警严重等级颜色
    const getSeverityColor = (severity: string) => {
      if (severity === 'critical') return '#dc3545';
      if (severity === 'warning') return '#ffc107';
      return '#17a2b8';
    };

    // 优先级表格行
    const recRows = recommendations.map((r: any, i: number) => `
      <tr>
        <td>${i + 1}</td>
        <td><strong>${r.device_id}</strong></td>
        <td>${r.device_type}</td>
        <td>
          <div style="background:#e9ecef;border-radius:4px;padding:2px 8px;display:inline-block">
            <span style="font-weight:bold;color:${getRiskColor(r.risk_level)}">${r.priority_score}</span>/100
          </div>
        </td>
        <td><span style="background:${getRiskColor(r.risk_level)};color:white;padding:2px 8px;border-radius:4px;font-size:12px">${r.risk_level.toUpperCase()}</span></td>
        <td>${r.last_maintenance_date || '-'}</td>
        <td><span style="color:${getRiskColor(r.risk_level)}">${r.recommendation}</span></td>
      </tr>
    `).join('');

    // 告警汇总行
    const alertRows = alerts.map((a: any) => `
      <tr>
        <td>${a.device_id}</td>
        <td>${a.sensor_col}</td>
        <td><span style="background:${getSeverityColor(a.severity)};color:white;padding:2px 8px;border-radius:4px;font-size:12px">${a.severity.toUpperCase()}</span></td>
        <td>${formatDate(a.start_time)}</td>
        <td>${a.event_count}</td>
        <td>${(a.max_excess_ratio * 100).toFixed(1)}%</td>
      </tr>
    `).join('');

    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>医疗设备维护报告 - ${periodDesc}</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; font-size: 14px; color: #333; background: #f5f5f5; padding: 20px; }
    .container { max-width: 1200px; margin: 0 auto; background: white; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); overflow: hidden; }
    .header { background: linear-gradient(135deg, #1e88e5 0%, #1565c0 100%); color: white; padding: 30px; }
    .header h1 { font-size: 24px; margin-bottom: 8px; }
    .header .subtitle { opacity: 0.9; font-size: 14px; }
    .header .meta { margin-top: 15px; font-size: 13px; opacity: 0.8; }
    .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; background: #e0e0e0; }
    .stat-card { background: white; padding: 20px; text-align: center; }
    .stat-card .value { font-size: 32px; font-weight: bold; color: #1e88e5; }
    .stat-card .label { font-size: 13px; color: #666; margin-top: 5px; }
    .stat-card.critical .value { color: #dc3545; }
    .stat-card.warning .value { color: #ffc107; }
    .section { padding: 25px 30px; border-bottom: 1px solid #eee; }
    .section:last-child { border-bottom: none; }
    .section h2 { font-size: 18px; color: #1e88e5; margin-bottom: 15px; padding-bottom: 8px; border-bottom: 2px solid #1e88e5; display: inline-block; }
    .risk-summary { display: flex; gap: 20px; margin-bottom: 20px; }
    .risk-badge { padding: 8px 16px; border-radius: 4px; font-weight: bold; color: white; }
    .risk-badge.high { background: #dc3545; }
    .risk-badge.medium { background: #ffc107; color: #333; }
    .risk-badge.low { background: #28a745; }
    table { width: 100%; border-collapse: collapse; margin-top: 15px; font-size: 13px; }
    th { background: #f8f9fa; padding: 12px 8px; text-align: left; font-weight: 600; border-bottom: 2px solid #dee2e6; }
    td { padding: 10px 8px; border-bottom: 1px solid #eee; }
    tr:hover { background: #f8f9fa; }
    .footer { background: #f8f9fa; padding: 15px 30px; text-align: center; font-size: 12px; color: #666; }
    .footer .system { color: #1e88e5; font-weight: 500; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>医疗设备预测性维护报告</h1>
      <div class="subtitle">${periodDesc}</div>
      <div class="meta">
        生成时间: ${formatDate(generatedAt)} | 报告周期: ${period === 'daily' ? '日报' : period === 'weekly' ? '周报' : '月报'}
      </div>
    </div>

    <div class="stats">
      <div class="stat-card">
        <div class="value">${totalDevices}</div>
        <div class="label">设备总数</div>
      </div>
      <div class="stat-card warning">
        <div class="value">${activeAlerts}</div>
        <div class="label">活跃告警</div>
      </div>
      <div class="stat-card critical">
        <div class="value">${criticalAlerts}</div>
        <div class="label">严重告警</div>
      </div>
      <div class="stat-card">
        <div class="value">${highPriorityCount}</div>
        <div class="label">高优先级建议</div>
      </div>
    </div>

    <div class="section">
      <h2>风险等级分布</h2>
      <div class="risk-summary">
        <div class="risk-badge high">高风险: ${riskDistribution.high} 台</div>
        <div class="risk-badge medium">中风险: ${riskDistribution.medium} 台</div>
        <div class="risk-badge low">低风险: ${riskDistribution.low} 台</div>
      </div>
    </div>

    <div class="section">
      <h2>维护优先级清单 (Top 20)</h2>
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>设备ID</th>
            <th>类型</th>
            <th>优先级评分</th>
            <th>风险等级</th>
            <th>上次维保</th>
            <th>建议操作</th>
          </tr>
        </thead>
        <tbody>
          ${recRows || '<tr><td colspan="7" style="text-align:center;color:#999">暂无数据</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="section">
      <h2>告警汇总</h2>
      <table>
        <thead>
          <tr>
            <th>设备ID</th>
            <th>传感器</th>
            <th>严重等级</th>
            <th>发生时间</th>
            <th>事件数</th>
            <th>超标幅度</th>
          </tr>
        </thead>
        <tbody>
          ${alertRows || '<tr><td colspan="6" style="text-align:center;color:#999">暂无数据</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="footer">
      <span class="system">biomedical-iot-pm</span> 医疗设备IoT预测性维护预警系统 v1.0.0<br>
      本报告由系统自动生成，仅供参考
    </div>
  </div>
</body>
</html>`;
  }
}

export default ReportRenderer;
