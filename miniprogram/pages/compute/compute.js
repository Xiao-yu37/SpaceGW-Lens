const api = require('../../utils/api');
const { getApiBase } = require('../../utils/config');
const format = require('../../utils/format');

const MODES = [
  {
    key: 'waveform',
    label: '波形',
    title: '波形生成',
    subtitle: '真实 PyCBC/LALSuite 频域波形与完整 IMR 时间轴'
  },
  {
    key: 'lens',
    label: '透镜',
    title: '透镜 + SNR',
    subtitle: '点质量 Takahashi–Nakamura Eq. (17) 或 SIS 波光学'
  },
  {
    key: 'snr',
    label: 'SNR',
    title: '探测器 SNR',
    subtitle: 'PSD 加权源端单通道 SNR，天空/偏振平均'
  },
  {
    key: 'estimate',
    label: 'PSO',
    title: 'PSO 预览',
    subtitle: '轻预算真实透镜参数搜索；完整后验请使用 Streamlit/Bilby'
  }
];

const TEMPLATES = [
  'IMRPhenomD',
  'IMRPhenomXAS',
  'IMRPhenomPv2',
  'TaylorF2',
  'TaylorT4',
  'SEOBNRv4'
];

const DETECTORS = [
  { key: 'lisa', label: 'LISA' },
  { key: 'taiji', label: '太极 Taiji' },
  { key: 'tianqin', label: '天琴 TianQin' }
];

const LENS_KINDS = [
  { key: 'point_mass', label: '点质量 Point mass' },
  { key: 'sis', label: '奇异等温球 SIS' }
];

Page({
  data: {
    mode: 'waveform',
    modes: MODES,
    modeInfo: MODES[0],
    templateOptions: TEMPLATES,
    templateIndex: 0,
    detectorOptions: DETECTORS,
    detectorIndex: 0,
    lensKindOptions: LENS_KINDS,
    lensKindIndex: 0,
    snrModeOptions: [
      { key: 'plus', label: '单偏振 h+' },
      { key: 'both', label: '双偏振 h+ / h×' }
    ],
    snrModeIndex: 0,
    source: {
      template: 'IMRPhenomD',
      mass1: 1000000,
      mass2: 1000000,
      distance: 6608,
      inclination_deg: 60,
      f_lower: 0.0004,
      f_final: 0.0088,
      delta_f: 0.000003814697265625,
      full_imr: true
    },
    lens: {
      kind: 'point_mass',
      mass_lens_msun: 100000000,
      source_position_y: 1,
      z_lens: 0,
      sigma_v_kms: 20,
      d_l_mpc: 1000,
      d_s_mpc: 2000,
      d_ls_mpc: 1000
    },
    pso: {
      particles: 8,
      iterations: 10,
      frequency_stride: 8,
      noise: false,
      seed: 1234,
      refine: false
    },
    loading: false,
    error: '',
    result: null,
    metrics: [],
    resultTitle: '',
    resultSubtitle: '',
    resultImage: '',
    resultDisclaimer: '',
    resultWarnings: [],
    apiBase: ''
  },

  onLoad() {
    this.applyMode(wx.getStorageSync('computeMode') || 'waveform');
    this.setData({ apiBase: getApiBase() });
  },

  onShow() {
    const mode = wx.getStorageSync('computeMode');
    if (mode && mode !== this.data.mode) {
      this.applyMode(mode);
    }
    this.setData({ apiBase: getApiBase() });
  },

  applyMode(mode) {
    const info = MODES.find((item) => item.key === mode) || MODES[0];
    this.setData({
      mode: info.key,
      modeInfo: info,
      error: '',
      result: null,
      metrics: [],
      resultImage: ''
    });
  },

  onModeTap(event) {
    this.applyMode(event.currentTarget.dataset.mode);
  },

  onTemplateChange(event) {
    const index = Number(event.detail.value);
    this.setData({
      templateIndex: index,
      'source.template': TEMPLATES[index]
    });
  },

  onSourceInput(event) {
    const field = event.currentTarget.dataset.field;
    this.setData({ [`source.${field}`]: event.detail.value });
  },

  onLensInput(event) {
    const field = event.currentTarget.dataset.field;
    this.setData({ [`lens.${field}`]: event.detail.value });
  },

  onPsoInput(event) {
    const field = event.currentTarget.dataset.field;
    this.setData({ [`pso.${field}`]: event.detail.value });
  },

  onLensKindChange(event) {
    const index = Number(event.detail.value);
    this.setData({
      lensKindIndex: index,
      'lens.kind': LENS_KINDS[index].key
    });
  },

  onDetectorChange(event) {
    this.setData({ detectorIndex: Number(event.detail.value) });
  },

  onSnrModeChange(event) {
    this.setData({ snrModeIndex: Number(event.detail.value) });
  },

  onFullImrChange(event) {
    this.setData({ 'source.full_imr': event.detail.value });
  },

  onPsoSwitch(event) {
    const field = event.currentTarget.dataset.field;
    this.setData({ [`pso.${field}`]: event.detail.value });
  },

  onRefresh() {
    this.setData({ apiBase: getApiBase() });
    api.health()
      .then((payload) => {
        wx.showToast({ title: `API 正常 · ${payload.version || ''}`, icon: 'none' });
      })
      .catch((error) => {
        wx.showToast({ title: (error.message || 'API 未连接').slice(0, 28), icon: 'none' });
      });
  },

  requestBody() {
    const mode = this.data.mode;
    const source = { ...this.data.source };
    const lens = { ...this.data.lens };
    const detector = DETECTORS[this.data.detectorIndex].key;
    const snrMode = this.data.snrModeOptions[this.data.snrModeIndex].key;
    if (mode === 'waveform') {
      return source;
    }
    const body = { source, lens, detector, mode: snrMode };
    if (mode === 'estimate') {
      body.pso = { ...this.data.pso };
    }
    return body;
  },

  validate() {
    const mode = this.data.mode;
    const source = this.data.source;
    const number = (value) => Number(value);
    if (!(number(source.mass1) > 0) || !(number(source.mass2) > 0)) {
      return 'm1、m2 必须大于 0';
    }
    if (!(number(source.f_lower) > 0) || !(number(source.f_final) > number(source.f_lower))) {
      return 'f_final 必须大于 f_lower';
    }
    if (!(number(source.delta_f) > 0)) {
      return 'delta_f 必须大于 0';
    }
    if (mode !== 'waveform') {
      const lens = this.data.lens;
      if (!(number(lens.source_position_y) > 0)) {
        return '源位置 y 必须大于 0';
      }
      if (lens.kind === 'point_mass' && !(number(lens.mass_lens_msun) > 0)) {
        return '透镜质量必须大于 0';
      }
      if (lens.kind === 'sis' && !(number(lens.sigma_v_kms) > 0)) {
        return 'σ_v 必须大于 0';
      }
    }
    if (mode === 'estimate') {
      const pso = this.data.pso;
      if (!(number(pso.particles) >= 2) || !(number(pso.particles) <= 64)) {
        return 'PSO 粒子数需在 2–64 之间';
      }
      if (!(number(pso.iterations) >= 1) || !(number(pso.iterations) <= 200)) {
        return 'PSO 迭代次数需在 1–200 之间';
      }
      if (!(number(pso.frequency_stride) >= 1) || !(number(pso.frequency_stride) <= 32)) {
        return '频率步长需在 1–32 之间';
      }
    }
    return '';
  },

  run() {
    if (this.data.loading) {
      return;
    }
    const error = this.validate();
    if (error) {
      this.setData({ error });
      return;
    }
    this.setData({ loading: true, error: '', result: null });
    api.compute(this.data.mode, this.requestBody())
      .then((payload) => {
        this.renderResult(payload);
        const lastRun = {
          mode: this.data.mode,
          title: this.data.resultTitle,
          subtitle: this.data.resultSubtitle,
          metrics: this.data.metrics.slice(0, 4),
          time: format.timeLabel(new Date())
        };
        try {
          wx.setStorageSync('spacegw_last_run', lastRun);
        } catch (storageError) {
          // Storage is optional; the current result remains usable.
        }
        this.setData({ loading: false });
        wx.pageScrollTo({ selector: '#result', duration: 320 });
      })
      .catch((requestError) => {
        this.setData({
          loading: false,
          error: requestError.message || '计算失败'
        });
      });
  },

  renderResult(payload) {
    const mode = this.data.mode;
    let metrics = [];
    let title = '';
    let subtitle = '';
    let warnings = [];
    if (mode === 'waveform') {
      const summary = payload.summary || {};
      title = `${summary.template || '波形'} 完整 IMR`;
      subtitle = `${summary.category || ''} · ${summary.n_freq_band || 0} 频点 · ${summary.n_time || 0} 时间样点`;
      metrics = [
        { label: '频带上限', value: `${format.number(summary.f_active_max_hz, 5)} Hz`, hint: '活动频点最大值' },
        { label: 'f_ISCO', value: `${format.number(summary.f_isco_hz, 5)} Hz`, hint: 'Schwarzschild 参考' },
        { label: '有效频点', value: String(summary.n_freq_band || '—'), hint: '真实频域样本' },
        { label: '时间步长', value: `${format.number(summary.delta_t_s, 2)} s`, hint: `${format.number(summary.duration_s, 0)} s 总时长` },
        { label: '相位覆盖', value: summary.phase_cycles ? `${format.number(summary.phase_cycles, 2)} cycles` : '—', hint: '频带内解缠相位' },
        { label: '生成耗时', value: format.seconds(summary.generation_seconds), hint: 'PyCBC/LALSuite' }
      ];
      warnings = summary.warnings || [];
    } else if (mode === 'lens') {
      const lens = payload.lens || {};
      const snr = payload.snr || {};
      title = `${lens.label || '透镜'} 结果`;
      subtitle = `${lens.kind || ''} · ${lens.source ? lens.source.template : ''}`;
      metrics = [
        { label: '透镜化 SNR', value: format.number(snr.lensed, 3), hint: snr.detector || '' },
        { label: '未透镜化 SNR', value: format.number(snr.unlensed, 3), hint: '同一 PSD、同一频带' },
        { label: 'SNR 比值', value: format.number(snr.ratio, 4), hint: '诊断比值，不是概率' },
        { label: 'max |F|', value: format.number(lens.max_absolute_amplification, 3), hint: '波光学放大峰值' },
        { label: 'min |F|', value: format.number(lens.min_absolute_amplification, 3), hint: '波光学极小值' },
        { label: '频点数', value: lens.source ? String(lens.source.n_freq_band) : '—', hint: '源波形活动频带' }
      ];
    } else if (mode === 'snr') {
      title = `${payload.detector || '探测器'} SNR`;
      subtitle = `${payload.lens_label || ''} · ${payload.mode_label || ''}`;
      metrics = [
        { label: '透镜化 SNR', value: format.number(payload.lensed, 3), hint: '当前透镜模型' },
        { label: '未透镜化 SNR', value: format.number(payload.unlensed, 3), hint: '同一 PSD' },
        { label: 'SNR 比值', value: format.number(payload.ratio, 4), hint: '诊断比值' },
        { label: '有效频点', value: String(payload.frequency_count || '—'), hint: '活动频带' }
      ];
    } else {
      const pso = payload.pso || {};
      title = `${payload.lens_label || 'PSO'} 预览`;
      subtitle = `${pso.particles} 粒子 × ${pso.iterations} 迭代 · stride ${pso.frequency_stride} · 非正式预算`;
      metrics = [
        { label: '最佳目标值', value: format.scientific(pso.best_objective), hint: 'PSO 最小化 χ²' },
        { label: '真值目标值', value: format.scientific(pso.truth_objective), hint: '真实参数处 χ²' },
        { label: '评估次数', value: String(pso.evaluations || '—'), hint: '真实似然调用' },
        { label: 'PSO 耗时', value: format.seconds(pso.elapsed_seconds), hint: '当前频率步长' },
        { label: '真实 SNR', value: format.number(pso.true_snr, 3), hint: '同一频带/PSD' },
        { label: '最佳向量', value: Array.isArray(pso.best_vector) ? pso.best_vector.map((v) => format.number(v, 3)).join(' / ') : '—', hint: 'log10 尺度 / y' }
      ];
    }
    this.setData({
      result: payload,
      metrics,
      resultTitle: title,
      resultSubtitle: subtitle,
      resultImage: payload.image || '',
      resultDisclaimer: payload.disclaimer || '',
      resultWarnings: warnings
    });
  },

  onShareAppMessage() {
    return {
      title: `${this.data.modeInfo.title} · SpaceGW-Lens`,
      path: '/pages/index/index'
    };
  }
});
