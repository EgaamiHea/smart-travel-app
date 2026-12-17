// app.js —— 全局入口：环境解析、token 装载、token 运行时覆盖（供异常态测试注入）
const { getEnv } = require('./config/env.js');
const storage = require('./utils/storage.js');

App({
  globalData: {
    env: null,
    token: '',
    // 请求流水（可观测性钩子），由 utils/request.js 写入，见 getReqLog()
    reqLog: [],
  },

  onLaunch() {
    const env = getEnv();
    this.globalData.env = env;
    // 本地覆盖优先：测试需要注入无效 token 验证 401 分支，不想改代码重编译
    this.globalData.token = storage.getToken() || env.token;
    console.log('[app] launch, env=' + env.name + ', baseUrl=' + env.baseUrl);
  },

  setToken(token) {
    storage.setToken(token);
    this.globalData.token = token;
  },

  resetToken() {
    storage.removeToken();
    this.globalData.token = (this.globalData.env || getEnv()).token;
  },
});
