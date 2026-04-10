#!/usr/bin/env node

/**
 * Python CLI Wrapper
 *
 * 此模块提供直接调用 Python CLI 的能力，作为 HTTP API 的替代方案。
 * 当 Python 服务未启动时，可以通过此 wrapper 直接调用 Python 命令。
 *
 * 用法: node dist/main.js <command> [args]
 *       pm --python <command> [args]
 */

import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';
import { fileURLToPath } from 'url';

// ESM 模块中使用 import.meta.url 获取 __dirname 等价
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PYTHON_ENTRY = path.resolve(__dirname, '../../src/main.py');

interface CliOptions {
  pythonBin?: string;
  venvPath?: string;
  timeout?: number;
}

/**
 * 查找 Python 可执行文件
 */
function findPython(pythonBin?: string, venvPath?: string): string | null {
  // 1. 显式指定
  if (pythonBin) {
    if (fs.existsSync(pythonBin)) return pythonBin;
    // 可能是 venv 中的 python
    if (venvPath) {
      const venvPython = path.join(venvPath, 'Scripts', 'python.exe');
      if (fs.existsSync(venvPython)) return venvPython;
    }
  }

  // 2. venv 中的 Python
  if (venvPath) {
    const venvPython = path.join(venvPath, 'Scripts', 'python.exe');
    if (fs.existsSync(venvPython)) return venvPython;
    // Linux/Mac
    const venvPythonUnix = path.join(venvPath, 'bin', 'python');
    if (fs.existsSync(venvPythonUnix)) return venvPythonUnix;
  }

  // 3. 系统 Python
  const candidates = ['python3', 'python', 'py'];
  for (const candidate of candidates) {
    try {
      const result = spawnSync(candidate, ['--version']);
      if (result.status === 0) return candidate;
    } catch {
      // 继续尝试下一个
    }
  }

  return null;
}

/**
 * 同步 spawn
 */
function spawnSync(
  command: string,
  args: string[],
  options?: any
): { status: number; stdout: string; stderr: string } {
  const { spawnSync: nativeSpawnSync } = require('child_process');
  return nativeSpawnSync(command, args, {
    encoding: 'utf-8',
    ...options,
  });
}

/**
 * 运行 Python CLI
 */
function runPythonCli(
  args: string[],
  options: CliOptions = {}
): { success: boolean; exitCode: number } {
  const { timeout = 30000 } = options;

  // 查找 Python
  const python = findPython(options.pythonBin, options.venvPath);

  if (!python) {
    console.error('错误: 未找到 Python 可执行文件');
    console.error('请确保已安装 Python 3.8+');
    console.error('或激活虚拟环境:');
    console.error('  Windows: .\\venv\\Scripts\\activate');
    console.error('  Linux/Mac: source venv/bin/activate');
    return { success: false, exitCode: 1 };
  }

  // 检查 Python CLI 入口文件是否存在
  if (!fs.existsSync(PYTHON_ENTRY)) {
    console.error(`错误: Python CLI 入口文件不存在: ${PYTHON_ENTRY}`);
    console.error('请先完成 Python API 实现（Task 24-26）');
    return { success: false, exitCode: 1 };
  }

  // 构建命令
  const pythonArgs = [PYTHON_ENTRY, ...args];

  console.error(`[Python CLI] ${python} ${pythonArgs.join(' ')}`);

  // 执行
  try {
    const result = spawnSync(python, pythonArgs, {
      timeout,
      stdio: 'inherit',
    });

    return {
      success: result.status === 0,
      exitCode: result.status ?? 1,
    };
  } catch (error: any) {
    console.error(`错误: Python CLI 执行失败: ${error.message}`);
    return { success: false, exitCode: 1 };
  }
}

/**
 * 显示帮助信息
 */
function showHelp(): void {
  console.log(`
Python CLI Wrapper for biomedical-iot-pm

用法:
  node dist/main.js <command> [args]  直接调用 Python CLI
  pm --python <command> [args]        通过 npm package 调用

可用命令:
  device list                          列出设备
  device status <device_id>            设备详情
  device features <device_id>           设备特征
  alert list [--severity=critical]      告警列表
  alert detail <alert_id>              告警详情
  recommendation list [--top=10]        维护建议
  diagnose <device_id>                  设备诊断
  generate --period=[daily|weekly]     生成报告

选项:
  --python-bin <path>    指定 Python 可执行文件路径
  --venv <path>          指定虚拟环境路径
  --timeout <ms>         命令超时（毫秒）

示例:
  node dist/main.js device list
  node dist/main.js alert list --severity=critical
  pm --python generate --period=weekly
`);
}

// 主入口
function main(): void {
  const args = process.argv.slice(2);

  // 解析选项
  const options: CliOptions = {};
  const pythonArgs: string[] = [];

  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === '--help' || arg === '-h') {
      showHelp();
      process.exit(0);
    } else if (arg === '--python-bin' && i + 1 < args.length) {
      options.pythonBin = args[++i];
    } else if (arg === '--venv' && i + 1 < args.length) {
      options.venvPath = args[++i];
    } else if (arg === '--timeout' && i + 1 < args.length) {
      options.timeout = parseInt(args[++i], 10);
    } else {
      pythonArgs.push(arg);
    }
  }

  if (pythonArgs.length === 0) {
    showHelp();
    process.exit(0);
  }

  const result = runPythonCli(pythonArgs, options);
  process.exit(result.exitCode);
}

// 导出供外部调用
export { runPythonCli, findPython, showHelp };

// 判断是否直接运行此脚本（而非被导入）
// 在 ESM 中，通过比较 import.meta.url 和 process.argv[1] 判断
function isMainModule(): boolean {
  try {
    // import.meta.url 是 file:// URL 格式，process.argv[1] 是文件系统路径
    const currentFilePath = fileURLToPath(import.meta.url);
    const arg1 = process.argv[1];
    if (!arg1) return false;
    // 比较绝对路径
    return currentFilePath === path.resolve(arg1);
  } catch {
    return false;
  }
}

// 如果直接运行此脚本，则执行主函数
if (isMainModule()) {
  main();
}
