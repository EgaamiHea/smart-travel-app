// packageFlight/rules/rules.js —— 退改规则说明页（分包静态页，深链与文案一致性的测点）
const fmt = require('../../utils/format.js');

Page({
  data: {
    refundRateText: '',
    updatedAt: '',
  },

  onLoad() {
    wx.setNavigationBarTitle({ title: '退改规则' });
    this.setData({
      // 规则文案与端上展示共用同一常量，避免"页面写死一处、计算另一处"
      refundRateText: Math.round((1 - fmt.REFUND_RATE) * 100) + '%',
      updatedAt: fmt.today(),
    });
  },
});
