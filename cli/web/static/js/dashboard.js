/**
 * Dashboard Module
 * 仪表盘数据加载和渲染逻辑
 */

/**
 * 仪表盘状态管理
 */
const dashboardState = {
  devices: [],
  alerts: [],
  recommendations: [],
  stats: null,
  charts: {},
  refreshInterval: null,
};

/**
 * 初始化仪表盘
 */
async function initDashboard() {
  try {
    // 加载统计数据
    await loadStats();

    // 加载设备列表
    await loadDeviceList();

    // 加载告警数据
    await loadAlerts();

    // 渲染设备状态饼图
    renderDeviceStatusChart();

    // 渲染告警摘要卡片
    renderAlertSummary();

    // 渲染最近告警列表
    renderRecentAlerts();

    // 渲染设备列表预览
    renderDevicePreview();

    console.log('仪表盘初始化完成');
  } catch (error) {
    console.error('仪表盘初始化失败:', error);
    showError('仪表盘加载失败，请检查服务是否运行');
  }
}

/**
 * 加载统计数据
 */
async function loadStats() {
  try {
    const data = await window.apiClient.getStats();
    dashboardState.stats = data;
    return data;
  } catch (error) {
    console.error('加载统计数据失败:', error);
    throw error;
  }
}

/**
 * 加载设备列表
 */
async function loadDeviceList() {
  try {
    const data = await window.apiClient.getDeviceList();
    dashboardState.devices = Array.isArray(data) ? data : (data.devices || []);
    return dashboardState.devices;
  } catch (error) {
    console.error('加载设备列表失败:', error);
    throw error;
  }
}

/**
 * 加载告警数据
 */
async function loadAlerts() {
  try {
    const data = await window.apiClient.getAlerts(null, 24);
    dashboardState.alerts = Array.isArray(data) ? data : (data.alerts || []);
    return dashboardState.alerts;
  } catch (error) {
    console.error('加载告警数据失败:', error);
    throw error;
  }
}

/**
 * 加载维护建议
 */
async function loadRecommendations() {
  try {
    const data = await window.apiClient.getRecommendations();
    dashboardState.recommendations = Array.isArray(data) ? data : (data.recommendations || []);
    return dashboardState.recommendations;
  } catch (error) {
    console.error('加载维护建议失败:', error);
    throw error;
  }
}

/**
 * 渲染设备状态饼图
 */
function renderDeviceStatusChart() {
  const canvas = document.getElementById('device-status-chart');
  if (!canvas) return;

  const ctx = canvas.getContext('2d');

  // 统计数据
  const statusCount = {
    running: 0,
    maintenance: 0,
    idle: 0,
  };

  dashboardState.devices.forEach((device) => {
    const status = device.status || 'idle';
    if (statusCount.hasOwnProperty(status)) {
      statusCount[status]++;
    } else {
      statusCount.idle++;
    }
  });

  // 如果已有图表，先销毁
  if (dashboardState.charts.deviceStatus) {
    dashboardState.charts.deviceStatus.destroy();
  }

  // 创建饼图
  dashboardState.charts.deviceStatus = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['运行中', '维护中', '空闲'],
      datasets: [
        {
          data: [statusCount.running, statusCount.maintenance, statusCount.idle],
          backgroundColor: [
            window.chartConfig.STATUS_COLORS.running.background,
            window.chartConfig.STATUS_COLORS.maintenance.background,
            window.chartConfig.STATUS_COLORS.idle.background,
          ],
          borderColor: [
            window.chartConfig.STATUS_COLORS.running.border,
            window.chartConfig.STATUS_COLORS.maintenance.border,
            window.chartConfig.STATUS_COLORS.idle.border,
          ],
          borderWidth: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '60%',
      plugins: {
        legend: {
          position: 'bottom',
          labels: {
            usePointStyle: true,
            padding: 20,
          },
        },
        tooltip: {
          callbacks: {
            label: (context) => {
              const total = context.dataset.data.reduce((a, b) => a + b, 0);
              const percentage = ((context.raw / total) * 100).toFixed(1);
              return `${context.label}: ${context.raw} (${percentage}%)`;
            },
          },
        },
      },
    },
  });
}

/**
 * 渲染告警摘要卡片
 */
function renderAlertSummary() {
  const alertSummary = {
    critical: 0,
    warning: 0,
    info: 0,
  };

  dashboardState.alerts.forEach((alert) => {
    const severity = alert.severity || 'info';
    if (alertSummary.hasOwnProperty(severity)) {
      alertSummary[severity]++;
    }
  });

  // 更新卡片数值
  updateAlertCard('critical', alertSummary.critical);
  updateAlertCard('warning', alertSummary.warning);
  updateAlertCard('info', alertSummary.info);
}

/**
 * 更新告警卡片数值
 * @param {string} level - 告警等级
 * @param {number} count - 数量
 */
function updateAlertCard(level, count) {
  const card = document.getElementById(`alert-${level}-count`);
  if (card) {
    card.textContent = count;
  }
}

/**
 * 渲染最近告警列表
 */
function renderRecentAlerts() {
  const container = document.getElementById('recent-alerts-list');
  if (!container) return;

  if (dashboardState.alerts.length === 0) {
    container.innerHTML = '<p class="no-data">暂无告警</p>';
    return;
  }

  // 取最近5条
  const recentAlerts = dashboardState.alerts.slice(0, 5);

  const html = recentAlerts
    .map((alert) => {
      const color = window.chartConfig.getAlertColor(alert.severity);
      const time = formatTime(alert.start_time || alert.timestamp);
      return `
        <div class="alert-item alert-${alert.severity}">
          <div class="alert-item-header">
            <span class="alert-badge" style="background-color: ${color.background}">
              ${getSeverityText(alert.severity)}
            </span>
            <span class="alert-time">${time}</span>
          </div>
          <div class="alert-item-body">
            <span class="device-id">${alert.device_id}</span>
            <span class="sensor-type">${window.chartConfig.getSensorDisplayName(alert.sensor_col)}</span>
          </div>
          ${alert.max_excess_ratio !== undefined ? `
            <div class="alert-item-detail">
              超标幅度: ${(alert.max_excess_ratio * 100).toFixed(1)}%
            </div>
          ` : ''}
        </div>
      `;
    })
    .join('');

  container.innerHTML = html;
}

/**
 * 渲染设备列表预览
 */
function renderDevicePreview() {
  const container = document.getElementById('device-preview-list');
  if (!container) return;

  if (dashboardState.devices.length === 0) {
    container.innerHTML = '<p class="no-data">暂无设备</p>';
    return;
  }

  // 取前8条
  const previewDevices = dashboardState.devices.slice(0, 8);

  const html = previewDevices
    .map((device) => {
      const statusColor = window.chartConfig.getStatusColor(device.status);
      return `
        <div class="device-item">
          <span class="status-dot" style="background-color: ${statusColor.background}"></span>
          <span class="device-id">${device.device_id}</span>
          <span class="device-type">${device.device_type}</span>
          <span class="device-dept">${device.department || device.dept || '-'}</span>
        </div>
      `;
    })
    .join('');

  container.innerHTML = html;
}

/**
 * 格式化时间
 * @param {string} timeStr - ISO 时间字符串
 * @returns {string} 格式化后的时间
 */
function formatTime(timeStr) {
  if (!timeStr) return '-';
  const date = new Date(timeStr);
  const now = new Date();
  const diff = now - date;

  // 小于1小时
  if (diff < 60 * 60 * 1000) {
    const minutes = Math.floor(diff / (60 * 1000));
    return `${minutes}分钟前`;
  }

  // 小于24小时
  if (diff < 24 * 60 * 60 * 1000) {
    const hours = Math.floor(diff / (60 * 60 * 1000));
    return `${hours}小时前`;
  }

  // 超过24小时显示日期
  return date.toLocaleDateString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * 获取严重等级中文文本
 * @param {string} severity - 等级
 * @returns {string} 中文文本
 */
function getSeverityText(severity) {
  const texts = {
    critical: '严重',
    warning: '警告',
    info: '提示',
  };
  return texts[severity] || severity;
}

/**
 * 启动自动刷新
 * @param {number} intervalMs - 刷新间隔（毫秒）
 */
function startAutoRefresh(intervalMs = 60000) {
  // 清除已有的定时器
  if (dashboardState.refreshInterval) {
    clearInterval(dashboardState.refreshInterval);
  }

  dashboardState.refreshInterval = setInterval(async () => {
    console.log('自动刷新仪表盘数据...');
    try {
      await loadStats();
      await loadDeviceList();
      await loadAlerts();
      renderDeviceStatusChart();
      renderAlertSummary();
      renderRecentAlerts();
      renderDevicePreview();
    } catch (error) {
      console.error('自动刷新失败:', error);
    }
  }, intervalMs);
}

/**
 * 停止自动刷新
 */
function stopAutoRefresh() {
  if (dashboardState.refreshInterval) {
    clearInterval(dashboardState.refreshInterval);
    dashboardState.refreshInterval = null;
  }
}

/**
 * 显示错误信息
 * @param {string} message - 错误信息
 */
function showError(message) {
  const errorDiv = document.createElement('div');
  errorDiv.className = 'error-message';
  errorDiv.textContent = message;

  const container = document.querySelector('.dashboard-container');
  if (container) {
    container.insertBefore(errorDiv, container.firstChild);
    setTimeout(() => errorDiv.remove(), 5000);
  }
}

/**
 * 获取风险等级颜色
 * @param {string} level - 风险等级
 * @returns {string} CSS 颜色值
 */
function getRiskBadgeColor(level) {
  const colors = {
    high: '#dc3545',
    medium: '#ffc107',
    low: '#28a745',
  };
  return colors[level] || '#6c757d';
}

/**
 * 导出仪表盘数据为 CSV
 */
function exportDashboardData() {
  const data = {
    devices: dashboardState.devices,
    alerts: dashboardState.alerts,
    stats: dashboardState.stats,
    exportedAt: new Date().toISOString(),
  };

  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `dashboard_export_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
  // 检查是否为仪表盘页面
  const dashboardContainer = document.getElementById('dashboard-container');
  if (dashboardContainer) {
    initDashboard();
    startAutoRefresh(60000); // 60秒刷新一次
  }
});

// 页面离开时停止刷新
window.addEventListener('beforeunload', () => {
  stopAutoRefresh();
});

// 导出模块
window.dashboard = {
  initDashboard,
  loadStats,
  loadDeviceList,
  loadAlerts,
  loadRecommendations,
  renderDeviceStatusChart,
  renderAlertSummary,
  renderRecentAlerts,
  renderDevicePreview,
  startAutoRefresh,
  stopAutoRefresh,
  exportDashboardData,
  formatTime,
  getSeverityText,
  getRiskBadgeColor,
};