import { Command } from 'commander';
import * as http from 'http';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { PythonBridge } from '../lib/pythonBridge.js';
import { ReportRenderer } from '../lib/reportRenderer.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

/**
 * 创建报告命令
 */
export function createReportCommand(bridge: PythonBridge): Command {
  const report = new Command();
  const renderer = new ReportRenderer(bridge);

  report
    .name('report')
    .description('报告生成与管理命令')
    .version('1.0.0');

  // report generate - 生成周期性报告
  report
    .command('generate')
    .description('生成周期性维护报告 (HTML格式)')
    .requiredOption('-p, --period <type>', '报告周期 (daily|weekly|monthly)')
    .option('-o, --output <dir>', '输出目录', 'data/reports')
    .action(async (options) => {
      try {
        const period = options.period as 'daily' | 'weekly' | 'monthly';
        if (!['daily', 'weekly', 'monthly'].includes(period)) {
          console.error('错误: period 必须是 daily、weekly 或 monthly 之一');
          process.exit(1);
        }

        console.log(`正在生成 ${period === 'daily' ? '日报' : period === 'weekly' ? '周报' : '月报'}...`);

        const { html, stats } = await renderer.renderPeriodicReport(period);

        // 确保输出目录存在
        const outputDir = path.resolve(process.cwd(), options.output);
        if (!fs.existsSync(outputDir)) {
          fs.mkdirSync(outputDir, { recursive: true });
        }

        // 生成文件名
        const now = new Date();
        const dateStr = now.getFullYear().toString() +
          String(now.getMonth() + 1).padStart(2, '0') +
          String(now.getDate()).padStart(2, '0');
        const filename = `report_${period}_${dateStr}.html`;
        const filepath = path.join(outputDir, filename);

        // 写入文件
        fs.writeFileSync(filepath, html, 'utf-8');

        console.log(`\n✅ 报告生成成功!`);
        console.log(`📄 文件路径: ${filepath}`);
        console.log(`\n📊 报告摘要:`);
        console.log(`   - 设备总数: ${stats.totalDevices}`);
        console.log(`   - 活跃告警: ${stats.activeAlerts}`);
        console.log(`   - 严重告警: ${stats.criticalAlerts}`);
        console.log(`   - 高优先级建议: ${stats.highPriorityCount}`);
      } catch (error: any) {
        console.error(`❌ 报告生成失败: ${error.message}`);
        process.exit(1);
      }
    });

  // report list - 列出已生成的报告
  report
    .command('list')
    .description('列出已生成的报告文件')
    .option('-d, --dir <directory>', '报告目录', 'data/reports')
    .action(async (options) => {
      try {
        const reportsDir = path.resolve(process.cwd(), options.dir);

        if (!fs.existsSync(reportsDir)) {
          console.log(`报告目录不存在: ${reportsDir}`);
          console.log(`请先运行 'pm report generate --period <type> -o ${options.dir}' 生成报告`);
          return;
        }

        const files = fs.readdirSync(reportsDir)
          .filter(f => f.startsWith('report_') && f.endsWith('.html'))
          .map(f => {
            const filepath = path.join(reportsDir, f);
            const stats = fs.statSync(filepath);
            return {
              name: f,
              path: filepath,
              size: stats.size,
              modified: stats.mtime,
            };
          })
          .sort((a, b) => b.modified.getTime() - a.modified.getTime());

        if (files.length === 0) {
          console.log('暂无生成的报告');
          console.log(`请运行 'pm report generate --period <type>' 生成报告`);
          return;
        }

        console.log(`\n已生成报告 (${files.length} 个):\n`);
        console.log('文件名'.padEnd(40) + '大小'.padStart(12) + '  修改时间');
        console.log('-'.repeat(70));
        for (const file of files) {
          const sizeStr = file.size < 1024
            ? `${file.size}B`
            : file.size < 1024 * 1024
              ? `${(file.size / 1024).toFixed(1)}KB`
              : `${(file.size / (1024 * 1024)).toFixed(1)}MB`;
          const modTime = `${file.modified.getFullYear()}-${String(file.modified.getMonth() + 1).padStart(2, '0')}-${String(file.modified.getDate()).padStart(2, '0')} ${String(file.modified.getHours()).padStart(2, '0')}:${String(file.modified.getMinutes()).padStart(2, '0')}`;
          console.log(file.name.padEnd(40) + sizeStr.padStart(10) + '  ' + modTime);
        }
        console.log();
      } catch (error: any) {
        console.error(`❌ 列出报告失败: ${error.message}`);
        process.exit(1);
      }
    });

  // report serve - 启动HTTP服务器预览报告
  report
    .command('serve')
    .description('启动HTTP服务器预览报告')
    .option('-p, --port <number>', '端口号', '8080')
    .option('-d, --dir <directory>', '报告目录', 'data/reports')
    .action(async (options) => {
      try {
        const port = parseInt(options.port, 10);
        if (isNaN(port) || port < 1 || port > 65535) {
          console.error('错误: 端口号必须是 1-65535 之间的有效数字');
          process.exit(1);
        }

        const reportsDir = path.resolve(process.cwd(), options.dir);

        if (!fs.existsSync(reportsDir)) {
          fs.mkdirSync(reportsDir, { recursive: true });
        }

        // 创建简单的静态文件服务器
        const mimeTypes: Record<string, string> = {
          '.html': 'text/html',
          '.css': 'text/css',
          '.js': 'application/javascript',
          '.json': 'application/json',
          '.png': 'image/png',
          '.jpg': 'image/jpeg',
          '.gif': 'image/gif',
          '.svg': 'image/svg+xml',
          '.ico': 'image/x-icon',
        };

        const server = http.createServer((req, res) => {
          let filepath = path.join(reportsDir, req.url === '/' ? 'index.html' : req.url || 'index.html');

          // 安全检查：防止目录遍历
          if (!filepath.startsWith(reportsDir)) {
            res.writeHead(403);
            res.end('Forbidden');
            return;
          }

          const ext = path.extname(filepath).toLowerCase();
          const contentType = mimeTypes[ext] || 'application/octet-stream';

          fs.readFile(filepath, (err, content) => {
            if (err) {
              if (err.code === 'ENOENT') {
                // 生成目录索引页
                const files = fs.readdirSync(reportsDir)
                  .filter(f => f.startsWith('report_') && f.endsWith('.html'))
                  .sort()
                  .reverse();

                const fileList = files.map(f => {
                  const stats = fs.statSync(path.join(reportsDir, f));
                  const modTime = `${stats.mtime.getFullYear()}-${String(stats.mtime.getMonth() + 1).padStart(2, '0')}-${String(stats.mtime.getDate()).padStart(2, '0')}`;
                  return `<li><a href="${f}">${f}</a> <span class="date">${modTime}</span></li>`;
                }).join('');

                const html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>报告预览服务器</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
    h1 { color: #1e88e5; }
    ul { list-style: none; padding: 0; }
    li { padding: 10px; border-bottom: 1px solid #eee; }
    li:hover { background: #f5f5f5; }
    a { color: #1e88e5; text-decoration: none; font-weight: 500; }
    a:hover { text-decoration: underline; }
    .date { color: #999; font-size: 13px; margin-left: 10px; }
    .empty { color: #666; font-style: italic; }
  </style>
</head>
<body>
  <h1>📋 报告预览服务器</h1>
  <p>报告目录: <code>${reportsDir}</code></p>
  <p>服务器端口: ${port}</p>
  <h2>可用报告</h2>
  ${files.length > 0 ? `<ul>${fileList}</ul>` : '<p class="empty">暂无报告文件，请先运行 report generate</p>'}
</body>
</html>`;
                res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
                res.end(html);
              } else {
                res.writeHead(500);
                res.end('Server Error');
              }
            } else {
              res.writeHead(200, { 'Content-Type': contentType });
              res.end(content);
            }
          });
        });

        server.listen(port, () => {
          console.log(`\n🚀 报告预览服务器已启动`);
          console.log(`📂 报告目录: ${reportsDir}`);
          console.log(`🌐 访问地址: http://localhost:${port}/`);
          console.log(`\n按 Ctrl+C 停止服务器\n`);
        });

        server.on('error', (err: any) => {
          if (err.code === 'EADDRINUSE') {
            console.error(`❌ 端口 ${port} 已被占用，请使用其他端口或先停止占用该端口的进程`);
          } else {
            console.error(`❌ 服务器错误: ${err.message}`);
          }
          process.exit(1);
        });
      } catch (error: any) {
        console.error(`❌ 启动服务器失败: ${error.message}`);
        process.exit(1);
      }
    });

  return report;
}
