const api = require('../../utils/api');

const FALLBACK = [
  {
    id: 'waveform',
    title: '波形生成',
    body: 'PyCBC/LALSuite 生成真实双黑洞波形。IMR/EOB 默认延伸至至少 4×f_ISCO 以覆盖并合/铃宕；PN 模板保持旋近近似。'
  },
  {
    id: 'lensing',
    title: '点质量波光学',
    body: 'Takahashi & Nakamura (2003) Eq. (17) 的 Gamma/Kummer 级数；数值困难时使用 80 位 mpmath 基准。',
    formula: 'F(w,y) = exp(πw/4 + iw/2 [ln(w/2) - 2φ_m]) × Γ(1 - iw/2) × 1F1(iw/2; 1; iw y²/2)'
  },
  {
    id: 'snr',
    title: 'PSD 加权 SNR',
    body: '单侧天空/偏振平均有效 PSD，不含逐源天线响应或完整 TDI 波形响应。',
    formula: 'ρ² = 4 Σ |h(f)|² / S_n(f) · Δf'
  },
  {
    id: 'estimation',
    title: '参数估计',
    body: 'PSO/RT-PSO-BR 做二维透镜参数搜索；Bilby+Dynesty 在完整系统中做真实后验采样。'
  }
];

Page({
  data: {
    sections: FALLBACK,
    loading: true,
    error: ''
  },

  onLoad() {
    api.theory()
      .then((payload) => {
        this.setData({
          sections: payload.sections || FALLBACK,
          loading: false,
          error: ''
        });
      })
      .catch((error) => {
        this.setData({
          loading: false,
          error: error.message || '后端不可用，当前显示本地摘要'
        });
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
      title: 'SpaceGW-Lens 理论与文献摘要',
      path: '/pages/theory/theory'
    };
  }
});
