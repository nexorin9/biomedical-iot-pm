import { Command } from 'commander';
import { PythonBridge } from '../lib/pythonBridge.js';
import { Formatter, OutputFormat } from '../lib/formatter.js';

/**
 * 创建告警查询命令
 */
export function createAlertCommand(bridge: PythonBridge): Command {
  const alert = new Command();

  alert
    .name('alert')
    .description('告警列表查询命令')
    .version('1.0.0');

  // alert list - 列出告警列表
  alert
    .command('list')
    .description('列出告警列表（支持按严重等级和时间范围过滤）')
    .option('-s, --severity <level>', '严重等级过滤 (critical|warning|info)')
    .option('-h, --hours <N>', '查询最近N小时的告警', parseInt)
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (options) => {
      try {
        const format = options.format as OutputFormat;
        const alerts = await bridge.getAlerts(options.severity, options.hours);

        if (alerts.length === 0) {
          console.log('未找到告警');
          return;
        }

        console.log(Formatter.formatAlertList(alerts, format));
        console.log(`\n共 ${alerts.length} 条告警`);
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  // alert detail - 查询告警详情
  alert
    .command('detail <alert_id>')
    .description('查询告警详细信息')
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (alertId: string, options) => {
      try {
        const format = options.format as OutputFormat;
        const detail = await bridge.getAlert(alertId);
        console.log(Formatter.formatAlertDetail(detail, format));
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  // alert count - 统计告警数量
  alert
    .command('count')
    .description('统计告警数量')
    .option('--today', '统计今日告警数量', false)
    .option('-s, --severity <level>', '按严重等级统计 (critical|warning|info)')
    .action(async (options) => {
      try {
        if (options.today) {
          const counts = await bridge.getAlertCountToday();
          console.log(Formatter.formatAlertCount(counts));
        } else if (options.severity) {
          const alerts = await bridge.getAlerts(options.severity);
          console.log(`${options.severity} 告警总数: ${alerts.length}`);
        } else {
          const alerts = await bridge.getAlerts();
          const critical = alerts.filter((a: any) => a.severity === 'critical').length;
          const warning = alerts.filter((a: any) => a.severity === 'warning').length;
          const info = alerts.filter((a: any) => a.severity === 'info').length;
          console.log('告警统计:');
          console.log(`  Critical: ${critical}`);
          console.log(`  Warning:  ${warning}`);
          console.log(`  Info:     ${info}`);
          console.log(`  总计:     ${alerts.length}`);
        }
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  return alert;
}
