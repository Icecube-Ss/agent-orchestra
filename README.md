# Agent Orchestra · 多模型协作中心

**V0.4 本机试用版** 支持 Windows、macOS 和 Linux。保存常用分工，按任务选择协作卡片，在同一页查看各服务报告的用量。

[安装指南](docs/install.md) · [其他宿主与 MCP](docs/install.md#终端网页和其他宿主) · [迁移与回滚](docs/install.md#迁移与回滚) · [自动化测试](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml)

> [!IMPORTANT]
> **安装 V0.4 并启用 Codex 会话规则后，在 Codex 新会话中发送下面这句话，即可在内置浏览器打开配置页。**
>
> ## 打开协作设置
>
> [查看安装步骤](docs/install.md) · 无需创建桌面快捷方式。V0.2 离线演示不支持此入口。

用一张卡片安排 AI 的主导、执行和复核分工，在发出任务前预演模型选择与额度不足时的处理方式。

[快速开始](#快速开始) · [功能图集](docs/gallery.md) · [架构设计](docs/architecture.md) · [参与贡献](CONTRIBUTING.md) · [商用联系](#商用与许可)

> **商用须事先取得作者书面许可。** [申请授权](mailto:ice980906@hotmail.com) · [查看许可条款](LICENSE)

![协作示例：Codex 主导，ZCode 执行，Antigravity 独立复核](docs/intro.png)

## 快速开始

### 三系统安装

1. 准备 Python 3.10 或更新版本。从仓库 **Code → Download ZIP** 下载并解压到普通目录。
2. 阅读 [安装说明](docs/install.md)。Windows 双击根目录的 **install.cmd**。根据提示选择是否创建桌面快捷方式。macOS 和 Linux 按[安装指南](docs/install.md#macos-与-linux-安装)创建虚拟环境并用该环境的 Python 运行 `install.py`。
3. 在支持本地命令的 Codex **新会话**输入「打开协作设置」。也可在新终端执行 `agent-orchestra settings`，或双击桌面的 Agent Orchestra。
4. 在「服务与接入」配置并启用一个服务，在「卡片选项」新增或补齐分工，然后点「保存更改」。新用户默认只有 Codex，一项时不会弹卡。
5. 回到 Codex 发起普通任务。支持交互卡片的会话会按配置询问本轮分工。只有选中含外部角色的方案才会向该服务发送必要任务内容，可能计费。

自动弹卡依赖 Codex 的本地会话事件和交互能力。其他宿主可手动使用终端、一次性网页或 MCP。未上架插件市场。三系统测试使用隔离目录与模拟服务，不能替代每个桌面客户端及真实账号的验证。

[跨平台分工预演](docs/OrchestraLab-20261222-Codex-V0.4.html) · [技术设计与验收边界](docs/portable-design.md)

### 只体验界面 · V0.2 离线交互原型

> 无需账号或 API Key。演示使用模拟数据，不调用真实模型，不修改本机配置。刷新页面后，所有改动都会重置。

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

切换到右上角的「用量统计」，先用年度热力图查看活跃日期，再按近 7 天或 30 天比较所有服务的 Token 用量。本机版统计适配器收到的 Token，未上报的请求单独计数。下图来自独立演示，示例数字仅用于展示。

![全部服务用量示例：年度活跃热力图、近七天趋势和四个服务的 Token 用量](docs/analytics.png)

## 版本范围

仓库提供离线演示、[架构与验收方案](docs/architecture.md)和[交互测试](tests/preview.py)。[图集](docs/gallery.md)还展示了本机编辑器的设计和保存流程。本机版支持保存分工与调用已配置的渠道。演示 HTML 和本机版相互独立。

## 参与贡献

欢迎通过 [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues) 反馈问题或建议。提交改动前请阅读[贡献指南](CONTRIBUTING.md)，了解本地测试方法和截图脱敏要求。

## 商用与许可

本版本采用 [Agent Orchestra 非商业使用许可协议 1.0](LICENSE)。个人学习、非商业教学、研究和社区交流可按协议免费使用、修改和分享。分发时请保留版权声明和许可全文，并注明修改。

**商用请联系 [ice980906@hotmail.com](mailto:ice980906@hotmail.com)，取得书面授权后再使用。** 企业内部业务使用、商业产品集成、收费服务和客户交付均须授权，即使没有单独收取软件费用。申请时请说明使用主体、版本、用途和范围。

本项目公开提供源码，商业使用受限。
