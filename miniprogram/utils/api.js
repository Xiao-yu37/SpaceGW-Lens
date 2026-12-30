const { getApiBase } = require('./config');

function request(path, options) {
  const opts = options || {};
  const url = getApiBase() + path;
  return new Promise((resolve, reject) => {
    wx.request({
      url: url,
      method: opts.method || 'GET',
      data: opts.data || {},
      timeout: opts.timeout || 60000,
      header: {
        'content-type': 'application/json',
        ...(opts.header || {})
      },
      success(response) {
        const payload = response.data;
        if (response.statusCode >= 200 && response.statusCode < 300 && payload && payload.ok !== false) {
          resolve(payload);
          return;
        }
        const message = (payload && payload.error) || `HTTP ${response.statusCode}`;
        reject(new Error(message));
      },
      fail(error) {
        reject(new Error((error && error.errMsg) || '无法连接后端 API'));
      }
    });
  });
}

function health() {
  return request('/health', { timeout: 12000 });
}

function overview() {
  return request('/api/overview', { timeout: 20000 });
}

function theory() {
  return request('/api/theory', { timeout: 20000 });
}

function compute(mode, payload) {
  const paths = {
    waveform: '/api/waveform',
    lens: '/api/lens',
    snr: '/api/snr',
    estimate: '/api/estimate'
  };
  const path = paths[mode];
  if (!path) {
    return Promise.reject(new Error('不支持的计算模式'));
  }
  return request(path, {
    method: 'POST',
    data: payload || {},
    timeout: mode === 'estimate' ? 240000 : 120000
  });
}

module.exports = {
  request,
  health,
  overview,
  theory,
  compute
};
