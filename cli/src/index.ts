#!/usr/bin/env node

import { Command } from 'commander';
import { PythonBridge } from './lib/pythonBridge.js';
import { createDeviceCommand } from './commands/device.js';
import { createAlertCommand } from './commands/alert.js';
import { createRecommendationCommand } from './commands/recommendation.js';
import { createDiagnoseCommand } from './commands/diagnose.js';
import { createReportCommand } from './commands/report.js';
import { showHelp as showPythonHelp } from './main.js';

const program = new Command();

// 初始化 Python Bridge（使用默认 host 或环境变量）
const defaultHost = process.env.PYTHON_API_HOST || 'http://localhost:8765';
const bridge = new PythonBridge(defaultHost);

// 全局选项
program
  .name('pm')
  .description('医疗设备IoT预测性维护预警系统 CLI工具')
  .version('1.0.0')
  .option('-h, --host <url>', 'Python API 主机地址', defaultHost)
  .option('-m, --mock', '启用模拟模式（无需真实API服务）', false)
  .option('-o, --output <type>', '默认输出格式 (table|json|text)', 'table')
  .option('--python', '使用 Python CLI 模式（直接调用 Python 而非 HTTP）')
  .option('--python-bin <path>', '指定 Python 可执行文件路径')
  .option('--venv <path>', '指定虚拟环境路径');

// 预检查钩子
program.on('option:mock', () => {
  bridge.enableMock();
  console.warn('注意: 模拟模式已启用，将使用模拟数据');
});

program.on('option:python', () => {
  // 延迟导入避免循环依赖
  import('./main.js').then(({ runPythonCli }) => {
    const args = process.argv.slice(2).filter(a => !a.startsWith('--python'));
    const options: any = {};
    const pythonArgs: string[] = [];

    for (let i = 0; i < args.length; i++) {
      const arg = args[i];
      if (arg === '--python-bin' && i + 1 < args.length) {
        options.pythonBin = args[++i];
      } else if (arg === '--venv' && i + 1 < args.length) {
        options.venvPath = args[++i];
      } else {
        pythonArgs.push(arg);
      }
    }

    const result = runPythonCli(pythonArgs, options);
    process.exit(result.exitCode);
  }).catch((err) => {
    console.error('错误: 无法启动 Python CLI 模式');
    console.error(err.message);
    process.exit(1);
  });
});

// 命令不存在时的处理 - 使用 command:* 事件捕获未知命令
program.on('command:*', (operands) => {
  const invalidCommand = operands[0];

  // 检查是否是 Python CLI 命令
  if (invalidCommand === 'python' || invalidCommand === 'py') {
    const remainingArgs = process.argv.slice(3);
    import('./main.js').then(({ runPythonCli }) => {
      const options: any = {};
      const pythonArgs: string[] = [];

      for (let i = 0; i < remainingArgs.length; i++) {
        const arg = remainingArgs[i];
        if (arg === '--python-bin' && i + 1 < remainingArgs.length) {
          options.pythonBin = remainingArgs[++i];
        } else if (arg === '--venv' && i + 1 < remainingArgs.length) {
          options.venvPath = remainingArgs[++i];
        } else {
          pythonArgs.push(arg);
        }
      }

      const result = runPythonCli(pythonArgs, options);
      process.exit(result.exitCode);
    }).catch((err) => {
      console.error('错误: 无法启动 Python CLI 模式');
      console.error(err.message);
      process.exit(1);
    });
    return;
  }

  console.error(`错误: 未知命令 '${invalidCommand}'`);
  console.error('\n可用命令:');
  console.error('  pm device list                    - 列出所有设备');
  console.error('  pm device status <device_id>       - 查询设备详情');
  console.error('  pm device features <device_id>      - 查询设备特征');
  console.error('  pm alert list [--severity=]         - 列出告警');
  console.error('  pm alert detail <alert_id>         - 告警详情');
  console.error('  pm alert count [--today]           - 告警统计');
  console.error('  pm recommendation list [--top=]   - 维护建议');
  console.error('  pm diagnose <device_id>            - 设备诊断');
  console.error('  pm report generate --period <type> - 生成报告');
  console.error('\n全局选项:');
  console.error('  -h, --host <url>   API 主机地址 (默认: http://localhost:8765)');
  console.error('  -m, --mock         启用模拟模式');
  console.error('  -o, --output <type> 输出格式 (table|json|text)');
  console.error('  --python           使用 Python CLI 模式');
  console.error('\n查看详细帮助: pm --help');
  process.exit(1);
});

// 注册命令
program.addCommand(createDeviceCommand(bridge));
program.addCommand(createAlertCommand(bridge));
program.addCommand(createRecommendationCommand(bridge));
program.addCommand(createDiagnoseCommand(bridge));
program.addCommand(createReportCommand(bridge));

// 全局错误处理
process.on('uncaughtException', (error) => {
  console.error('错误: 未捕获的异常');
  console.error(error.message);
  if (process.env.DEBUG) {
    console.error(error.stack);
  }
  process.exit(1);
});

process.on('unhandledRejection', (reason: any) => {
  console.error('错误: 未处理的 Promise 拒绝');
  console.error(reason?.message || reason);
  if (process.env.DEBUG) {
    console.error(reason?.stack || reason);
  }
  process.exit(1);
});

// 解析命令行参数
program.parse(process.argv);

// 如果没有提供任何命令，显示帮助
if (process.argv.length === 2) {
  program.help();
}
