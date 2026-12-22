# Agent Orchestra · 多模型协作中心

用一张卡片安排 AI 的主导、执行和复核分工，在发出任务前预演模型选择与额度不足时的处理方式。

[快速开始](#快速开始) · [功能图集](docs/gallery.md) · [架构设计](docs/architecture.md) · [参与贡献](CONTRIBUTING.md) · [商用联系](#商用与许可)

> **商用须事先取得作者书面许可。** [申请授权](mailto:ice980906@hotmail.com) · [查看许可条款](LICENSE)

![协作示例：Codex 主导，ZCode 执行，Antigravity 独立复核](docs/intro.png)

> **V0.2 · 离线交互原型**

> 无需账号或 API Key。演示使用模拟数据，不调用真实模型，不修改本机配置。刷新页面后，所有改动都会重置。

## 快速开始

1. 打开 [单文件 HTML](docs/AgentOrchestra-20261222-Codex-V0.2.html)，点击 **Download raw file** 下载。
2. 用浏览器打开下载的文件。在「协作设置」里选择项目主导、实际执行和独立复核方。
3. 在「本轮预演」里选择 **Antigravity 主模型额度不足**，观察智能切换和固定默认模型的区别。

如果只想看界面，可直接查看[协作设置截图](docs/preview.png)和[用量统计截图](docs/usage-tab.png)。

## 可以试什么

| 场景 | 试一试 | 预期结果 |
| --- | --- | --- |
| 分工冲突 | 让复核方同时负责执行 | 取消冲突的复核人，提示重新选择 |
| 渠道切换 | 将 ZCode 从订阅切到 API Key | 分工名称不变，出现计费提醒 |
| 额度用尽 | 模拟 ZCode 订阅额度不足 | 停止对应流程，不自动改用 API Key |
| 弹卡范围 | 全局关闭，单个会话允许 | 空闲后续消息按会话设置预演，自动化仍跳过 |

## 用量统计

切换到右上角的「用量统计」，先用年度热力图查看活跃日期，再按近 7 天或 30 天比较所有服务的 Token 用量。点击页底的「查看单次协作示例」，可分别查看执行报告和复核意见。

![全部服务用量示例：年度活跃热力图、近七天趋势和四个服务的 Token 用量](docs/analytics.png)

## 版本范围

仓库提供离线演示、[架构与验收方案](docs/architecture.md)和[交互测试](tests/preview.py)。[图集](docs/gallery.md)还展示了本机编辑器的设计和保存流程。本仓库暂不提供插件安装、真实授权、配置持久化或账单采集。

## 参与贡献

欢迎通过 [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues) 反馈问题或建议。提交改动前请阅读[贡献指南](CONTRIBUTING.md)，了解本地测试方法和截图脱敏要求。

## 商用与许可

本版本采用 [Agent Orchestra 非商业使用许可协议 1.0](LICENSE)。个人学习、非商业教学、研究和社区交流可按协议免费使用、修改和分享。分发时请保留版权声明和许可全文，并注明修改。

**商用请联系 [ice980906@hotmail.com](mailto:ice980906@hotmail.com)，取得书面授权后再使用。** 企业内部业务使用、商业产品集成、收费服务和客户交付均须授权，即使没有单独收取软件费用。申请时请说明使用主体、版本、用途和范围。

本项目公开提供源码，商业使用受限。新条款自引入本协议的提交起适用，不追溯以前按 MIT 发布的版本。此前版本的许可见 [58049af 的 LICENSE](https://github.com/Icecube-Ss/agent-orchestra/blob/58049af8184bf0cc22103c2855304b1faa276309/LICENSE)。
