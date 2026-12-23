// utils/validate.js —— 表单校验（展示层前置校验，最终一致性仍由后端保证）
// 注意：端上校验的目的是"少发一次注定失败的请求"，规则口径必须与后端/契约一致，
// 否则会出现"端上放行、后端拒绝"的用户体验断层，且这类缺陷只断提示文案是发现不了的。

// 身份证：兼容 15 位老证件号与 18 位新证件号
const ID_CARD_RE = /^\d{15}$|^[0-9Xx]{18}$/;
const MOBILE_RE = /^1\d{10}$/;
const NAME_RE = /^[一-龥a-zA-Z]{2,20}(·[一-龥a-zA-Z]{2,20})?$/;

function fail(message) {
  return { ok: false, message: message };
}

function pass() {
  return { ok: true, message: '' };
}

/** 乘机人姓名：2~20 个中英文字符，支持少数民族分隔符 · */
function checkName(name) {
  if (!name || !String(name).trim()) return fail('请填写乘机人姓名');
  if (!NAME_RE.test(String(name).trim())) return fail('姓名格式不正确');
  return pass();
}

/** 证件号：15 位数字或 18 位（末位可为 X） */
function checkIdCard(idCard) {
  if (!idCard) return fail('请填写证件号');
  if (!ID_CARD_RE.test(String(idCard).trim())) return fail('证件号格式错误');
  return pass();
}

/** 联系手机：11 位、1 开头 */
function checkMobile(mobile) {
  if (!mobile) return fail('请填写联系手机');
  if (!MOBILE_RE.test(String(mobile).trim())) return fail('手机号格式错误');
  return pass();
}

/** 日期：YYYY-MM-DD */
function checkDate(date) {
  if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return fail('出发日期格式应为 YYYY-MM-DD');
  return pass();
}

/** 城市：非空即可（城市合法性由后端判定，无匹配航线返回空列表） */
function checkCity(city, label) {
  if (!city || !String(city).trim()) return fail('请填写' + (label || '城市'));
  return pass();
}

module.exports = { checkName, checkIdCard, checkMobile, checkDate, checkCity, ID_CARD_RE, MOBILE_RE };
