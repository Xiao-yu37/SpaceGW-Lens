const api = require('../../utils/api');
const { getApiBase } = require('../../utils/config');

Page({
  data: {
    loading: true,
    online: false,
    error: '',
    apiBase: '',
    overview: null,
    lastRun: null,
    quick: [
      {
        mode: 'waveform',
        no: '01',
        title: '波形生成',
        desc: '真实 PyCBC IMRPhenomD 完整 IMR',
        arrow: '计算 →'
      },
      {
        mode: 'lens',
        no: '02',
        title: '透镜 + SNR',
        desc: '点质量 / SIS 波光学与 LISA SNR',
        arrow: '计算 →'
      },
      {
        mode: 'snr',
        no: '03',
        title: '探测器分析',
        desc: 'LISA / 太极 / 天琴有效 PSD',
        arrow: '计算 →'
      },
      {
        mode: 'estimate',
        no: '04',
        title: 'PSO 预览',
        desc: '轻预算真实透镜参数搜索',
        arrow: '计算 →'
      }
    ]
  },

  onLoad() {
    this.load();
  },

  onShow() {
    this.setData({
      apiBase: getApiBase(),
      lastRun: this.readLastRun()
    });
    this.load();
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  readLastRun() {
    try {
      return wx.getStorageSync('spacegw_last_run') || null;
    } catch (error) {
      return null;
    }
  },

  load() {
    this.setData({ loading: true, error: '', apiBase: getApiBase() });
    return Promise.all([api.health(), api.overview()])
      .then(([health, overview]) => {
        this.setData({
          loading: false,
          online: true,
          overview: overview,
          apiBase: getApiBase()
        });
      })
      .catch((error) => {
        this.setData({
          loading: false,
          online: false,
          error: error.message || '后端 API 未连接'
        });
      });
  },

  goCompute(event) {
    const mode = event.currentTarget.dataset.mode;
    wx.setStorageSync('computeMode', mode);
    wx.switchTab({ url: '/pages/compute/compute' });
  },

  goTheory() {
    wx.switchTab({ url: '/pages/theory/theory' });
  },

  openLast() {
    if (!this.data.lastRun) {
      return;
    }
    wx.setStorageSync('computeMode', this.data.lastRun.mode);
    wx.switchTab({ url: '/pages/compute/compute' });
  },

  onShareAppMessage() {
    return {
      title: 'SpaceGW-Lens · 空间引力波透镜化科研平台',
      path: '/pages/index/index'
    };
  }
});
