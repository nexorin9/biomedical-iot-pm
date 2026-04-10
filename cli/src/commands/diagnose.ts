import { Command } from 'commander';
import { PythonBridge } from '../lib/pythonBridge.js';
import { Formatter, OutputFormat } from '../lib/formatter.js';

/**
 * 创建设备诊断命令
 */
export function createDiagnoseCommand(bridge: PythonBridge): Command {
  const diagnose = new Command();

  diagnose
    .name('diagnose')
    .description('设备详细诊断报告查询命令')
    .version('1.0.0')
    .argument('<device_id>', '设备ID')
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'text')
    .action(async (deviceId: string, options) => {
      try {
        const format = options.format as OutputFormat;
        const diagnosis = await bridge.getDeviceDiagnosis(deviceId);
        console.log(Formatter.formatDiagnosis(diagnosis, format));
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  return diagnose;
}
