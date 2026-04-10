import { Command } from 'commander';
import { PythonBridge } from '../lib/pythonBridge.js';
import { Formatter, OutputFormat } from '../lib/formatter.js';

/**
 * 创建设备查询命令
 */
export function createDeviceCommand(bridge: PythonBridge): Command {
  const device = new Command();

  device
    .name('device')
    .description('设备状态查询命令')
    .version('1.0.0');

  // device list - 列出所有设备
  device
    .command('list')
    .description('列出所有设备')
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (options) => {
      try {
        const format = options.format as OutputFormat;
        const devices = await bridge.getDevices();

        if (devices.length === 0) {
          console.log('未找到设备');
          return;
        }

        console.log(Formatter.formatDeviceList(devices, format));
        console.log(`\n共 ${devices.length} 台设备`);
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  // device status - 查询设备详情
  device
    .command('status <device_id>')
    .description('查询设备详细信息')
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (deviceId: string, options) => {
      try {
        const format = options.format as OutputFormat;
        const device = await bridge.getDevice(deviceId);
        console.log(Formatter.formatDeviceDetail(device, format));
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  // device features - 查询设备特征
  device
    .command('features <device_id>')
    .description('查询设备特征数据')
    .option('-s, --start <date>', '开始时间 (ISO格式)')
    .option('-e, --end <date>', '结束时间 (ISO格式)')
    .option('-f, --format <type>', '输出格式 (table|json|text)', 'table')
    .action(async (deviceId: string, options) => {
      try {
        const format = options.format as OutputFormat;
        const features = await bridge.getDeviceFeatures(
          deviceId,
          options.start,
          options.end
        );

        if (features.length === 0) {
          console.log(`设备 ${deviceId} 暂无特征数据`);
          return;
        }

        console.log(Formatter.formatFeatures(features, format));
        console.log(`\n共 ${features.length} 条特征记录`);
      } catch (error: any) {
        console.error(Formatter.formatError(error.message));
        process.exit(1);
      }
    });

  return device;
}
