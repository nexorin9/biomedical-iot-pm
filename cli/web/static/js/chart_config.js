/**
 * Chart Configuration Module
 * Chart.js 统一配置和颜色方案
 */

/**
 * 传感器颜色方案
 */
const SENSOR_COLORS = {
  temperature: {
    border: 'rgb(220, 53, 69)',    // 红色
    background: 'rgba(220, 53, 69, 0.1)',
    point: 'rgb(220, 53, 69)',
  },
  pressure: {
    border: 'rgb(0, 123, 255)',     // 蓝色
    background: 'rgba(0, 123, 255, 0.1)',
    point: 'rgb(0, 123, 255)',
  },
  power_draw: {
    border: 'rgb(40, 167, 69)',     // 绿色
    background: 'rgba(40, 167, 69, 0.1)',
    point: 'rgb(40, 167, 69)',
  },
  vibration: {
    border: 'rgb(255, 193, 7)',     // 橙色
    background: 'rgba(255, 193, 7, 0.1)',
    point: 'rgb(255, 193, 7)',
  },
};

/**
 * 设备状态颜色方案
 */
const STATUS_COLORS = {
  running: {
    background: 'rgba(40, 167, 69, 0.8)',
    border: 'rgb(40, 167, 69)',
  },
  maintenance: {
    background: 'rgba(255, 193, 7, 0.8)',
    border: 'rgb(255, 193, 7)',
  },
  idle: {
    background: 'rgba(108, 117, 125, 0.8)',
    border: 'rgb(108, 117, 125)',
  },
  normal: {
    background: 'rgba(40, 167, 69, 0.8)',
    border: 'rgb(40, 167, 69)',
  },
  warning: {
    background: 'rgba(255, 193, 7, 0.8)',
    border: 'rgb(255, 193, 7)',
  },
  critical: {
    background: 'rgba(220, 53, 69, 0.8)',
    border: 'rgb(220, 53, 69)',
  },
  fault: {
    background: 'rgba(220, 53, 69, 0.8)',
    border: 'rgb(220, 53, 69)',
  },
};

/**
 * 告警等级颜色方案
 */
const ALERT_COLORS = {
  critical: {
    background: 'rgba(220, 53, 69, 0.8)',
    border: 'rgb(220, 53, 69)',
    text: '#dc3545',
  },
  warning: {
    background: 'rgba(255, 193, 7, 0.8)',
    border: 'rgb(255, 193, 7)',
    text: '#ffc107',
  },
  info: {
    background: 'rgba(0, 123, 255, 0.8)',
    border: 'rgb(0, 123, 255)',
    text: '#007bff',
  },
};

/**
 * 风险等级颜色方案
 */
const RISK_COLORS = {
  high: {
    background: 'rgba(220, 53, 69, 0.8)',
    border: 'rgb(220, 53, 69)',
    text: '#dc3545',
  },
  medium: {
    background: 'rgba(255, 193, 7, 0.8)',
    border: 'rgb(255, 193, 7)',
    text: '#ffc107',
  },
  low: {
    background: 'rgba(40, 167, 69, 0.8)',
    border: 'rgb(40, 167, 69)',
    text: '#28a745',
  },
};

/**
 * Chart.js 全局默认配置
 */
const CHART_DEFAULTS = {
  responsive: true,
  maintainAspectRatio: true,
  interaction: {
    mode: 'index',
    intersect: false,
  },
  plugins: {
    legend: {
      position: 'top',
      labels: {
        usePointStyle: true,
        padding: 15,
        font: {
          family: "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
          size: 12,
        },
      },
    },
    tooltip: {
      enabled: true,
      backgroundColor: 'rgba(0, 0, 0, 0.8)',
      titleFont: {
        family: "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
        size: 14,
        weight: 'bold',
      },
      bodyFont: {
        family: "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
        size: 13,
      },
      padding: 12,
      cornerRadius: 4,
      displayColors: true,
      usePointStyle: true,
    },
  },
};

/**
 * 获取传感器颜色配置
 * @param {string} sensorType - 传感器类型
 * @returns {object} 颜色配置
 */
function getSensorColor(sensorType) {
  return SENSOR_COLORS[sensorType] || {
    border: 'rgb(108, 117, 125)',
    background: 'rgba(108, 117, 125, 0.1)',
    point: 'rgb(108, 117, 125)',
  };
}

/**
 * 获取状态颜色配置
 * @param {string} status - 状态名称
 * @returns {object} 颜色配置
 */
function getStatusColor(status) {
  return STATUS_COLORS[status] || STATUS_COLORS.idle;
}

/**
 * 获取告警等级颜色配置
 * @param {string} level - 告警等级
 * @returns {object} 颜色配置
 */
function getAlertColor(level) {
  return ALERT_COLORS[level] || ALERT_COLORS.info;
}

/**
 * 获取风险等级颜色配置
 * @param {string} level - 风险等级
 * @returns {object} 颜色配置
 */
function getRiskColor(level) {
  return RISK_COLORS[level] || RISK_COLORS.low;
}

/**
 * 创建统一 Tooltip 格式化函数
 * @param {object} context - Chart.js tooltip context
 * @param {object} extraData - 额外数据（如 device_id）
 * @returns {string} 格式化后的 tooltip 字符串
 */
function formatTooltip(context, extraData = {}) {
  const { label, dataPoints } = context;
  let result = `<strong>${label}</strong>`;

  if (extraData.device_id) {
    result += `<br>设备: ${extraData.device_id}`;
  }

  dataPoints.forEach((point) => {
    const sensorName = getSensorDisplayName(point.dataset.label);
    const value = point.raw;
    const unit = getSensorUnit(point.dataset.label);
    result += `<br>${sensorName}: ${value}${unit}`;
  });

  return result;
}

/**
 * 获取传感器显示名称
 * @param {string} sensorType - 传感器类型
 * @returns {string} 显示名称
 */
function getSensorDisplayName(sensorType) {
  const names = {
    temperature: '温度',
    pressure: '压力',
    power_draw: '功率',
    vibration: '振动',
  };
  return names[sensorType] || sensorType;
}

/**
 * 获取传感器单位
 * @param {string} sensorType - 传感器类型
 * @returns {string} 单位
 */
function getSensorUnit(sensorType) {
  const units = {
    temperature: '°C',
    pressure: 'kPa',
    power_draw: 'W',
    vibration: 'mm/s',
  };
  return units[sensorType] || '';
}

/**
 * 创建时序图配置
 * @param {object} options - 自定义选项
 * @returns {object} Chart.js 配置对象
 */
function createTimeSeriesConfig(options = {}) {
  return {
    type: 'line',
    data: options.data || { labels: [], datasets: [] },
    options: {
      ...CHART_DEFAULTS,
      scales: {
        x: {
          type: 'time',
          time: {
            unit: options.timeUnit || 'hour',
            displayFormats: {
              hour: 'MM-dd HH:mm',
              day: 'MM-dd',
              week: 'MM-dd',
            },
          },
          title: {
            display: !!options.xTitle,
            text: options.xTitle || '',
          },
          grid: {
            display: false,
          },
        },
        y: {
          title: {
            display: !!options.yTitle,
            text: options.yTitle || '',
          },
          grid: {
            color: 'rgba(0, 0, 0, 0.05)',
          },
        },
      },
      plugins: {
        ...CHART_DEFAULTS.plugins,
        tooltip: {
          ...CHART_DEFAULTS.plugins.tooltip,
          callbacks: {
            label: (context) => {
              const sensorName = getSensorDisplayName(context.dataset.label);
              const value = context.raw;
              const unit = getSensorUnit(context.dataset.label);
              return `${sensorName}: ${value}${unit}`;
            },
          },
        },
      },
    },
  };
}

/**
 * 创建饼图/环形图配置
 * @param {object} options - 自定义选项
 * @returns {object} Chart.js 配置对象
 */
function createPieConfig(options = {}) {
  return {
    type: options.type || 'doughnut',
    data: options.data || { labels: [], datasets: [] },
    options: {
      ...CHART_DEFAULTS,
      cutout: options.cutout || '60%',
      plugins: {
        ...CHART_DEFAULTS.plugins,
        legend: {
          ...CHART_DEFAULTS.plugins.legend,
          position: options.legendPosition || 'right',
        },
      },
    },
  };
}

/**
 * 创建柱状图配置
 * @param {object} options - 自定义选项
 * @returns {object} Chart.js 配置对象
 */
function createBarConfig(options = {}) {
  return {
    type: 'bar',
    data: options.data || { labels: [], datasets: [] },
    options: {
      ...CHART_DEFAULTS,
      scales: {
        x: {
          grid: {
            display: false,
          },
        },
        y: {
          beginAtZero: true,
          grid: {
            color: 'rgba(0, 0, 0, 0.05)',
          },
        },
      },
    },
  };
}

/**
 * 注册 Chart.js 全局默认配置
 * @param {object} Chart - Chart.js 实例
 */
function registerChartDefaults(Chart) {
  Chart.defaults.global = {
    ...Chart.defaults,
    responsive: CHART_DEFAULTS.responsive,
    maintainAspectRatio: CHART_DEFAULTS.maintainAspectRatio,
  };
}

// 导出模块
window.chartConfig = {
  SENSOR_COLORS,
  STATUS_COLORS,
  ALERT_COLORS,
  RISK_COLORS,
  getSensorColor,
  getStatusColor,
  getAlertColor,
  getRiskColor,
  formatTooltip,
  getSensorDisplayName,
  getSensorUnit,
  createTimeSeriesConfig,
  createPieConfig,
  createBarConfig,
  registerChartDefaults,
};