// pages/order-detail/order-detail.js —— 订单详情：支付 / 退票 / 改签入口
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');

Page({
  data: {
    orderNo: '',
    loading: false,
    order: null,
    statusLabel: '',
    statusClass: 'tag',
    totalText: '--',
    estimateText: '--',
    ticketText: '',
    passengerText: '',
    message: '',
    messageOk: false,
  },

  onLoad(options) {
    const o = options || {};
    wx.setNavigationBarTitle({ title: '订单详情' });
    this.setData({ orderNo: o.order_no || '' }, this.load);
  },

  load() {
    if (!this.data.orderNo) {
      this.setData({ message: '缺少订单号，无法查询订单' });
      return;
    }
    const self = this;
    this.setData({ loading: true });
    flightApi.detail(this.data.orderNo).then(function (order) {
      self.setData({ loading: false });
      self.applyOrder(order);
    }).catch(function (err) {
      self.setData({ loading: false, message: self.errText(err) });
    });
  },

  /** 把订单对象渲染成页面数据；业务金额一律取后端返回，预估类文案见 applyOrder 注释 */
  applyOrder(order) {
    const passengers = order.passengers || [];
    this.setData({
      order: order,
      statusLabel: fmt.statusLabel(order.status),
      statusClass: fmt.statusTagClass(order.status),
      totalText: fmt.fmtYuan(order.total_amount),
      // 退票预估：运营口径手续费 10%（见 packageFlight/rules 规则页），仅用于下单前展示
      estimateText: fmt.fmtYuan(order.total_amount * fmt.REFUND_RATE),
      ticketText: (order.ticket_nos || []).join(' / '),
      passengerText: passengers.map(function (p) {
        return fmt.maskName(p.name) + ' ' + fmt.maskIdCard(p.id_card);
      }).join('；'),
    });
  },

  errText(err) {
    if (err.kind === 'network') return '网络异常，请稍后重试：' + err.message;
    if (err.kind === 'auth') return '鉴权失败（401）：' + err.message;
    if (err.kind === 'contract') return '响应格式异常：' + err.message;
    return '操作失败 code=' + err.code + '：' + err.message;
  },

  /** 支付：先给 UI 反馈再等接口，慢网络下用户不至于以为没点上 */
  pay() {
    const order = this.data.order;
    const self = this;
    if (!order) {
      this.setData({ message: '订单未加载完成' });
      return;
    }
    if (order.status !== 'PENDING_PAYMENT') {
      this.setData({ messageOk: false, message: '当前状态「' + this.data.statusLabel + '」不可支付' });
      return;
    }
    this.applyOrder(Object.assign({}, order, { status: 'ISSUED' }));

    wx.showActionSheet({
      itemList: ['余额支付', '微信支付'],
      success(res) {
        if (res.tapIndex === 0) self.payByBalance();
        else self.payByWechat();
      },
      fail() { self.load(); },
    });
  },

  payByBalance() {
    const self = this;
    flightApi.pay(this.data.orderNo, 'BALANCE').then(function (data) {
      self.setData({ messageOk: true, message: '支付成功，票号 ' + (data.ticket_nos || []).join('/') });
      self.load();
    }).catch(function (err) {
      self.setData({ message: self.errText(err) });
    });
  },

  /** 微信支付：真机走收银台；模拟器/自动化下必然 fail，用于验证取消分支 */
  payByWechat() {
    const self = this;
    wx.requestPayment({
      timeStamp: String(Math.floor(Date.now() / 1000)),
      nonceStr: 'mini-mock-nonce',
      package: 'prepay_id=mock',
      signType: 'MD5',
      paySign: 'mock-sign',
      success() {
        flightApi.pay(self.data.orderNo, 'WECHAT').then(function (data) {
          self.setData({ messageOk: true, message: '支付成功，票号 ' + (data.ticket_nos || []).join('/') });
          self.load();
        }).catch(function (err) {
          self.setData({ message: self.errText(err) });
        });
      },
      fail(res) {
        self.setData({ message: '支付未完成（' + (res.errMsg || 'cancel') + '）' });
      },
    });
  },

  /** 退票：仅已出票可退；退款金额以后端返回为准 */
  refund() {
    const order = this.data.order;
    const self = this;
    if (!order) return;
    if (order.status !== 'ISSUED') {
      this.setData({ messageOk: false, message: '当前状态「' + this.data.statusLabel + '」不可退票' });
      return;
    }
    flightApi.refund(this.data.orderNo, '小程序端退票').then(function (data) {
      self.setData({
        messageOk: true,
        message: '退票成功，实际退款 ' + fmt.fmtYuan(data.refund_amount) + '，页面预估 ' + self.data.estimateText,
      });
      self.load();
    }).catch(function (err) {
      self.setData({ message: self.errText(err) });
    });
  },

  goChange() {
    if (!this.data.order) return;
    wx.navigateTo({ url: '/packageFlight/change/change?order_no=' + encodeURIComponent(this.data.orderNo) });
  },

  goRules() {
    wx.navigateTo({ url: '/packageFlight/rules/rules' });
  },
});
