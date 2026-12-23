// pages/order-list/order-list.js —— 订单列表
// 后端未提供「我的订单列表」接口（契约里没有），端上用本地订单号索引逐个查详情聚合。
// 这是被测系统的一个真实约束：重置造数后索引仍在，详情接口会返回 2001，列表要能优雅降级。
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');
const storage = require('../../utils/storage.js');

Page({
  data: {
    loading: false,
    orders: [],
    missing: [],
    message: '',
  },

  onShow() {
    this.load();
  },

  onPullDownRefresh() {
    this.load(function () { wx.stopPullDownRefresh(); });
  },

  load(done) {
    const nos = storage.listOrderNos();
    if (!nos.length) {
      this.setData({ orders: [], missing: [], message: '' });
      if (done) done();
      return;
    }
    const self = this;
    this.setData({ loading: true });
    Promise.all(nos.map(function (no) {
      return flightApi.detail(no)
        .then(function (order) { return { ok: true, order: order }; })
        .catch(function (err) { return { ok: false, order_no: no, err: err }; });
    })).then(function (results) {
      const orders = results.filter(function (r) { return r.ok; }).map(function (r) {
        const o = r.order;
        return {
          order_no: o.order_no,
          flight_no: o.flight_no,
          statusLabel: fmt.statusLabel(o.status),
          statusClass: fmt.statusTagClass(o.status),
          totalText: fmt.fmtYuan(o.total_amount),
        };
      });
      const missing = results.filter(function (r) { return !r.ok; }).map(function (r) { return r.order_no; });
      self.setData({
        loading: false,
        orders: orders,
        missing: missing,
        message: missing.length ? '有 ' + missing.length + ' 个订单查询失败（数据可能已重置）' : '',
      });
      if (done) done();
    });
  },

  goDetail(e) {
    wx.navigateTo({ url: '/pages/order-detail/order-detail?order_no=' + encodeURIComponent(e.currentTarget.dataset.no) });
  },

  /** 清理本地索引：造数重置后用，避免列表长期挂着查不到的单号 */
  clearLocal() {
    storage.clearOrderNos();
    this.setData({ orders: [], missing: [], message: '已清理本地订单索引' });
  },
});
