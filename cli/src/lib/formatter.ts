import CliTable3 from 'cli-table3';
type Table = CliTable3.Table;
const Table = CliTable3 as CliTable3 & (new (options?: CliTable3.TableConstructorOptions) => CliTable3.Table);

/**
 * 输出格式类型
 */
export type OutputFormat = 'table' | 'json' | 'text';

/**
 * 统一格式化器
 */
export class Formatter {
  /**
   * 格式化设备列表为指定格式
   */
  static formatDeviceList(devices: any[], format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(devices, null, 2);
    }

    if (format === 'text') {
      return devices
        .map(
          (d) =>
            `${d.device_id} [${d.device_type}] ${d.department} - ${d.status}`
        )
        .join('\n');
    }

    // table format
    const table = new Table({
      head: ['设备ID', '类型', '科室', '状态'],
      colWidths: [15, 12, 15, 12],
    });

    devices.forEach((d) => {
      table.push([d.device_id, d.device_type, d.department, d.status]);
    });

    return table.toString();
  }

  /**
   * 格式化设备详情为指定格式
   */
  static formatDeviceDetail(device: any, format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(device, null, 2);
    }

    if (format === 'text') {
      const lines = [
        `设备ID: ${device.device_id}`,
        `类型: ${device.device_type}`,
        `型号: ${device.model}`,
        `科室: ${device.department}`,
        `购入日期: ${device.purchase_date}`,
        `设计寿命: ${device.design_life_years} 年`,
        `维保周期: ${device.maintenance_cycle_days} 天`,
        `当前状态: ${device.status}`,
        `当前状态: ${device.current_state || 'unknown'}`,
        `告警计数: ${device.alert_count || 0}`,
      ];

      if (device.latest_reading) {
        lines.push('--- 最新传感器读数 ---');
        const lr = device.latest_reading;
        lines.push(
          `  温度: ${lr.temperature?.toFixed(2) || 'N/A'} °C`
        );
        lines.push(
          `  压力: ${lr.pressure?.toFixed(2) || 'N/A'} kPa`
        );
        lines.push(
          `  功率: ${lr.power_draw?.toFixed(2) || 'N/A'} W`
        );
        lines.push(
          `  振动: ${lr.vibration?.toFixed(4) || 'N/A'} mm/s`
        );
        lines.push(`  运行时间: ${lr.operating_hours?.toFixed(1) || 'N/A'} h`);
      }

      return lines.join('\n');
    }

    // table format
    const table = new Table({
      head: ['属性', '值'],
      colWidths: [20, 40],
    });

    const rows = [
      ['设备ID', device.device_id],
      ['类型', device.device_type],
      ['型号', device.model],
      ['科室', device.department],
      ['购入日期', device.purchase_date],
      ['设计寿命', `${device.design_life_years} 年`],
      ['维保周期', `${device.maintenance_cycle_days} 天`],
      ['当前状态', device.status],
      ['设备状态', device.current_state || 'unknown'],
      ['告警计数', device.alert_count || 0],
    ];

    if (device.latest_reading) {
      const lr = device.latest_reading;
      rows.push(['--- 最新传感器读数 ---', '---']);
      rows.push(['温度', `${lr.temperature?.toFixed(2) || 'N/A'} °C`]);
      rows.push(['压力', `${lr.pressure?.toFixed(2) || 'N/A'} kPa`]);
      rows.push(['功率', `${lr.power_draw?.toFixed(2) || 'N/A'} W`]);
      rows.push(['振动', `${lr.vibration?.toFixed(4) || 'N/A'} mm/s`]);
      rows.push(['运行时间', `${lr.operating_hours?.toFixed(1) || 'N/A'} h`]);
    }

    rows.forEach((row) => table.push(row));
    return table.toString();
  }

  /**
   * 格式化特征数据为指定格式
   */
  static formatFeatures(features: any, format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(features, null, 2);
    }

    if (format === 'text') {
      if (!features || features.length === 0) {
        return '无可用特征数据';
      }

      const lines: string[] = [];
      features.forEach((f: any, idx: number) => {
        if (idx === 0) {
          lines.push('--- 特征摘要 ---');
        }
        lines.push(
          `时间: ${f.timestamp}, 设备: ${f.device_id || 'N/A'}`
        );
        if (f.temperature_mean !== undefined) {
          lines.push(
            `  温度: mean=${f.temperature_mean?.toFixed(2)}, std=${f.temperature_std?.toFixed(2)}`
          );
        }
        if (f.pressure_mean !== undefined) {
          lines.push(
            `  压力: mean=${f.pressure_mean?.toFixed(2)}, std=${f.pressure_std?.toFixed(2)}`
          );
        }
        if (f.power_draw_mean !== undefined) {
          lines.push(
            `  功率: mean=${f.power_draw_mean?.toFixed(2)}, std=${f.power_draw_std?.toFixed(2)}`
          );
        }
        if (f.vibration_mean !== undefined) {
          lines.push(
            `  振动: mean=${f.vibration_mean?.toFixed(4)}, std=${f.vibration_std?.toFixed(4)}`
          );
        }
        if (f.state) {
          lines.push(`  状态: ${f.state}`);
        }
      });

      return lines.join('\n');
    }

    // table format
    const table = new Table({
      head: ['时间', '设备ID', '状态', '温度(均值±标准差)', '压力(均值±标准差)', '功率(均值±标准差)', '振动(均值±标准差)'],
      colWidths: [20, 12, 10, 20, 20, 20, 20],
    });

    features.forEach((f: any) => {
      table.push([
        f.timestamp || 'N/A',
        f.device_id || 'N/A',
        f.state || 'N/A',
        f.temperature_mean !== undefined
          ? `${f.temperature_mean?.toFixed(2)}±${f.temperature_std?.toFixed(2)}`
          : 'N/A',
        f.pressure_mean !== undefined
          ? `${f.pressure_mean?.toFixed(2)}±${f.pressure_std?.toFixed(2)}`
          : 'N/A',
        f.power_draw_mean !== undefined
          ? `${f.power_draw_mean?.toFixed(2)}±${f.power_draw_std?.toFixed(2)}`
          : 'N/A',
        f.vibration_mean !== undefined
          ? `${f.vibration_mean?.toFixed(4)}±${f.vibration_std?.toFixed(4)}`
          : 'N/A',
      ]);
    });

    return table.toString();
  }

  /**
   * 格式化错误信息
   */
  static formatError(message: string, code?: number): string {
    const prefix = code ? `[${code}] ` : '';
    return `${prefix}${message}`;
  }

  /**
   * 格式化告警列表为指定格式
   */
  static formatAlertList(alerts: any[], format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(alerts, null, 2);
    }

    if (format === 'text') {
      return alerts
        .map((a) => {
          const start = new Date(a.start_time).toLocaleString('zh-CN');
          const end = a.end_time ? new Date(a.end_time).toLocaleString('zh-CN') : '进行中';
          return `[${a.severity.toUpperCase()}] ${a.device_id} - ${a.sensor_col} (${a.alert_id})`;
        })
        .join('\n');
    }

    // table format with color
    const table = new Table({
      head: ['告警ID', '设备ID', '传感器', '严重等级', '开始时间', '持续', '超标幅度'],
      colWidths: [12, 12, 12, 10, 20, 12, 12],
    });

    alerts.forEach((a) => {
      const startTime = new Date(a.start_time).toLocaleString('zh-CN');
      const endTime = a.end_time
        ? new Date(a.end_time).toLocaleString('zh-CN')
        : '进行中';
      const duration = a.end_time
        ? `${Math.round((new Date(a.end_time).getTime() - new Date(a.start_time).getTime()) / 60000)}分钟`
        : '进行中';
      const excessPct = (a.max_excess_ratio * 100).toFixed(1) + '%';

      // Color severity
      let severityDisplay = a.severity;
      if (a.severity === 'critical') {
        severityDisplay = `\x1b[31m${a.severity}\x1b[0m`; // red
      } else if (a.severity === 'warning') {
        severityDisplay = `\x1b[33m${a.severity}\x1b[0m`; // yellow
      } else {
        severityDisplay = `\x1b[34m${a.severity}\x1b[0m`; // blue
      }

      table.push([
        a.alert_id,
        a.device_id,
        a.sensor_col,
        severityDisplay,
        startTime,
        duration,
        excessPct,
      ]);
    });

    return table.toString();
  }

  /**
   * 格式化告警详情为指定格式
   */
  static formatAlertDetail(alert: any, format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(alert, null, 2);
    }

    if (format === 'text') {
      const startTime = new Date(alert.start_time).toLocaleString('zh-CN');
      const endTime = alert.end_time
        ? new Date(alert.end_time).toLocaleString('zh-CN')
        : '进行中';
      const lines = [
        `告警ID: ${alert.alert_id}`,
        `设备ID: ${alert.device_id}`,
        `传感器类型: ${alert.sensor_col}`,
        `严重等级: ${alert.severity}`,
        `开始时间: ${startTime}`,
        `结束时间: ${endTime}`,
        `事件次数: ${alert.event_count}`,
        `最大超标幅度: ${(alert.max_excess_ratio * 100).toFixed(1)}%`,
      ];

      if (alert.event_types && alert.event_types.length > 0) {
        lines.push(`事件类型: ${alert.event_types.join(', ')}`);
      }

      return lines.join('\n');
    }

    // table format
    const table = new Table({
      head: ['属性', '值'],
      colWidths: [20, 50],
    });

    const startTime = new Date(alert.start_time).toLocaleString('zh-CN');
    const endTime = alert.end_time
      ? new Date(alert.end_time).toLocaleString('zh-CN')
      : '进行中';

    const rows = [
      ['告警ID', alert.alert_id],
      ['设备ID', alert.device_id],
      ['传感器类型', alert.sensor_col],
      ['严重等级', alert.severity],
      ['开始时间', startTime],
      ['结束时间', endTime],
      ['事件次数', alert.event_count.toString()],
      ['最大超标幅度', `${(alert.max_excess_ratio * 100).toFixed(1)}%`],
    ];

    if (alert.event_types && alert.event_types.length > 0) {
      rows.push(['事件类型', alert.event_types.join(', ')]);
    }

    rows.forEach((row) => table.push(row));
    return table.toString();
  }

  /**
   * 格式化今日告警统计
   */
  static formatAlertCount(counts: {
    today_total: number;
    today_critical: number;
    today_warning: number;
    today_info: number;
  }): string {
    const lines = [
      '今日告警统计:',
      `  全部: ${counts.today_total}`,
      `  Critical: ${counts.today_critical}`,
      `  Warning:  ${counts.today_warning}`,
      `  Info:     ${counts.today_info}`,
    ];
    return lines.join('\n');
  }

  /**
   * 格式化维护建议列表为指定格式
   */
  static formatRecommendationList(recommendations: any[], format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(recommendations, null, 2);
    }

    if (format === 'text') {
      return recommendations
        .map((r, idx) => {
          const rank = idx + 1;
          const riskEmoji =
            r.risk_level === 'high' ? '[!]' : r.risk_level === 'medium' ? '[~]' : '[.]';
          return `${rank}. ${r.device_id} [${r.device_type}] ${riskEmoji} 评分:${r.priority_score} - ${r.recommendation}`;
        })
        .join('\n');
    }

    // table format
    const table = new Table({
      head: ['排名', '设备ID', '类型', '优先级分', '风险等级', '故障概率', '紧迫度', '影响度', '建议'],
      colWidths: [6, 12, 8, 10, 8, 10, 8, 8, 20],
    });

    recommendations.forEach((r, idx) => {
      // Color risk level
      let riskDisplay = r.risk_level;
      if (r.risk_level === 'high') {
        riskDisplay = `\x1b[31m${r.risk_level}\x1b[0m`; // red
      } else if (r.risk_level === 'medium') {
        riskDisplay = `\x1b[33m${r.risk_level}\x1b[0m`; // yellow
      } else {
        riskDisplay = `\x1b[32m${r.risk_level}\x1b[0m`; // green
      }

      table.push([
        (idx + 1).toString(),
        r.device_id,
        r.device_type,
        r.priority_score.toString(),
        riskDisplay,
        r.failure_prob.toFixed(2),
        r.urgency_score.toFixed(2),
        r.impact_score.toFixed(2),
        r.recommendation,
      ]);
    });

    return table.toString();
  }

  /**
   * 格式化设备诊断报告为指定格式
   */
  static formatDiagnosis(diagnosis: any, format: OutputFormat): string {
    if (format === 'json') {
      return JSON.stringify(diagnosis, null, 2);
    }

    if (format === 'text') {
      const lines: string[] = [];

      // Header
      lines.push('='.repeat(60));
      lines.push(`设备诊断报告: ${diagnosis.device_id}`);
      lines.push('='.repeat(60));

      // Current state
      lines.push('\n【当前状态】');
      lines.push(`  设备状态: ${diagnosis.current_state}`);
      lines.push(`  衰退阶段: ${diagnosis.degradation_stage}`);

      // Key indicators
      lines.push('\n【关键异常指标】');
      if (diagnosis.key_indicators && diagnosis.key_indicators.length > 0) {
        diagnosis.key_indicators.forEach((ki: any) => {
          const severityMark =
            ki.severity === 'critical' ? '[!]' : ki.severity === 'warning' ? '[~]' : '[.]';
          lines.push(
            `  ${severityMark} ${ki.sensor}: 当前值=${ki.current_value}, 基线=${ki.baseline}, 超标=${(ki.excess_ratio * 100).toFixed(1)}%`
          );
        });
      } else {
        lines.push('  无异常指标');
      }

      // Maintenance history
      lines.push('\n【历史维修记录】');
      if (diagnosis.maintenance_history && diagnosis.maintenance_history.length > 0) {
        diagnosis.maintenance_history.forEach((mh: any) => {
          const typeLabel =
            mh.type === 'preventive'
              ? '预防性维护'
              : mh.type === 'corrective'
              ? '故障维修'
              : '巡检';
          const resultMark = mh.result === 'success' ? '✓' : '✗';
          lines.push(`  ${mh.date} ${typeLabel} ${resultMark}: ${mh.description}`);
        });
      } else {
        lines.push('  无历史维修记录');
      }

      // Recommendations
      lines.push('\n【维护建议】');
      if (diagnosis.recommendations && diagnosis.recommendations.length > 0) {
        diagnosis.recommendations.forEach((rec: string, idx: number) => {
          lines.push(`  ${idx + 1}. ${rec}`);
        });
      } else {
        lines.push('  无特殊建议');
      }

      lines.push('\n' + '='.repeat(60));

      return lines.join('\n');
    }

    // table format - show key indicators as table
    const lines: string[] = [];

    // Device info table
    const infoTable = new Table({
      head: ['属性', '值'],
      colWidths: [20, 40],
    });

    infoTable.push(['设备ID', diagnosis.device_id]);
    infoTable.push(['当前状态', diagnosis.current_state]);
    infoTable.push(['衰退阶段', diagnosis.degradation_stage || 'N/A']);
    lines.push(infoTable.toString());

    // Key indicators table
    if (diagnosis.key_indicators && diagnosis.key_indicators.length > 0) {
      lines.push('\n【关键异常指标】');
      const indicatorTable = new Table({
        head: ['传感器', '当前值', '基线', '超标幅度', '严重程度'],
        colWidths: [12, 12, 12, 12, 12],
      });

      diagnosis.key_indicators.forEach((ki: any) => {
        indicatorTable.push([
          ki.sensor,
          ki.current_value?.toString() || 'N/A',
          ki.baseline?.toString() || 'N/A',
          `${(ki.excess_ratio * 100).toFixed(1)}%`,
          ki.severity,
        ]);
      });
      lines.push(indicatorTable.toString());
    }

    // Maintenance history table
    if (diagnosis.maintenance_history && diagnosis.maintenance_history.length > 0) {
      lines.push('\n【历史维修记录】');
      const historyTable = new Table({
        head: ['日期', '类型', '结果', '描述'],
        colWidths: [12, 12, 8, 40],
      });

      diagnosis.maintenance_history.forEach((mh: any) => {
        const typeLabel =
          mh.type === 'preventive'
            ? '预防性维护'
            : mh.type === 'corrective'
            ? '故障维修'
            : '巡检';
        historyTable.push([mh.date, typeLabel, mh.result, mh.description]);
      });
      lines.push(historyTable.toString());
    }

    // Recommendations
    if (diagnosis.recommendations && diagnosis.recommendations.length > 0) {
      lines.push('\n【维护建议】');
      diagnosis.recommendations.forEach((rec: string, idx: number) => {
        lines.push(`  ${idx + 1}. ${rec}`);
      });
    }

    return lines.join('\n');
  }
}
