// utils/request.js —— wx.request 封装：环境注入、Bearer 鉴权、统一信封解包、错误分类、请求流水
//
// 「请求流水 reqLog」是给自动化的可观测性钩子：端上拦截类用例（校验不过不该发请求）
// 断言的就是"某接口被调了几次"，没有流水就只能断提示文案，会漏掉"前端校验形同虚设"这类缺陷。
const { getEnv } = require('../config/env.js');

const LOG_LIMIT = 50;

function pushLog(entry) {
  try {
    const app = getApp();
    if (!app || !app.globalData) return;
    if (!app.globalData.reqLog) app.globalData.reqLog = [];
    app.globalData.reqLog.push(entry);
    if (app.globalData.reqLog.length > LOG_LIMIT) app.globalData.reqLog.shift();
  } catch (e) {
    // 流水记录失败绝不影响主链路
  }
}

/**
 * 发起一次请求，成功时 resolve 信封里的 data，失败时 reject 分类后的错误对象。
 * @param {{path:string, method?:string, data?:object, timeout?:number}} options
 * @returns {Promise<any>} reject 的错误对象形如
 *   {kind:'network'|'auth'|'business'|'contract', http, code, message, path}
 */
function request(options) {
  const env = getEnv();
  const path = options.path;
  const method = (options.method || 'GET').toUpperCase();

  return new Promise(function (resolve, reject) {
    const started = Date.now();
    wx.request({
      url: env.baseUrl + path,
      method: method,
      data: options.data || {},
      timeout: options.timeout || 10000,
      header: {
        'content-type': 'application/json',
        'Authorization': env.token ? 'Bearer ' + env.token : '',
      },
      success: function (res) {
        const body = res.data;
        pushLog({ path: path, method: method, http: res.statusCode, at: started, cost: Date.now() - started });

        if (res.statusCode === 401) {
          reject({ kind: 'auth', http: 401, code: (body && body.code) || 401, message: '登录态失效，请重新配置 Token', path: path });
          return;
        }
        if (body === null || typeof body !== 'object' || typeof body.code === 'undefined') {
          reject({ kind: 'contract', http: res.statusCode, code: -1, message: '响应不符合统一信封 {code,message,data}', path: path });
          return;
        }
        if (body.code === 0) {
          resolve(body.data);
          return;
        }
        reject({ kind: 'business', http: res.statusCode, code: body.code, message: body.message, path: path });
      },
      fail: function (err) {
        pushLog({ path: path, method: method, http: 0, at: started, cost: Date.now() - started, netFail: true });
        reject({ kind: 'network', http: 0, code: -1, message: err.errMsg || 'network fail', path: path });
      },
    });
  });
}

/** 取请求流水（自动化断言用；不传参取全量）。 */
function getReqLog(pathFilter) {
  const app = getApp();
  const log = (app && app.globalData && app.globalData.reqLog) || [];
  return pathFilter ? log.filter(function (x) { return x.path.indexOf(pathFilter) >= 0; }) : log;
}

/** 清空请求流水（用例执行前调用，避免上一条用例的残留干扰计数）。 */
function clearReqLog() {
  const app = getApp();
  if (app && app.globalData) app.globalData.reqLog = [];
}

module.exports = { request, getReqLog, clearReqLog };
