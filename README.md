<h1 align="center"><img src="docs/intro.png" alt="Agent Orchestra V0.4 跨平台试用版。用一张卡片安排项目主导、实际执行和独立复核。" width="100%"></h1>

**Agent Orchestra** 是一个本机运行的多模型协作工具。把常用分工存成卡片，发任务时再选。改错字可以只用 Codex，改代码可以让 Codex 主导并执行，再请 ZCode 独立复核。

[安装指南](docs/install.md) · [功能图集](docs/gallery.md) · [宿主兼容性](#宿主兼容性) · [测试记录](docs/verification.md) · [参与贡献](CONTRIBUTING.md) · [非商业许可](#商用与许可)

> [!TIP]
> **已安装并启用 Codex 会话规则？** 在支持本地命令和内置浏览器的 Codex 新会话里发送
>
> ```text
> 打开协作设置
> ```
>
> 也可以在新终端执行 `agent-orchestra settings`。桌面快捷方式可选。

## 设计初衷

出发点是一个具体问题：手上的 Agent 越来越多，能不能以官方途径把它们组织起来协同办公，并把 Antigravity 等已有订阅一并使用，而不是为每个角色再买一份额度。三条设想决定了现在的实现。

- **官方渠道优先。** 订阅复用厂商客户端已有的登录会话，Codex 走 ChatGPT，Antigravity 走 `agy`，Claude Code 走 Claude.ai，ZCode 走已登录客户端。凭据由官方客户端和系统凭据库保管，本项目只存引用。
- **不随便跳节点。** 订阅调用剥离可能改写地址与凭据的环境变量，Codex 另加 `--ignore-user-config`，任务不会被转往中转地址。订阅与 API Key 互斥，订阅失败不改用付费密钥。只有明确额度不足时，Antigravity 才按已配置的跨额度组备选切换一次。
- **协同而非叠加。** 一张卡片安排主导、执行和独立复核。主导先决策，执行再产出，复核方各自查看同一版产物，意见彼此不可见，也不兼任前两者。

接入范围可以继续扩展。[官方 API 目录和自定义服务](docs/install.md#管理外部服务)在设置页自助添加；新的订阅型客户端需要一个本机适配器，欢迎按[贡献指南](CONTRIBUTING.md)提交。各厂商真实账号与套餐尚未逐一验证，进度见[测试记录](docs/verification.md)。

## 快速开始

准备 **Python 3.10+** 和 pip，下载 [main 分支 ZIP](https://github.com/Icecube-Ss/agent-orchestra/archive/refs/heads/main.zip) 并完整解压。安装前请查看[安装脚本](install.py)和[将写入的会话规则](runtime/instructions.md)。

| 系统 | 如何安装 | API 密钥存储 |
| --- | --- | --- |
| Windows | 双击 [install.cmd](install.cmd)，按提示操作 | Windows 凭据管理器 |
| macOS | 按[安装步骤](docs/install.md#macos-与-linux-安装)创建虚拟环境，安装 `keyring` 并运行 `install.py` | 钥匙串 |
| Linux | 使用[相同的命令](docs/install.md#macos-与-linux-安装)，保存密钥需解锁桌面密钥环 | Secret Service |

默认安装会备份并更新用户级 `~/.codex/AGENTS.md`。首次安装只用终端或 MCP 时，可加 `--standalone` 跳过写入。安装器不会自动登录或启用外部服务。

**想先体验？** 下载 [V0.4 离线预演](docs/OrchestraLab-20261222-Codex-V0.4.html) 后用浏览器打开。无需密钥，能模拟选卡、服务不可用和超时，不会发送任务或写入本机设置。

## 配置第一张协作卡片

1. 在「服务与接入」选择 ZCode，完成客户端登录，检测通过后点「启用服务」。也可以[添加其他官方服务或自定义 API](docs/install.md#管理外部服务)。
2. 在「卡片选项」点「新增选项」，项目主导和实际执行都选 Codex，独立复核勾选 ZCode，再为卡片取名。核对「调用预览」中的模型与渠道，再点「保存更改」。
3. 回到允许弹卡的 Codex 会话，发送一条新任务，选择刚保存的卡片。**只有一个可用选项时不会弹卡。**

[![分工示例。Codex 沿用当前会话的模型，ZCode 按默认模型独立复核，预览阶段不会发起请求。](docs/posters/01-cover.png)](docs/gallery.md)

同一服务的订阅与 API Key 只能启用一个。要切换渠道，在目标页点「启用服务」并保存，卡片分工会保留。**直接停用服务会删除关联卡片**。只想暂时隐藏一个组合时，请用「停用选项」。

[设置弹卡时机与范围](docs/gallery.md#时机与范围) · [查看完整设置页](docs/orchestra-settings.png)

## 配置主备模型

1. 在「服务与接入」选 **Antigravity**，从不同额度组选择[主备模型](docs/gallery.md#模型与额度)，点「保存 Antigravity 设置」。
2. 在协作卡片的「独立复核」中勾选 Antigravity，将「复核模型策略」设为「智能切换」。

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/model-fallback-mobile.png">
    <img src="docs/model-fallback.png" width="100%" alt="Antigravity 设置页与同一张协作卡的两次调用预览。默认由 Claude Opus 5.5 复核，勾选模拟额度用尽后，预览改为 Gemini Carbon，仅重试一次。">
  </picture>
</p>

在[调用预览](docs/gallery.md#预演额度不足)中勾选「模拟默认模型额度用尽」，复核模型就会从 **Claude Opus 5.5** 变为 **Gemini Carbon**。预览不会发送请求。确认后点「保存更改」。

实际调用时，只有服务明确提示额度不足，才会用备选模型**重试一次**。下次仍先用默认模型。

## 宿主兼容性

三个系统都有本机安装入口。能否在对话中自动弹卡，取决于宿主提供的消息事件和交互能力。

| 使用入口 | 可以做什么 | 使用条件 |
| --- | --- | --- |
| Codex 会话 | 按工作区、会话和消息时机询问分工 | 需加载会话规则并支持本地事件和交互卡片 |
| 终端或本机网页 | `choose` 或 `web` 手动选卡，返回分工 | 选卡本身不发送任务 |
| 终端单步执行 | `run` 选择一个步骤，检查文本后输入 `SEND` | 一次只确认这一步 |
| Antigravity 等 MCP 宿主 | `orchestra_menu` 读取卡片，`orchestra_step` 请求单步执行 | 需支持 stdio 和表单确认才能发送外部请求 |

**Antigravity 验证进度**　Windows 和 Linux 的 SDK 模拟均能读取卡片。无界面测试中的确认请求被取消，未向复核方发送内容。已登录 IDE 的原生弹窗和真实账号调用仍待验证。[查看对比结果](docs/verification.md) · [配置 MCP](docs/install.md#终端网页和其他宿主)

## 全部服务用量

在设置页右上角打开「用量统计」。热力图按年显示每天的 Token 用量，趋势和模型占比可切换近 7 天或 30 天。图中使用示例数据。

[![全部服务年度热力图、近 30 天每日用量和各模型占比。已报告和未返回用量的调用分别计数。](docs/analytics.png)](docs/orchestra-usage.png)

统计只覆盖本机适配器记录的调用。未返回的 Token 不计入合计，宿主聊天用量、完整账单和套餐余额请到对应平台查看。[统计范围与清理方法](docs/install.md#本机统计)

## 隐私与帮助

- 外部角色会收到执行该步骤所需的内容，可能产生费用。连接测试也可能计费。调用失败不会自动转到另一计费渠道。
- 订阅登录由厂商客户端管理。请勿分享本机设置链接、密钥、原始配置或用量数据库。详见[数据与权限](docs/install.md#数据与权限)。
- [首次使用排查](docs/install.md#第一次打开) · [迁移与回滚](docs/install.md#迁移与回滚) · [停用与卸载](docs/install.md#停用与卸载) · [跨平台设计](docs/portable-design.md)
- 由 [Icecube-Ss](https://github.com/Icecube-Ss) 维护。普通问题请提交 [Issue](https://github.com/Icecube-Ss/agent-orchestra/issues)，代码和文档改动请按[贡献指南](CONTRIBUTING.md)提交 Pull Request。敏感问题请[私下报告](SECURITY.md)。

## 商用与许可

本项目公开源码，采用 [Agent Orchestra 非商业使用许可协议 1.0](LICENSE)。允许按协议用于个人学习、非商业教学、研究和社区交流。分发时须保留版权声明和许可全文，并注明修改。

**商用须事先取得作者书面许可。** 企业内部业务使用、商业产品集成、收费服务和客户交付请联系 [johnicessss@gmail.com](mailto:johnicessss@gmail.com)，说明使用主体、版本、用途和范围。
