const DEFAULT_API_BASE = 'http://127.0.0.1:8720';
const STORAGE_KEY = 'spacegw_api_base';

function getApiBase() {
  try {
    const saved = wx.getStorageSync(STORAGE_KEY);
    const value = (saved || DEFAULT_API_BASE).trim().replace(/\/+$/, '');
    return value || DEFAULT_API_BASE;
  } catch (error) {
    return DEFAULT_API_BASE;
  }
}

function setApiBase(value) {
  const clean = String(value || '').trim().replace(/\/+$/, '');
  if (!clean) {
    return false;
  }
  wx.setStorageSync(STORAGE_KEY, clean);
  return true;
}

module.exports = {
  DEFAULT_API_BASE,
  STORAGE_KEY,
  getApiBase,
  setApiBase
};
