import { Command } from 'commander';
import { PythonBridge } from '../lib/pythonBridge.js';
import { Formatter, OutputFormat } from '../lib/formatter.js';
import * as fs from 'fs';
import * as path from 'path';

/**
 * 创建维护建议命令
 */
export function createRecommendationCommand(bridge: PythonBridge): Command {
  const recommendation = new Command();

  recommendation
    .name('recommendation')
    .description('维护优先级建议查询命令')
    .version('1.0.0');

  // recommendation list - 列出维护优先级清单
  recommendation
    .command('list')
    .description('列出设备维护优先级清单（降序排列）')
    .option('-t, --top <N>', '只显示前N条', parseInt)
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (options) => {
      try {
        const format = options.format as OutputFormat;
        const recommendations = await bridge.getRecommendations(options.top);

        if (recommendations.length === 0) {
          console.log('未找到维护建议');
          return;
        }

        console.log(Formatter.formatRecommendationList(recommendations, format));
        console.log(`\n共 ${recommendations.length} 条建议`);
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  // recommendation export - 导出建议为CSV或JSON文件
  recommendation
    .command('export')
    .description('导出维护建议到文件')
    .option('-o, --filepath <file>', '输出文件路径')
    .option('-f, --format <type>', '文件格式 (csv|json)', 'csv')
    .action(async (options) => {
      try {
        if (!options.filepath) {
          console.error(Formatter.formatError('错误: 必须指定输出文件路径 (--filepath <file>)'));
          process.exit(1);
        }
        const recommendations = await bridge.getRecommendations();
        const outputPath = options.filepath;

        let content: string;
        if (options.format === 'json') {
          content = JSON.stringify(recommendations, null, 2);
        } else {
          // CSV format
          const headers = [
            'device_id',
            'device_type',
            'priority_score',
            'risk_level',
            'failure_prob',
            'urgency_score',
            'impact_score',
            'recommendation',
            'last_maintenance_date',
          ];
          const rows = recommendations.map((r: any) =>
            headers.map((h) => {
              const val = r[h];
              if (val === null || val === undefined) return '';
              if (typeof val === 'string' && val.includes(',')) {
                return `"${val}"`;
              }
              return String(val);
            }).join(',')
          );
          content = [headers.join(','), ...rows].join('\n');
        }

        // Ensure directory exists
        const dir = path.dirname(outputPath);
        if (!fs.existsSync(dir)) {
          fs.mkdirSync(dir, { recursive: true });
        }

        fs.writeFileSync(outputPath, content, 'utf-8');
        console.log(`已导出 ${recommendations.length} 条建议到 ${outputPath}`);
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  return recommendation;
}
