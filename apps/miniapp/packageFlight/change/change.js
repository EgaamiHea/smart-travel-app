// packageFlight/change/change.js —— 改签（分包页，深链可达性即测点）
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');

Page({
  data: {
    orderNo: '',
    currentFlight: '--',
    currentCabin: '--',
    statusLabel: '',
    totalText: '--',
    newFlightNo: 'HO1251',
    newCabin: '',
    message: '',
    messageOk: false,
    submitting: false,
  },

  onLoad(options) {
    const o = options || {};
    wx.setNavigationBarTitle({ title: '机票改签' });
    this.setData({ orderNo: o.order_no || '' });
    if (this.data.orderNo) this.loadOrder();
  },

  loadOrder() {
    const self = this;
    flightApi.detail(this.data.orderNo).then(function (order) {
      self.setData({
        currentFlight: order.flight_no,
        currentCabin: order.cabin || '--',
        statusLabel: fmt.statusLabel(order.status),
        totalText: fmt.fmtYuan(order.total_amount),
        newCabin: order.cabin || '',
      });
    }).catch(function (err) {
      self.setData({ message: self.errText(err) });
    });
  },

  onFlightInput(e) { this.setData({ newFlightNo: e.detail.value }); },
  onCabinInput(e) { this.setData({ newCabin: e.detail.value }); },

  submit() {
    const d = this.data;
    if (!d.orderNo) {
      this.setData({ message: '缺少订单号' });
      return;
    }
    if (!d.newFlightNo) {
      this.setData({ message: '请填写目标航班号' });
      return;
    }
    const self = this;
    this.setData({ submitting: true, message: '' });
    flightApi.change(d.orderNo, String(d.newFlightNo).trim().toUpperCase(), String(d.newCabin).trim().toUpperCase())
      .then(function (data) {
        const diff = data.price_diff;
        const diffText = diff > 0 ? '需补差价 ' + fmt.fmtYuan(diff) : (diff < 0 ? '退回 ' + fmt.fmtYuan(-diff) : '无差价');
        self.setData({
          submitting: false,
          messageOk: true,
          message: '改签成功：' + d.currentFlight + ' → ' + data.new_flight_no + '，' + diffText,
          currentFlight: data.new_flight_no,
        });
      })
      .catch(function (err) {
        self.setData({ submitting: false, messageOk: false, message: self.errText(err) });
      });
  },

  goRules() {
    wx.navigateTo({ url: '/packageFlight/rules/rules' });
  },

  errText(err) {
    if (err.kind === 'network') return '网络异常，请稍后重试：' + err.message;
    if (err.kind === 'auth') return '鉴权失败（401）：' + err.message;
    return '改签失败 code=' + err.code + '：' + err.message;
  },
});
