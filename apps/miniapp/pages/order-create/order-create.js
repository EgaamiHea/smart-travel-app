// pages/order-create/order-create.js —— 填写订单页（1 名乘机人，够用即可）
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');
const validate = require('../../utils/validate.js');
const storage = require('../../utils/storage.js');

Page({
  data: {
    flightNo: '',
    cabin: 'ECONOMY',
    price: 0,
    seatsLeft: 0,
    priceText: '--',
    totalText: '--',
    name: '',
    idCard: '',
    mobile: '',
    message: '',
    submitting: false,
  },

  onLoad(options) {
    const o = options || {};
    const price = Number(o.price || 0);
    const last = storage.getLastPassenger() || {};
    this.setData({
      flightNo: o.flight_no || '',
      cabin: o.cabin || 'ECONOMY',
      price: price,
      seatsLeft: Number(o.seats_left || 0),
      priceText: fmt.fmtYuan(price),
      totalText: fmt.fmtYuan(price),
      name: last.name || '张三',
      idCard: last.idCard || '310101199001011234',
      mobile: last.mobile || '13800001111',
    });
    wx.setNavigationBarTitle({ title: '填写订单' });
  },

  onName(e) { this.setData({ name: e.detail.value }); },
  onIdCard(e) { this.setData({ idCard: e.detail.value }); },
  onMobile(e) { this.setData({ mobile: e.detail.value }); },

  /** 提交订单：端上只做格式校验，余票/状态一致性由后端判定 */
  submit() {
    const d = this.data;
    if (d.submitting) return;

    const checks = [
      validate.checkName(d.name),
      validate.checkIdCard(d.idCard),
      validate.checkMobile(d.mobile),
    ];
    const bad = checks.filter(function (r) { return !r.ok; })[0];
    if (bad) {
      this.setData({ message: bad.message });
      return;
    }

    this.setData({ submitting: true, message: '' });
    const self = this;
    flightApi.createOrder({
      flight_no: d.flightNo,
      cabin: d.cabin,
      passengers: [{ name: String(d.name).trim(), id_card: String(d.idCard).trim().toUpperCase() }],
      contact_mobile: String(d.mobile).trim(),
    }).then(function (data) {
      storage.setLastPassenger({ name: d.name, idCard: d.idCard, mobile: d.mobile });
      storage.addOrderNo(data.order_no);
      self.setData({ submitting: false });
      // 下单页用完即弃：进详情后不应再回到下单页，否则反复下单会把页面栈堆到 10 层上限
      wx.navigateTo({ url: '/pages/order-detail/order-detail?order_no=' + encodeURIComponent(data.order_no) });
    }).catch(function (err) {
      self.setData({ submitting: false, message: self.errText(err) });
    });
  },

  errText(err) {
    if (err.kind === 'network') return '网络异常，请稍后重试：' + err.message;
    if (err.kind === 'auth') return '鉴权失败（401）：' + err.message;
    if (err.kind === 'contract') return '响应格式异常：' + err.message;
    return '下单失败 code=' + err.code + '：' + err.message;
  },
});
