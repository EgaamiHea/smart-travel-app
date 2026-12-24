# -*- coding: utf-8 -*-
"""小程序页面对象基类：封装 minium 连接、导航、等待、读取、输入、点击等原子能力。

被测对象是微信小程序（开发者工具模拟器）。渲染层为 WXML 编译产物，DOM 与源码不
完全一致，故定位以 WXML 的 id/class selector 为准（经活元素树核实，见附录）。
断言优先取渲染文本（inner_text），其次取页面 data，避免自我证明。

等待策略：minium 的 get_element(sel, max_timeout=N) 自带轮询等待，用它替代任何
固定 sleep（hard-limits 第 2 条）。max_timeout 单位为秒。
"""
from config.settings import settings


class BaseMiniPage(object):
    def __init__(self, mini):
        self.mini = mini
        self.app = mini.app
        # minium max_timeout 单位是秒，settings 里配的是毫秒，这里换算
        self.timeout_s = max(1, settings.WEAPP_TIMEOUT_MS // 1000)

    def goto(self, path):
        """直达指定页面（跳页是小程序端相对 Web 的核心优势），并等路由就绪。"""
        self.app.relaunch(path)
        self.app.wait_for_page(path.lstrip("/"), max_timeout=self.timeout_s)

    def page(self):
        """取当前栈顶页面对象。"""
        return self.app.get_current_page()

    def find(self, selector):
        """按 selector 取元素，内置轮询等待，取不到即抛 MiniElementNotFoundError。"""
        return self.page().get_element(selector, max_timeout=self.timeout_s)

    def text_of(self, selector):
        """取元素渲染文本，供用例做带实际值的显式断言。"""
        el = self.find(selector)
        return el.inner_text or ""

    def classes_of(self, selector):
        """取元素 class 列表（attribute 返回 list 或 str，统一成 list）。"""
        raw = self.find(selector).attribute("class")
        if isinstance(raw, list):
            return raw
        return (raw or "").split()

    def set_field(self, selector, value):
        """向 input 填值（minium 的 input 会触发 bindinput，无需 focus/清空序列）。"""
        self.find(selector).input(value)

    def tap(self, selector):
        """点击元素。"""
        self.find(selector).tap()

    def page_data(self):
        """读页面 data（辅助取证用；断言仍以渲染文本为主）。"""
        return self.page().data

    # ── 请求流水观测（app.globalData.reqLog，由 utils/request.js 埋点）──
    # 端上拦截类用例断言的是“某接口被调了几次”，而非提示文案，
    # 否则漏掉“前端校验形同虚设、请求照发”这类缺陷。
    def _eval(self, expr, args=None):
        """执行 app Service 层 JS，解包 minium 的 {'result': {'result': v}} 回包。"""
        r = self.app.evaluate(expr, args=args, sync=True)
        if isinstance(r, dict) and isinstance(r.get("result"), dict):
            return r["result"].get("result")
        return r

    def clear_req_log(self):
        """清空请求流水（用例执行前调用，避免上一条残留干扰计数）。"""
        self._eval(
            "function(){ var a=getApp(); if(a&&a.globalData) a.globalData.reqLog=[]; }"
        )

    def req_count(self, path):
        """统计 path 子串命中的请求次数（含成功/失败回调均已入流水）。"""
        return self._eval(
            "function(p){ var l=(getApp()&&getApp().globalData&&getApp().globalData.reqLog)||[];"
            " return l.filter(function(x){ return x.path && x.path.indexOf(p)>=0; }).length; }",
            args=[path],
        ) or 0

    def call_page_method(self, name):
        """在栈顶页实例上调用一个页面方法。

        用于无法用点击驱动的码路径（如原生 actionSheet 的分支选择）：模拟器里
        minium 点不到原生弹窗项，但可直接驱动对应的页面方法，复现同一条逻辑。
        不涉及定位器（非 selector），符合 hard-limits 分层。
        """
        return self._eval(
            "function(n){ var p=getCurrentPages().pop(); if(p && p[n]) p[n](); return 1; }",
            args=[name],
        )
