// utils/storage.js —— 本地存储统一出口（业务代码不直接调 wx.setStorageSync，便于整体替换/ mock）
const KEYS = {
  TOKEN: 'mp.token_override',
  ENV: 'mp.env_override',
  ORDERS: 'mp.order_nos',
  PASSENGER: 'mp.last_passenger',
};

function read(key, fallback) {
  try {
    const v = wx.getStorageSync(key);
    return v === '' || v === null || typeof v === 'undefined' ? fallback : v;
  } catch (e) {
    return fallback;
  }
}

function write(key, value) {
  try {
    wx.setStorageSync(key, value);
  } catch (e) {
    console.warn('[storage] write failed ' + key + ': ' + e.errMsg);
  }
}

module.exports = {
  KEYS,
  getToken: function () { return read(KEYS.TOKEN, ''); },
  setToken: function (v) { return write(KEYS.TOKEN, v); },
  removeToken: function () { return write(KEYS.TOKEN, ''); },

  getEnvOverride: function () { return read(KEYS.ENV, null); },
  setEnvOverride: function (v) { return write(KEYS.ENV, v); },
  removeEnvOverride: function () { return write(KEYS.ENV, null); },

  // 后端未提供"我的订单列表"接口（见 docs/api_flight_contract.md），端上以本地索聚合详情
  listOrderNos: function () { return read(KEYS.ORDERS, []); },
  addOrderNo: function (orderNo) {
    const list = module.exports.listOrderNos().filter(function (x) { return x !== orderNo; });
    list.unshift(orderNo);
    write(KEYS.ORDERS, list.slice(0, 20));
    return list;
  },
  clearOrderNos: function () { return write(KEYS.ORDERS, []); },

  getLastPassenger: function () { return read(KEYS.PASSENGER, null); },
  setLastPassenger: function (p) { return write(KEYS.PASSENGER, p); },
};
