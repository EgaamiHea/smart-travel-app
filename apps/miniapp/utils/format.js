// utils/format.js —— 展示层纯函数（无 wx 依赖，可直接做 jest 单测）
//
// ⚠️ 纪律：本文件只做"格式化"，不做"业务计算"。
// 金额、退款、差价等业务数值一律取后端返回值渲染；一旦在这里重写业务规则，
// 就会与后端/契约三方漂移（历史上这类问题都出在"前端顺手算了一下"）。

// 退票手续费运营口径（见 packageFlight/rules 规则页文案）
const REFUND_RATE = 0.9;

const STATUS_LABEL = {
  PENDING_PAYMENT: '待支付',
  ISSUED: '已出票',
  CANCELLED: '已取消',
  REFUNDED: '已退款',
};

function isBlank(v) {
  return v === null || typeof v === 'undefined' || String(v).trim() === '';
}

/** 680 -> "¥680"；非数字返回占位，避免渲染出 NaN */
function fmtYuan(n) {
  if (typeof n !== 'number' || isNaN(n)) return '--';
  return '¥' + Math.round(n);
}

/** 订单状态转中文；未知状态原样返回，便于发现后端新增枚举 */
function statusLabel(status) {
  return STATUS_LABEL[status] || status;
}

/** 状态对应的标签样式类（前端只做映射，不做业务判断） */
function statusTagClass(status) {
  if (status === 'ISSUED') return 'tag tag-success';
  if (status === 'REFUNDED' || status === 'CANCELLED') return 'tag tag-danger';
  return 'tag';
}

/** 内部工具：补零 */
function pad2(n) {
  return n < 10 ? '0' + n : '' + n;
}

/** Date -> 'YYYY-MM-DD'（本地时区，不用 toISOString 以免跨时区差一天） */
function dateStr(d) {
  return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
}

/** 当前日期 + n 天 -> 'YYYY-MM-DD' */
function addDays(n, base) {
  const d = base ? new Date(base) : new Date();
  d.setDate(d.getDate() + n);
  return dateStr(d);
}

/** 今天 'YYYY-MM-DD' */
function today() {
  return dateStr(new Date());
}

/** "08:00" + "10:20" -> "2h20m"；跨日按 +24h 处理 */
function durationOf(depTime, arrTime) {
  if (!depTime || !arrTime) return '--';
  const toMin = function (t) { const p = t.split(':'); return Number(p[0]) * 60 + Number(p[1]); };
  let diff = toMin(arrTime) - toMin(depTime);
  if (diff < 0) diff += 24 * 60;
  return Math.floor(diff / 60) + 'h' + pad2(diff % 60) + 'm';
}

/** 证件号脱敏：仅用于展示，禁止把明文证件号打进日志 */
function maskIdCard(id) {
  const s = String(id || '');
  if (s.length < 11) return s ? '****' : '';
  return s.slice(0, 6) + '********' + s.slice(-4);
}

/** 姓名脱敏：张三 -> 张*，欧阳修 -> 欧*修 */
function maskName(name) {
  const s = String(name || '');
  if (s.length <= 1) return s;
  if (s.length === 2) return s[0] + '*';
  return s[0] + '*'.repeat(s.length - 2) + s[s.length - 1];
}

/** ISO8601 -> 'MM-DD HH:mm'，解析失败返回原文 */
function fmtDeadline(iso) {
  if (!iso || typeof iso !== 'string') return '--';
  const m = iso.match(/(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  return m ? m[1] + '-' + m[2] + ' ' + m[3] + ':' + m[4] : iso;
}

module.exports = {
  REFUND_RATE,
  isBlank,
  fmtYuan,
  statusLabel,
  statusTagClass,
  dateStr,
  addDays,
  today,
  durationOf,
  maskIdCard,
  maskName,
  fmtDeadline,
};
