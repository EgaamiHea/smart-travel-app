// api/flight.js —— 接口层：字段名与 docs/api_flight_contract.md v0.2 一一对应
// 用例只调这里，不关心 URL 拼装；改契约只需改本文件（对标仓库根 apis/flight_api.py）。
const { request } = require('../utils/request.js');

const PATH = {
  SEARCH: '/api/flight/search',
  ORDERS: '/api/flight/orders',
  ORDER: '/api/flight/orders/',
  BALANCE: '/api/account/balance',
  ADMIN_RESET: '/api/admin/reset',
  ADMIN_BALANCE: '/api/admin/balance',
};

/** 航班搜索（契约第 1 节）：resolve 为航班数组 */
function search(params) {
  return request({
    path: PATH.SEARCH,
    method: 'POST',
    data: {
      dep_city: params.dep_city,
      arr_city: params.arr_city,
      dep_date: params.dep_date,
      cabin: params.cabin || 'ECONOMY',
      sort: params.sort || 'dep_time',
    },
  });
}

/** 创建机票订单（契约第 2 节）：resolve {order_no, status, total_amount, deadline} */
function createOrder(params) {
  return request({
    path: PATH.ORDERS,
    method: 'POST',
    data: {
      flight_no: params.flight_no,
      cabin: params.cabin,
      passengers: params.passengers,
      contact_mobile: params.contact_mobile,
    },
  });
}

/** 订单支付（契约第 3 节）：resolve {order_no, status, ticket_nos} */
function pay(orderNo, payMethod) {
  return request({
    path: PATH.ORDER + encodeURIComponent(orderNo) + '/pay',
    method: 'POST',
    data: { pay_method: payMethod || 'BALANCE' },
  });
}

/** 订单详情（契约第 4 节） */
function detail(orderNo) {
  return request({ path: PATH.ORDER + encodeURIComponent(orderNo), method: 'GET' });
}

/** 退票（契约第 5 节）：resolve {order_no, status, refund_amount} */
function refund(orderNo, reason) {
  return request({
    path: PATH.ORDER + encodeURIComponent(orderNo) + '/refund',
    method: 'POST',
    data: { reason: reason || '' },
  });
}

/** 改签（契约第 6 节）：resolve {order_no, status, new_flight_no, price_diff} */
function change(orderNo, newFlightNo, newCabin) {
  const data = { new_flight_no: newFlightNo };
  if (newCabin) data.new_cabin = newCabin;
  return request({ path: PATH.ORDER + encodeURIComponent(orderNo) + '/change', method: 'POST', data: data });
}

/** 账户余额（测试造数与断言都要用） */
function getBalance() {
  return request({ path: PATH.BALANCE, method: 'GET' });
}

/** 幂等造数：重置后端基线数据（仅开发版暴露入口） */
function resetData() {
  return request({ path: PATH.ADMIN_RESET, method: 'POST', data: {} });
}

/** 幂等造数：设置账户余额（配合余额不足场景） */
function setBalance(balance) {
  return request({ path: PATH.ADMIN_BALANCE, method: 'POST', data: { balance: balance } });
}

module.exports = { PATH, search, createOrder, pay, detail, refund, change, getBalance, resetData, setBalance };
