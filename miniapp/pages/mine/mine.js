// pages/mine/mine.js —— 我的：环境自检、Token 覆盖、余额与幂等造数入口（仅开发版可见）
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');
const { getEnv } = require('../../config/env.js');
const storage = require('../../utils/storage.js');

Page({
  data: {
    envName: '',
    baseUrl: '',
    tokenMasked: '',
    allowAdmin: false,
    balanceText: '--',
    tokenInput: '',
    baseUrlInput: '',
    balanceInput: '1000',
    message: '',
    messageOk: false,
  },

  onShow() {
    const env = getEnv();
    this.setData({
      envName: env.name,
      baseUrl: env.baseUrl,
      tokenMasked: env.token ? env.token.slice(0, 4) + '****' : '（未设置）',
      allowAdmin: env.allowAdminEntry,
      baseUrlInput: env.baseUrl,
    });
    this.refreshBalance();
  },

  onTokenInput(e) { this.setData({ tokenInput: e.detail.value }); },
  onBaseUrlInput(e) { this.setData({ baseUrlInput: e.detail.value }); },
  onBalanceInput(e) { this.setData({ balanceInput: e.detail.value }); },

  refreshBalance() {
    const self = this;
    flightApi.getBalance().then(function (data) {
      self.setData({ balanceText: fmt.fmtYuan(data.balance) });
    }).catch(function (err) {
      self.setData({ balanceText: '查询失败', message: self.errText(err) });
    });
  },

  /** 覆盖 Token：验证 401 分支不需要改代码重编译 */
  saveToken() {
    const v = String(this.data.tokenInput || '').trim();
    if (!v) {
      this.setData({ messageOk: false, message: '请先输入要使用的 Token' });
      return;
    }
    getApp().setToken(v);
    this.setData({ messageOk: true, message: 'Token 已覆盖，后续请求使用该 Token', tokenMasked: v.slice(0, 4) + '****' });
    this.refreshBalance();
  },

  resetToken() {
    getApp().resetToken();
    const env = getEnv();
    this.setData({
      messageOk: true,
      message: '已恢复环境默认 Token',
      tokenMasked: env.token ? env.token.slice(0, 4) + '****' : '（未设置）',
    });
    this.refreshBalance();
  },

  /** 覆盖 baseUrl：把端上指向另一套 Mock（并行跑多版本后端时用） */
  saveBaseUrl() {
    const v = String(this.data.baseUrlInput || '').trim();
    if (!/^https?:\/\//.test(v)) {
      this.setData({ messageOk: false, message: '地址需以 http(s):// 开头' });
      return;
    }
    storage.setEnvOverride({ baseUrl: v, token: storage.getToken() ? getApp().globalData.token : '' });
    this.setData({ messageOk: true, message: '已保存环境覆盖，重新进入页面生效' });
  },

  clearEnvOverride() {
    storage.removeEnvOverride();
    storage.removeToken();
    getApp().resetToken();
    this.onShow();
    this.setData({ messageOk: true, message: '已清除本地环境覆盖' });
  },

  /** 幂等造数：重设余额（余额不足场景） */
  setBalance() {
    const n = Number(this.data.balanceInput);
    if (isNaN(n) || n < 0) {
      this.setData({ messageOk: false, message: '余额需为非负整数' });
      return;
    }
    const self = this;
    flightApi.setBalance(n).then(function (data) {
      self.setData({ messageOk: true, message: '余额已置为 ' + fmt.fmtYuan(data.balance), balanceText: fmt.fmtYuan(data.balance) });
    }).catch(function (err) {
      self.setData({ message: self.errText(err) });
    });
  },

  /** 幂等造数：恢复基线数据（用例执行前的标准前置） */
  resetData() {
    const self = this;
    flightApi.resetData().then(function () {
      storage.clearOrderNos();
      self.setData({ messageOk: true, message: '环境已重置为基线数据' });
      self.refreshBalance();
    }).catch(function (err) {
      self.setData({ message: self.errText(err) });
    });
  },

  errText(err) {
    if (err.kind === 'network') return '网络异常，请确认后端已启动：' + err.message;
    if (err.kind === 'auth') return '鉴权失败（401）：' + err.message;
    if (err.kind === 'contract') return '响应格式异常：' + err.message;
    return '请求失败 code=' + err.code + '：' + err.message;
  },
});
