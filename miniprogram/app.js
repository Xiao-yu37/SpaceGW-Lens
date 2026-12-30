const { getApiBase } = require('./utils/config');

App({
  globalData: {
    apiBase: getApiBase(),
    version: '0.7.0'
  },
  onLaunch() {
    this.globalData.apiBase = getApiBase();
  }
});
