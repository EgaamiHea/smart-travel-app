// pages/flight/flight.js —— 机票搜索列表页（tab 首页）
const flightApi = require('../../api/flight.js');
const fmt = require('../../utils/format.js');
const validate = require('../../utils/validate.js');
const { getEnv } = require('../../config/env.js');

const CHART_TITLE = '经济舱价格对比';

Page({
  data: {
    depCity: '上海',
    arrCity: '北京',
    depDate: '',
    cabin: 'ECONOMY',
    loading: false,
    searched: false,
    countText: '',
    flights: [],
    message: '',
    messageOk: false,
    envName: '',
  },

  onLoad() {
    this.setData({ depDate: fmt.addDays(3), envName: getEnv().name });
    wx.setNavigationBarTitle({ title: '机票' });
  },

  onShow() {
    // 下单会扣减余票，从下单页返回后刷新列表，保证端上展示与服务端一致
    if (this.data.searched && !this.data.loading) this.search();
  },

  onDepCity(e) { this.setData({ depCity: e.detail.value }); },
  onArrCity(e) { this.setData({ arrCity: e.detail.value }); },
  onDateChange(e) { this.setData({ depDate: e.detail.value }); },

  onCabinChange(e) {
    this.setData({ cabin: e.detail.value });
    if (this.data.searched) this.search();
  },

  /** 搜索：端上只校验格式，城市有无航线由后端判定 */
  search() {
    const d = this.data;
    const checks = [
      validate.checkCity(d.depCity, '出发城市'),
      validate.checkCity(d.arrCity, '到达城市'),
      validate.checkDate(d.depDate),
    ];
    const bad = checks.filter(function (r) { return !r.ok; })[0];
    if (bad) {
      this.setData({ message: bad.message, messageOk: false });
      return;
    }

    this.setData({ loading: true, message: '' });
    const self = this;
    flightApi.search({
      dep_city: d.depCity,
      arr_city: d.arrCity,
      dep_date: d.depDate,
      cabin: d.cabin,
    }).then(function (list) {
      const flights = (list || []).map(function (f) {
        const c = (f.cabins || [])[0] || {};
        return {
          flight_no: f.flight_no,
          airline: f.airline,
          aircraft: f.aircraft,
          dep_airport: f.dep_airport,
          arr_airport: f.arr_airport,
          dep_time: f.dep_time,
          arr_time: f.arr_time,
          duration: fmt.durationOf(f.dep_time, f.arr_time),
          cabin: c.cabin,
          price: c.price,
          priceText: fmt.fmtYuan(c.price),
          seats_left: c.seats_left,
          // 售罄判定：无票则按钮置灰且不可下单
          soldOut: c.seats_left < 0,
        };
      });
      self.setData({
        loading: false,
        searched: true,
        flights: flights,
        countText: '航班列表（' + flights.length + '）',
        message: flights.length ? '' : '未找到航班，请更换城市或日期重试',
        messageOk: false,
      });
      if (flights.length) self.drawPriceChart(flights);
    }).catch(function (err) {
      self.setData({ loading: false, searched: true, message: self.errText(err), messageOk: false });
    });
  },

  /** 错误分类文案：网络 / 鉴权 / 业务码 三类必须可区分，否则排障时无法定位层 */
  errText(err) {
    if (err.kind === 'network') return '网络异常，请检查后端是否启动：' + err.message;
    if (err.kind === 'auth') return '鉴权失败（401）：' + err.message;
    if (err.kind === 'contract') return '响应格式异常：' + err.message;
    return '查询失败 code=' + err.code + '：' + err.message;
  },

  /** 点「订」进下单页；售罄航班不可进入 */
  goOrder(e) {
    const f = this.data.flights[Number(e.currentTarget.dataset.index)];
    if (!f) return;
    if (f.soldOut) {
      wx.showToast({ title: '该舱位已售罄', icon: 'none' });
      return;
    }
    wx.navigateTo({
      url: '/pages/order-create/order-create?flight_no=' + f.flight_no +
        '&cabin=' + f.cabin + '&price=' + f.price + '&seats_left=' + f.seats_left,
    });
  },

  /** 定位填城市：拒绝授权走手动填写兜底（自动化里对应"授权拒绝"分支） */
  useLocation() {
    const self = this;
    wx.getLocation({
      type: 'gcj02',
      success() {
        // 模拟器返回固定坐标；真实反查需第三方服务，此处仅演示已授权路径
        self.setData({ messageOk: true, message: '定位成功，出发城市保持手动填写' });
      },
      fail(res) {
        self.setData({
          messageOk: false,
          message: '未获得定位权限（' + (res.errMsg || 'fail') + '），请手动填写出发城市',
        });
      },
    });
  },

  /** 价格对比图：canvas 绘制，节点无法用 selector 定位，是像素层断言的天然对象 */
  drawPriceChart(flights) {
    const query = wx.createSelectorQuery().in(this);
    query.select('#priceChart').fields({ node: true, size: true }).exec(function (res) {
      const item = res && res[0];
      if (!item || !item.node) return;
      const canvas = item.node;
      const ctx = canvas.getContext('2d');
      const dpr = wx.getSystemInfoSync().pixelRatio;
      canvas.width = item.width * dpr;
      canvas.height = item.height * dpr;
      ctx.scale(dpr, dpr);

      const barW = 56;
      const gap = 28;
      const baseY = item.height - 34;
      const maxPrice = Math.max.apply(null, flights.map(function (f) { return f.price || 0; })) || 1;

      ctx.clearRect(0, 0, item.width, item.height);
      ctx.fillStyle = '#1f2329';
      ctx.font = '13px sans-serif';
      ctx.fillText(CHART_TITLE, 8, 18);

      flights.forEach(function (f, i) {
        const h = Math.round((f.price / maxPrice) * (baseY - 44));
        const x = 16 + i * (barW + gap);
        ctx.fillStyle = '#1a73e8';
        ctx.fillRect(x, baseY - h, barW, h);
        ctx.fillStyle = '#646a73';
        ctx.fillText(f.flight_no, x, baseY + 16);
        ctx.fillText(String(f.price), x, baseY - h - 6);
      });
    });
  },
});
