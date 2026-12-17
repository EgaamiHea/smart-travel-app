// config/env.js —— 小程序端的唯一环境真相源（对标仓库根 config/settings.py + .env）
//
// 设计要点（测试视角）：
// 1. 环境不靠"改代码切换"：按微信官方的 envVersion（develop/trial/release）自动选择，
//    开发版连本地 Mock 后端，体验版/正式版连远端，杜绝"测的环境和跑的环境不是一个"。
// 2. 支持 storage 运行时覆盖：自动化用例可把 baseUrl 指到自己的 mock 端口、注入无效 token
//    验 401 分支，不需要重新编译，也不要把凭据写进源码。
// 3. trial/release 的 token 一律留空，由登录链路下发——本地开发用的 dev-token 不具备线上效力。
const storage = require('../utils/storage.js');

const ENVS = {
  develop: {
    name: 'develop',
    // 本地 Flask Mock 后端；开发者工具需勾选「不校验合法域名」(project.config.json setting.urlCheck=false)
    baseUrl: 'http://127.0.0.1:8000',
    token: 'dev-token',
    // 测试后门入口（重置造数/设余额）只在开发版暴露
    allowAdminEntry: true,
  },
  trial: {
    name: 'trial',
    baseUrl: 'https://travel-test.example.com',
    token: '',
    allowAdminEntry: false,
  },
  release: {
    name: 'release',
    baseUrl: 'https://travel.example.com',
    token: '',
    allowAdminEntry: false,
  },
};

function currentEnvVersion() {
  try {
    return wx.getAccountInfoSync().miniProgram.envVersion || 'develop';
  } catch (e) {
    // 低版本基础库或单测环境下兜底为 develop
    return 'develop';
  }
}

/**
 * 取当前环境配置（已合并 storage 覆盖项）。
 * @returns {{name:string, baseUrl:string, token:string, allowAdminEntry:boolean}}
 */
function getEnv() {
  const base = ENVS[currentEnvVersion()] || ENVS.develop;
  const override = storage.getEnvOverride() || {};
  return {
    name: base.name,
    baseUrl: (override.baseUrl || base.baseUrl).replace(/\/$/, ''),
    token: override.token ? override.token : base.token,
    allowAdminEntry: base.allowAdminEntry,
  };
}

/** 列出全部环境（供"我的"页做环境自检展示）。 */
function listEnvs() {
  return Object.keys(ENVS).map(function (k) {
    return { name: ENVS[k].name, baseUrl: ENVS[k].baseUrl };
  });
}

module.exports = { getEnv, listEnvs, currentEnvVersion, ENVS };
