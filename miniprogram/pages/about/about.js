const api = require('../../utils/api');
const config = require('../../utils/config');

Page({
  data: {
    apiBase: '',
    defaultApiBase: config.DEFAULT_API_BASE,
    testing: false,
    online: false,
    healthText: '尚未测试',
    savedText: '',
    version: '0.7.0'
  },

  onShow() {
    this.setData({ apiBase: config.getApiBase() });
    this.testApi(true);
  },

  onApiInput(event) {
    this.setData({ apiBase: event.detail.value });
  },

  saveApi() {
    const value = String(this.data.apiBase || '').trim();
    if (!value) {
      wx.showToast({ title: 'API 地址不能为空', icon: 'none' });
      return;
    }
    config.setApiBase(value);
    const app = getApp();
    if (app) {
      app.globalData.apiBase = config.getApiBase();
    }
    this.setData({
      apiBase: config.getApiBase(),
      savedText: 'API 地址已保存'
    });
    this.testApi();
  },

  testApi(silent) {
    this.setData({ testing: true });
    api.health()
      .then((payload) => {
        this.setData({
          testing: false,
          online: true,
          healthText: `在线 · ${payload.service || 'spacegw-lens-api'} ${payload.version || ''}`
        });
        if (!silent) {
          wx.showToast({ title: 'API 正常', icon: 'success' });
        }
      })
      .catch((error) => {
        this.setData({
          testing: false,
          online: false,
          healthText: `未连接 · ${error.message || '请先启动后端'}`
        });
        if (!silent) {
          wx.showToast({ title: 'API 未连接', icon: 'none' });
        }
      });
  },

  copySite() {
    wx.setClipboardData({
      data: 'https://xiao-yu37.github.io/SpaceGW-Lens/',
      success() {
        wx.showToast({ title: '公网页地址已复制', icon: 'none' });
      }
    });
  },

  copyGithub() {
    wx.setClipboardData({
      data: 'https://github.com/Xiao-yu37/SpaceGW-Lens',
      success() {
        wx.showToast({ title: 'GitHub 地址已复制', icon: 'none' });
      }
    });
  },

  onShareAppMessage() {
    return {
      title: 'SpaceGW-Lens 微信小程序',
      path: '/pages/index/index'
    };
  }
});
