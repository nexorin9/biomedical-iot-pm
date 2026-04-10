# 医疗设备IoT预测性维护预警系统

## 项目概述

医疗设备IoT预测性维护预警系统 — 提取医疗设备IoT传感器时序数据（CT/MRI/超声的运行温度/压力/功率/振动）、维修工单系统记录、设备台账，用传感器异常检测算法比维修工单更早地发现设备性能衰退信号（早3-7天），输出设备优先级维护清单给设备科和医务科。

**核心价值**：将被动维修升级为主动预防，在设备故障发生前3-7天发出预警，显著减少紧急维修和停机损失。

## 核心模块

### 数据适配层
- 多设备格式支持（CT/MRI/超声/DR/腔镜/麻醉机/监护仪）
- 传感器时序数据处理（温度、压力、功率、振动）
- 设备台账数据管理
- 维修工单系统对接

### 特征提取引擎
- 滑动窗口统计（均值、标准差、min、max、峰值计数、上升/下降段计数）
- 趋势检测（线性回归斜率分析）
- 设备状态分类（normal/warning/critical/fault）

### 异常检测规则引擎
- 阈值规则检测（均值+N倍标准差）
- CUSUM累积和变化点检测（Page-Hinkley算法）
- PELT变化点检测（ruptures库）

### 维护优先级评分
- 故障概率评分（衰退曲线斜率+异常事件频率）
- 维修紧迫度评分（距上次维修时间与维保周期比值）
- 临床影响评分（设备类型+关联手术量）

### CLI管理工具（TypeScript/Node.js）
- 设备状态查询
- 告警列表管理
- 维护建议输出
- 诊断报告生成
- 周期性报告导出

### Web可视化看板
- 设备总览仪表盘
- 设备详情页（传感器时序图表）
- 告警管理页面
- 维护建议页面

## 技术栈

### Python（核心引擎）
- pandas、numpy、scipy：数据处理
- ruptures：变化点检测
- scikit-learn：机器学习模型
- flask、flask-cors：Web API服务

### TypeScript/Node.js（CLI + Web）
- Commander.js：命令行框架
- Axios：HTTP客户端
- Chart.js：可视化图表

---

## 安装

### 环境要求
- Python 3.9+
- Node.js 18+
- npm

### 1. 克隆项目
```bash
git clone <repository-url>
cd biomedical-iot-pm
```

### 2. 安装Python依赖
```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Linux/Mac:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 安装Node.js依赖
```bash
cd cli
npm install
npm run build
cd ..
```

### 4. 生成模拟数据
```bash
# 方式一：使用便捷脚本（推荐）
python scripts/generate_mock_data.py

# 方式二：手动生成
python -c "
import sys; sys.path.insert(0, 'src')
from adapters.equipment_ledger_generator import EquipmentLedgerGenerator
from adapters.sensor_timeseries_generator import SensorTimeseriesGenerator
from adapters.work_order_generator import WorkOrderGenerator
import pandas as pd

# 生成设备台账
gen1 = EquipmentLedgerGenerator()
gen1.generate('data/equipment_sample/equipment_ledger.csv')

# 生成传感器数据
df = pd.read_csv('data/equipment_sample/equipment_ledger.csv')
gen2 = SensorTimeseriesGenerator()
gen2.generate(df, 'data/sensor_sample')

# 生成维修工单
gen3 = WorkOrderGenerator()
gen3.generate(df, 'data/sensor_sample', 'data/workorder_sample/work_orders.csv')
"
```

---

## 快速开始

### 启动Flask API服务
```bash
# 激活虚拟环境后
python src/main.py --port 8765

# 或使用启动脚本（Linux/Mac）
./scripts/start.sh

# 或使用启动脚本（Windows PowerShell）
.\scripts\start.ps1
```

### 访问Web看板
浏览器打开 http://localhost:8765/

### CLI命令
```bash
# 设备列表
pm device list

# 设备状态查询
pm device status CT-001

# 设备特征查询
pm device features CT-001 --start 2026-03-01 --end 2026-03-31

# 告警列表
pm alert list
pm alert list --severity critical
pm alert list --hours 72

# 告警详情
pm alert detail <alert_id>

# 告警统计
pm alert count
pm alert count --today

# 维护建议
pm recommendation list
pm recommendation list --top 10
pm recommendation export --filepath ./report.csv --format csv

# 设备诊断
pm diagnose CT-001

# 生成报告
pm report generate --period daily
pm report generate --period weekly
pm report generate --period monthly

# 报告列表
pm report list

# 预览报告
pm report serve --port 8080
```

---

## 项目结构

```
biomedical-iot-pm/
├── src/
│   ├── adapters/          # 数据适配层
│   │   ├── equipment_ledger_adapter.py    # 设备台账适配器
│   │   ├── sensor_adapter.py              # 传感器时序适配器
│   │   ├── work_order_adapter.py           # 维修工单适配器
│   │   ├── equipment_ledger_generator.py   # 设备台账模拟数据生成器
│   │   ├── sensor_timeseries_generator.py  # 传感器时序模拟数据生成器
│   │   └── work_order_generator.py        # 维修工单模拟数据生成器
│   ├── feature_engine/    # 特征提取
│   │   ├── window_stats.py       # 滑动窗口统计
│   │   ├── trend_detector.py     # 趋势检测
│   │   ├── state_classifier.py   # 设备状态分类
│   │   ├── feature_store.py      # 特征存储
│   │   └── engine.py             # 特征提取总引擎
│   ├── detection/        # 异常检测
│   │   ├── threshold_rules.py     # 阈值规则检测
│   │   ├── cusum_detector.py      # CUSUM变化点检测
│   │   ├── pelt_detector.py       # PELT变化点检测
│   │   ├── event_aggregator.py    # 事件聚合器
│   │   └── engine.py             # 异常检测总引擎
│   ├── scorer/           # 评分引擎
│   │   ├── failure_probability.py    # 故障概率评分
│   │   ├── maintenance_urgency.py    # 维修紧迫度评分
│   │   ├── clinical_impact.py        # 临床影响评分
│   │   ├── priority_calculator.py    # 优先级计算器
│   │   └── engine.py                 # 评分总引擎
│   ├── api/              # Flask API
│   │   ├── server.py            # Flask服务主模块
│   │   ├── device_routes.py     # 设备路由
│   │   ├── alert_routes.py      # 告警路由
│   │   ├── recommendation_routes.py  # 建议路由
│   │   ├── realtime_routes.py   # 实时数据路由
│   │   └── response.py          # 响应格式化
│   └── main.py            # 服务入口
├── cli/
│   ├── src/
│   │   ├── commands/      # CLI命令
│   │   │   ├── device.ts
│   │   │   ├── alert.ts
│   │   │   ├── recommendation.ts
│   │   │   ├── diagnose.ts
│   │   │   └── report.ts
│   │   ├── lib/          # 工具库
│   │   │   ├── pythonBridge.ts
│   │   │   ├── formatter.ts
│   │   │   └── reportRenderer.ts
│   │   ├── index.ts      # CLI主入口
│   │   └── main.ts       # Python CLI wrapper
│   └── package.json
├── templates/             # HTML模板
│   ├── dashboard.html     # 仪表盘
│   ├── device_detail.html # 设备详情
│   ├── alerts.html        # 告警管理
│   ├── recommendations.html # 维护建议
│   └── report.html        # 报告模板
├── data/                  # 数据目录
│   ├── equipment_sample/  # 设备台账示例
│   ├── sensor_sample/     # 传感器数据示例
│   └── workorder_sample/ # 维修工单示例
├── scripts/               # 脚本
│   ├── generate_mock_data.py  # 模拟数据生成
│   ├── start.sh              # 启动脚本(Linux/Mac)
│   ├── start.ps1             # 启动脚本(Windows)
│   ├── integration_test.sh   # 集成测试(Linux/Mac)
│   └── integration_test.ps1  # 集成测试(Windows)
├── config.yaml            # 配置文件
├── config.yaml.example    # 配置文件示例
├── ENVIRONMENT.md         # 真实数据源接入指南
└── requirements.txt
```

---

## 配置说明

配置文件为 `config.yaml`，主要参数说明：

### Flask服务配置
| 参数 | 默认值 | 说明 |
|------|--------|------|
| flask.port | 8765 | API服务端口 |
| flask.host | 0.0.0.0 | API服务地址 |

### 数据路径配置
| 参数 | 说明 |
|------|------|
| data.equipment_path | 设备台账CSV文件路径 |
| data.sensor_path | 传感器数据目录路径 |
| data.workorder_path | 维修工单CSV文件路径 |

### SPC参数（统计过程控制）
| 参数 | 默认值 | 说明 |
|------|--------|------|
| spc.threshold_n_std | 3.0 | 阈值检测标准差倍数，越小越敏感 |
| spc.baseline_window_days | 7 | 基线窗口天数 |
| spc.cusum_drift | 0.5 | CUSUM漂移参数 |
| spc.cusum_threshold | 5.0 | CUSUM累积阈值 |

### 评分权重配置
| 参数 | 默认值 | 说明 |
|------|--------|------|
| scoring.weights.failure | 0.4 | 故障概率权重（40%） |
| scoring.weights.urgency | 0.3 | 维修紧迫度权重（30%） |
| scoring.weights.impact | 0.3 | 临床影响权重（30%） |

### 告警阈值配置
| 参数 | 说明 |
|------|------|
| thresholds.temperature | 温度阈值（warn/crit） |
| thresholds.pressure | 压力阈值（warn/crit） |
| thresholds.power_draw | 功率偏差百分比（warn/crit） |
| thresholds.vibration | 振动倍数阈值（warn/crit） |

详细配置说明请参考 `config.yaml.example`。

---

## Web看板使用说明

### 仪表盘总览（http://localhost:8765/）
- 查看设备状态分布饼图
- 查看告警摘要（critical/warning/info三级）
- 查看最近告警列表
- 查看设备列表预览
- 每60秒自动刷新数据

### 设备详情页（http://localhost:8765/device/<device_id>）
- 查看设备基本信息
- 查看传感器时序图表（温度/压力/功率/振动）
- 查看异常事件标注
- 查看设备状态判定结果
- 查看告警历史和工单历史

### 告警管理页（http://localhost:8765/alerts）
- 查看所有告警列表
- 按严重等级过滤
- 按时间范围过滤
- 查看告警详情
- 导出告警数据

### 维护建议页（http://localhost:8765/recommendations）
- 查看维护优先级降序列表
- 按风险等级/设备类型过滤
- 查看评分详情（故障概率/紧迫度/临床影响）
- 导出建议数据

---

## 如何接入真实数据源

详见 [ENVIRONMENT.md](ENVIRONMENT.md)，包括：

1. **设备台账数据**：从HIS设备管理模块导出
2. **IoT传感器数据**：通过HTTP POST实时推送或CSV批量导入
3. **维修工单数据**：从CMMS维修管理系统导出
4. **API实时数据接入**：编程方式推送传感器数据

---

## 故障排查

### 服务启动失败
```bash
# 检查端口是否被占用
netstat -an | grep 8765

# 使用其他端口启动
python src/main.py --port 8080
```

### 数据加载失败
```bash
# 检查数据文件是否存在
ls -la data/equipment_sample/
ls -la data/sensor_sample/
ls -la data/workorder_sample/

# 重新生成模拟数据
python scripts/generate_mock_data.py
```

### CLI连接失败
```bash
# 检查服务是否运行
curl http://localhost:8765/api/health

# 使用模拟模式
pm device list --mock
```

---

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
