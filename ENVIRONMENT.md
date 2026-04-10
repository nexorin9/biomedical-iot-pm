# 接入真实数据源指南

本文档说明如何将系统从模拟数据切换到真实医疗设备数据源。

---

## 1. 设备台账数据

### 数据来源
医院信息系统（HIS）的设备管理模块，或设备科专用管理系统。

### 标准字段映射

| 系统字段 | 类型 | 说明 | 映射到 |
|---------|------|------|--------|
| device_id | string | 设备唯一标识 | `device_id` |
| device_type | string | 设备类型（CT/MRI/超声等） | `device_type` |
| model | string | 设备型号 | `model` |
| department | string | 所属科室 | `department` |
| purchase_date | date | 购入日期 | `purchase_date` |
| design_life_years | int | 设计寿命（年） | `design_life_days`（自动转换） |
| maintenance_cycle_days | int | 维保周期（天） | `maintenance_cycle_days` |
| status | string | 运行状态 | `status`（running/maintenance/idle） |

### 接入步骤

1. 将设备台账导出为 CSV 或 Excel 格式
2. 确保包含上述标准字段
3. 修改 `config.yaml` 中的 `data.equipment_path` 为实际文件路径
4. 重启 Flask 服务

### CSV 格式示例

```csv
device_id,device_type,model,department,purchase_date,design_life_years,maintenance_cycle_days,status
CT-001,CT,GE Revolution Apex,放射科,2020-03-15,10,180,running
MRI-001,MRI,Siemens MAGNETOM Vida,放射科,2019-08-22,10,180,maintenance
```

---

## 2. IoT 传感器数据

### 数据来源
医疗设备自带的传感器监控系统，或第三方 IoT 网关采集的数据。

### 数据接口

#### 实时推送模式（推荐）
通过 HTTP POST 推送至 `/api/realtime/sensor`：

```json
{
  "device_id": "CT-001",
  "timestamp": "2024-04-10T10:30:00",
  "temperature": 38.5,
  "pressure": 101.8,
  "power_draw": 85000,
  "vibration": 0.8,
  "operating_hours": 15230.5
}
```

#### 批量导入模式
将历史数据导出为 CSV 文件，存储在 `data/sensor_sample/` 目录：

**文件命名**：`sensor_{device_id}.csv`

**CSV 格式**：
```csv
timestamp,device_id,temperature,pressure,power_draw,vibration,operating_hours,is_degradation
2024-03-01 00:00:00,CT-001,35.2,101.3,80000,0.5,15000,false
2024-03-01 00:05:00,CT-001,35.4,101.2,80100,0.51,15000.08,false
```

### 传感器类型说明

| 字段 | 类型 | 单位 | 说明 |
|------|------|------|------|
| timestamp | datetime | - | 采样时间 |
| device_id | string | - | 设备唯一标识 |
| temperature | float | °C | 设备运行温度 |
| pressure | float | kPa | 系统压力 |
| power_draw | float | W | 实时功率 |
| vibration | float | mm/s | 振动强度 |
| operating_hours | float | h | 累计运行时间 |
| is_degradation | bool | - | 是否处于衰退状态（仅标注用） |

### 采集频率
推荐采集间隔：5分钟（288条/天/设备）
支持范围：1分钟 ~ 30分钟

---

## 3. 维修工单数据

### 数据来源
医院维修工单管理系统（CMMS）或设备科台账系统。

### 标准字段映射

| 系统字段 | 类型 | 说明 | 映射到 |
|---------|------|------|--------|
| order_id | string | 工单唯一标识 | `order_id` |
| device_id | string | 设备唯一标识 | `device_id` |
| order_type | string | 工单类型 | `order_type`（preventive/corrective/inspection） |
| created_at | datetime | 创建时间 | `created_at` |
| completed_at | datetime | 完成时间 | `completed_at`（nullable） |
| result | string | 处理结果 | `result`（success/failure/pending） |
| technician | string | 维修人员 | `technician` |
| description | string | 工单描述 | `description` |

### 工单类型说明

| 类型 | 说明 |
|------|------|
| preventive | 预防性维护（按计划执行） |
| corrective | 故障维修（设备故障后） |
| inspection | 巡检（例行检查） |

### 接入步骤

1. 导出维修工单历史数据为 CSV 格式
2. 确保包含上述标准字段
3. 修改 `config.yaml` 中的 `data.workorder_path` 为实际文件路径
4. 重启 Flask 服务

### CSV 格式示例

```csv
order_id,device_id,order_type,created_at,completed_at,result,technician,description
WO-001,CT-001,preventive,2024-03-01 09:00:00,2024-03-01 11:30:00,success,张三,按计划更换滤网
WO-002,CT-001,corrective,2024-03-15 14:20:00,2024-03-15 16:45:00,success,李四,冷却系统异常
```

---

## 4. API 实时数据接入

### 实时传感器推送

```python
import requests
import time

# 实时推送传感器数据
def push_sensor_data(device_id: str, data: dict, api_host: str = "http://localhost:8765"):
    """推送传感器数据到系统"""
    url = f"{api_host}/api/realtime/sensor"
    payload = {
        "device_id": device_id,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        **data
    }
    response = requests.post(url, json=payload)
    return response.json()

# 示例：推送 CT-001 的传感器数据
push_sensor_data("CT-001", {
    "temperature": 38.5,
    "pressure": 101.8,
    "power_draw": 85000,
    "vibration": 0.8,
    "operating_hours": 15230.5
})
```

### 定时同步（可选）

如需定时从外部系统同步数据，可在 `src/main.py` 中添加定时任务：

```python
from apscheduler.schedulers.background import BackgroundScheduler

def sync_data_job():
    """定时同步外部数据"""
    # 实现数据同步逻辑
    pass

scheduler = BackgroundScheduler()
scheduler.add_job(sync_data_job, 'interval', hours=1)
scheduler.start()
```

---

## 5. 配置更新

完成数据接入后，修改 `config.yaml`：

```yaml
data:
  equipment_path: "/path/to/your/equipment_ledger.csv"
  sensor_path: "/path/to/sensor_data_directory"
  workorder_path: "/path/to/your/work_orders.csv"
```

重启服务使配置生效：

```bash
# 停止当前服务（Ctrl+C）

# 重新启动
python src/main.py --port 8765
```

---

## 6. 数据验证

启动服务后，可通过以下方式验证数据接入：

### 检查设备列表
```bash
pm device list
```

### 检查告警数据
```bash
pm alert list --hours 24
```

### 访问 Web 看板
浏览器打开 http://localhost:8765/ 查看设备状态和告警信息。

---

## 7. 故障排查

### 数据加载失败
- 检查 CSV 文件路径是否正确
- 确认文件编码为 UTF-8
- 验证 CSV 表头与系统要求一致

### 传感器数据异常
- 检查数值范围是否合理
- 确认 timestamp 格式为 ISO 8601
- 验证 device_id 与设备台账匹配

### API 连接问题
- 确认 Flask 服务运行在正确端口
- 检查防火墙设置
- 验证 API 地址配置正确
