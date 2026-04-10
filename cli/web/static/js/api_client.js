/**
 * API Client Module
 * 统一 API 调用模块，封装 fetch，自动拼接参数，处理错误
 */

const API_BASE_URL = window.location.origin || 'http://localhost:8765';

/**
 * 封装 fetch API 调用
 * @param {string} endpoint - API 端点（如 '/api/devices'）
 * @param {object} params - 查询参数对象
 * @returns {Promise<object>} JSON 响应数据
 */
async function fetchAPI(endpoint, params = {}) {
  // 显示加载状态
  showLoading();

  try {
    // 构建查询字符串
    const queryString = new URLSearchParams(params).toString();
    const url = queryString ? `${API_BASE_URL}${endpoint}?${queryString}` : `${API_BASE_URL}${endpoint}`;

    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      if (response.status === 401) {
        throw new Error('未授权访问，请检查 API 配置');
      } else if (response.status === 500) {
        throw new Error('服务器内部错误');
      } else {
        throw new Error(`请求失败: ${response.status}`);
      }
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('API 调用错误:', error);
    throw error;
  } finally {
    hideLoading();
  }
}

/**
 * 显示加载状态
 */
function showLoading() {
  const loader = document.getElementById('global-loader');
  if (loader) {
    loader.style.display = 'flex';
  }
}

/**
 * 隐藏加载状态
 */
function hideLoading() {
  const loader = document.getElementById('global-loader');
  if (loader) {
    loader.style.display = 'none';
  }
}

/**
 * 获取设备列表
 * @returns {Promise<object>} 设备列表响应
 */
async function getDeviceList() {
  return fetchAPI('/api/devices');
}

/**
 * 获取设备详情
 * @param {string} deviceId - 设备ID
 * @returns {Promise<object>} 设备详情响应
 */
async function getDeviceDetail(deviceId) {
  return fetchAPI(`/api/device/${encodeURIComponent(deviceId)}`);
}

/**
 * 获取设备特征数据
 * @param {string} deviceId - 设备ID
 * @param {string} start - 开始时间（可选）
 * @param {string} end - 结束时间（可选）
 * @returns {Promise<object>} 特征数据响应
 */
async function getDeviceFeatures(deviceId, start = null, end = null) {
  const params = {};
  if (start) params.start = start;
  if (end) params.end = end;
  return fetchAPI(`/api/device/${encodeURIComponent(deviceId)}/features`, params);
}

/**
 * 获取设备状态变化历史
 * @param {string} deviceId - 设备ID
 * @param {number} days - 天数（默认30天）
 * @returns {Promise<object>} 状态历史响应
 */
async function getDeviceHistory(deviceId, days = 30) {
  return fetchAPI(`/api/device/${encodeURIComponent(deviceId)}/history`, { days });
}

/**
 * 获取告警列表
 * @param {string} severity - 严重等级（critical/warning/info，可选）
 * @param {number} hours - 时间范围（小时，可选）
 * @returns {Promise<object>} 告警列表响应
 */
async function getAlerts(severity = null, hours = null) {
  const params = {};
  if (severity) params.severity = severity;
  if (hours) params.hours = hours;
  return fetchAPI('/api/alerts', params);
}

/**
 * 获取单个告警详情
 * @param {string} alertId - 告警ID
 * @returns {Promise<object>} 告警详情响应
 */
async function getAlertDetail(alertId) {
  return fetchAPI(`/api/alerts/${encodeURIComponent(alertId)}`);
}

/**
 * 获取告警统计
 * @returns {Promise<object>} 告警统计响应
 */
async function getAlertCount() {
  return fetchAPI('/api/alerts/count');
}

/**
 * 获取维护建议列表
 * @param {number} top - 返回前N条（可选）
 * @returns {Promise<object>} 维护建议响应
 */
async function getRecommendations(top = null) {
  const params = {};
  if (top) params.top = top;
  return fetchAPI('/api/recommendations', params);
}

/**
 * 获取设备诊断报告
 * @param {string} deviceId - 设备ID
 * @returns {Promise<object>} 诊断报告响应
 */
async function getDeviceDiagnosis(deviceId) {
  return fetchAPI(`/api/device/${encodeURIComponent(deviceId)}/diagnose`);
}

/**
 * 获取系统统计
 * @returns {Promise<object>} 系统统计响应
 */
async function getStats() {
  return fetchAPI('/api/stats');
}

/**
 * 获取健康状态
 * @returns {Promise<object>} 健康检查响应
 */
async function getHealth() {
  return fetchAPI('/api/health');
}

/**
 * 提交实时传感器数据
 * @param {object} sensorData - 传感器数据
 * @returns {Promise<object>} 提交结果
 */
async function postSensorData(sensorData) {
  showLoading();
  try {
    const response = await fetch(`${API_BASE_URL}/api/realtime/sensor`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(sensorData),
    });

    if (!response.ok) {
      throw new Error(`提交失败: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('传感器数据提交错误:', error);
    throw error;
  } finally {
    hideLoading();
  }
}

// 导出模块
window.apiClient = {
  fetchAPI,
  getDeviceList,
  getDeviceDetail,
  getDeviceFeatures,
  getDeviceHistory,
  getAlerts,
  getAlertDetail,
  getAlertCount,
  getRecommendations,
  getDeviceDiagnosis,
  getStats,
  getHealth,
  postSensorData,
};