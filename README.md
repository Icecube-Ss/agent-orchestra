<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.fr.md">Français</a></p>

<h1 align="center"><img src="docs/intro.png" alt="Agent Orchestra V0.4 跨平台试用版。用一张卡片安排项目主导、实际执行和独立复核。" width="100%"></h1>

**Agent Orchestra** 是一个本机运行的多模型协作工具。把常用分工存成卡片，发任务时再选。改错字可以只用 Codex，改代码可以让 Codex 主导并执行，再请 ZCode 独立复核。

[安装指南](docs/install.md) · [客户端接入](docs/hosts.md) · [功能图集](docs/gallery.md) · [宿主兼容性](#宿主兼容性) · [测试记录](docs/verification.md) · [参与贡献](CONTRIBUTING.md) · [非商业许可](#商用与许可)

> [!TIP]
> **如何打开设置？** 安装对应的客户端入口后，在支持本地命令的对话里单独发送
>
> ```text
> 打开协作卡片设置
> ```
>
> Codex 可以在内置浏览器打开。其他客户端见[接入指南](docs/hosts.md)。也可在新终端运行 `agent-orchestra settings`。
>
> 打开设置时，本机服务自动启动。页面保持连接就能一直使用，关闭最后一页约两分钟后服务退出。下次请从上述入口重新打开。

**V0.4.1 试用版** · [主分支三系统测试](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) · [哪些客户端能自动弹卡？](#宿主兼容性)

## 设计初衷

如果平时在 Codex 写代码，也在 Antigravity 或 ZCode 使用订阅，可以把常用分工存成卡片。任务开始时选一张，按需要安排其他模型执行或复核。

- **官方渠道优先。** 订阅复用厂商客户端已有的登录会话，Codex 走 ChatGPT，Antigravity 走 `agy`，Claude Code 走 Claude.ai，ZCode 走已登录客户端。凭据由官方客户端和系统凭据库保管，本项目只存引用。
- **调用渠道可控。** 订阅调用剥离可能改写地址与凭据的环境变量，Codex 另加 `--ignore-user-config`，任务不会被转往中转地址。订阅与 API Key 互斥，订阅失败不改用付费密钥。只有明确额度不足时，Antigravity 才按已配置的跨额度组备选切换一次。
- **各角色独立分工。** 一张卡片安排主导、执行和独立复核。主导先决策，执行再产出，复核方各自查看同一版产物，意见彼此不可见，也不兼任前两者。

接入范围可以继续扩展。[官方 API 目录和自定义服务](docs/install.md#管理外部服务)在设置页自助添加。新的订阅型客户端需要一个本机适配器，欢迎按[贡献指南](CONTRIBUTING.md)提交。各厂商真实账号与套餐尚未逐一验证，进度见[测试记录](docs/verification.md)。

### 三家外部服务实测

本机记录中，Antigravity 成功调用 2 次，ZCode 成功调用 1 次。阿里云百炼仅验证了连接，未验证完整任务。**套餐额度由我在各服务商后台手动核对。Agent Orchestra 不读取套餐余额。**。

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/service-check-zh-mobile.png">
    <img src="docs/service-check-zh.png" width="100%" alt="本机调用成功记录与手动核对的服务商额度。Antigravity 成功 2 次，ZCode 成功 1 次，百炼仅通过连接测试。">
  </picture>
</p>

## 快速开始

准备 **Python 3.10+** 和 pip，下载 [main 分支 ZIP](https://github.com/Icecube-Ss/agent-orchestra/archive/refs/heads/main.zip) 并完整解压。安装前请查看[安装脚本](install.py)和[将写入的会话规则](runtime/instructions.md)。

| 系统 | 如何安装 | API 密钥存储 |
| --- | --- | --- |
| Windows | 双击 [install.cmd](install.cmd)。可选创建桌面快捷方式，安装结束时输入 `y` 可立即打开设置。 | Windows 凭据管理器 |
| macOS | 按[安装步骤](docs/install.md#macos-与-linux-安装)创建虚拟环境，安装 `keyring` 并运行 `install.py` | 钥匙串 |
| Linux | 使用[相同的命令](docs/install.md#macos-与-linux-安装)，保存密钥需解锁桌面密钥环 | Secret Service |

**上表为 Codex 默认入口。** 其他客户端请直接使用[专用安装命令](docs/hosts.md#从哪里开始)，例如 `python -X utf8 install.py --host zcode`。安装其他客户端会保留原有 Codex 会话规则。

默认安装会备份并更新用户级 `~/.codex/AGENTS.md`。首次安装只用终端或 MCP 时，可加 `--standalone` 跳过写入。安装器不会自动登录或启用外部服务。

**想先体验？** 下载 [V0.4 离线预演](docs/OrchestraLab-20261222-Codex-V0.4.html) 后用浏览器打开。无需密钥，能模拟选卡、服务不可用和超时，不会发送任务或写入本机设置。

## 配置第一张协作卡片

1. 在「服务与接入」选择 ZCode，完成客户端登录，检测通过后点「启用服务」。也可以[添加其他官方服务或自定义 API](docs/install.md#管理外部服务)。
2. 在「卡片选项」点「新增选项」，项目主导和实际执行都选 Codex，独立复核勾选 ZCode，再为卡片取名。在「调用预览」核对模型，点「选项预览」检查弹卡顺序，最后点顶部的「一键整体保存」。
3. 回到允许弹卡的 Codex 会话，发送一条新任务，选择刚保存的卡片。**只有一个可用选项时不会弹卡。**

[![分工示例。Codex 沿用当前会话的模型，ZCode 按默认模型独立复核，预览阶段不会发起请求。](docs/posters/01-cover.png)](docs/gallery.md)

只改卡片时，点编辑区的「保存选项」，弹卡范围的改动会保留为草稿。勾选卡片右侧的复选框可[批量删除](docs/gallery.md#批量删除选项)。确认前可以逐一核对名称，第一项始终保留。列表上方会显示选项数量和[剩余保存容量](docs/install.md#预览与保存)。

接入前，[服务列表](docs/service-sign-in.png)只显示「未配置」。配置后，列表会显示登录方式和「未启用」或「已启用」。OpenAI 详情会区分当前会话与独立调用。ZCode 的 BigModel（中国大陆）与 Z.AI（国际）共用一个入口。误删了内置服务，可点「恢复默认」补回缺少的入口，已有配置和卡片保持不变。

同一服务的订阅与 API Key 只能启用一个。在目标页点「切换到…」并保存，即可切换渠道并保留卡片分工。**直接停用服务会删除关联卡片**。只想暂时隐藏一个组合时，请用「停用选项」。

[选项预览](docs/option-preview.png) · [保存范围](docs/install.md#预览与保存) · [核对密钥和存储位置](docs/install.md#密钥与存储位置) · [设置弹卡时机与范围](docs/gallery.md#时机与范围) · [查看完整设置页](docs/orchestra-settings.png)

## 配置主备模型

1. 在「服务与接入」选 **Antigravity**，从不同额度组选择[主备模型](docs/gallery.md#模型与额度)，点「一键整体保存」或「保存 Antigravity 设置」。确认「已保存」一行的默认模型正确。
2. 在协作卡片的「独立复核」中勾选 Antigravity，将「复核模型策略」设为「智能切换」。

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/model-fallback-mobile.png">
    <img src="docs/model-fallback.png" width="100%" alt="Antigravity 设置页与同一张协作卡的两次调用预览。默认由 Claude Opus 5.5 复核，勾选模拟额度用尽后，预览改为 Gemini Carbon，仅重试一次。">
  </picture>
</p>

在[调用预览](docs/gallery.md#预演额度不足)中勾选「模拟默认模型额度用尽」，复核模型就会从 **Claude Opus 5.5** 变为 **Gemini Carbon**。预览不会发送请求。确认后点「保存选项」。

Antigravity 只有在明确收到额度不足的提示时才用备选模型**重试一次**，下次任务仍优先使用默认模型。

百炼和 Ark 可为不同角色固定选择默认或备选模型。切换后自动生成的卡片名称跟着模型变化，「选项预览」下方只列服务商。「调用预览」左边也只列服务，右边显示完整型号与思考强度。[对照切换前后的名称](docs/gallery.md#按模型策略显示名称)

### 按任务选择执行模型

在「服务与接入」选择百炼、Ark 或 Antigravity，设置主备模型，勾选**智能调用**并保存。让 Codex 主导、Ark 执行时，卡片只显示「Ark」。主导方判断任务类型后，工具按本机评分从主备中选一款执行。主备缺少可比评分时，由你指定本轮型号。

[查看选型预演](docs/gallery.md#智能调用) · [评分和调用规则](docs/install.md#智能调用)

## 宿主兼容性

**宿主是你输入任务的客户端。** 不同客户端共用卡片和设置，提问方式由客户端决定。把 ZCode 设为复核服务，和在 ZCode 里发起任务，是两种不同操作。[按客户端安装、停用或卸载](docs/hosts.md)

| 在哪里发任务 | 如何选卡 | 这次验证了什么 |
| --- | --- | --- |
| Codex | 会话规则请求对话内弹卡 | 首条、后续、排队、插话和范围规则 |
| Antigravity | 插件在对话里提问，也可网页先选 | 宿主名称、模拟提交、SDK 单选与取消、设置命令 |
| ZCode | 提交钩子请求单选，可改网页先选 | 钩子执行、同名外部 CLI 的区分 |
| WorkBuddy | 通过钩子或插件请求单选 | 命令、配置合并、插件清单校验 |
| Qoder | 提交时请求单选，可改网页先选 | 两种配置目录、执行和移除 |
| TRAE | 全局钩子请求单选，可改网页先选 | 两种配置目录、重装和保留原配置 |
| DSH | 插件在本轮第一步请求单选 | 官方提问服务、Web 配置插件装卸 |
| 千问 Go | 技能手动选卡，企业版可接钩子 | 技能包、本机 HTTP 授权与事件处理 |
| 豆包 | 无本机工具时用终端手动选卡 | 手动入口，普通聊天的自动弹卡未验证 |
| 豆包办公 | 有本机权限时用技能手动选卡 | 技能包、插件包结构和本机设置页 |

**希望先选卡，再让模型收到任务？** Antigravity 安装时使用 `--antigravity web`。ZCode、WorkBuddy、Qoder、TRAE 的用户级钩子可加 `--picker web`。需要客户端同步等待钩子。对话内提问的先后顺序取决于客户端。只有一个可用选项时不会弹卡。

**Codex 长任务**　默认情况下，同一条人工请求最多询问一次。工具调用和上下文压缩不会重复弹卡。新请求按[弹卡时机与范围](docs/install.md#第一次打开)重新判断。

**通用入口**　终端可运行 `agent-orchestra choose` 或 `agent-orchestra web` 手动选卡。`agent-orchestra run` 每次确认一个步骤。其他客户端可用 [MCP 菜单和表单确认](docs/install.md#终端网页和其他宿主)。

### 当前测试情况

[主分支自动化测试](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain)覆盖 Windows、macOS 15 Intel、Ubuntu 与 Python 3.10、3.13 的六种组合。每组都运行安装与重装测试、74 项单元测试和离线打包。用模拟复核请求检查了上表 10 种客户端的 12 个 MCP 入口。Python 3.13 增测 Antigravity SDK 和 DSH 提问接口。Ubuntu 的 3.13 任务还验证了浏览器交互和 DSH 插件包。

测试使用构造的消息和本机模拟服务。**没有逐个登录厂商桌面客户端，也没有发起真实计费调用。** Antigravity 的无界面 SDK 在外发确认时取消，模拟复核服务收到 0 次请求。另用明确批准的测试客户端验证单次发送。[测试证据与复现步骤](docs/verification.md)

## 外部服务用量

右上角的「用量概览」**只展示外部服务调用量**。热力图下方默认显示本机今天的日期和用量。鼠标悬停可查看其他日期，移出热力图后回到今天。选择「今天」查看当天的调用次数和模型占比，选择「近 7 天」或「近 30 天」查看用量趋势和模型占比。切换周期不影响年度汇总。

波浪图的纵轴表示外部服务每天返回的 Token 总数。曲线经过每天的实际数值。悬停、轻触或用左右方向键查看某天的数值。橙色虚线表示当天有调用记录，但没有返回用量。图中使用示例数据。

<picture>
  <source media="(max-width: 600px)" srcset="docs/analytics-mobile.png">
  <img src="docs/analytics.png" width="100%" alt="全部外部服务年度热力图、近 30 天每日用量和各模型占比。已报告和未返回用量的调用分别计数。">
</picture>

[近 7 天 · 含按日明细](docs/orchestra-usage.png) · [近 30 天](docs/analytics.png) · [手机预览](docs/orchestra-usage-mobile.png)

**用量何时更新？** 请求发出后先显示「进行中」，收到结果后才计入总调用。页面在前台时默认每 10 秒检查一次，也可以手动刷新。展开「查看按日明细」，可分别核对服务商和模型，例如 `Ark / deepseek-v4-1-flash-261214`。

**为什么显示「暂无记录」？** 首次安装或只使用当前会话时可能没有记录。未报告 Token 的请求仍计入调用次数，单列为「未返回用量」。不会自动导入历史对话或服务商账单。宿主对话、账户余额和完整账单以服务商为准。[统计范围与清理方法](docs/install.md#本机统计)

## 隐私与帮助

- 外部角色会收到执行该步骤所需的内容，可能产生费用。连接测试也可能计费。调用失败不会自动转到另一计费渠道。
- 订阅登录由厂商客户端管理。请勿分享本机设置链接、密钥、原始配置或用量数据库。详见[数据与权限](docs/install.md#数据与权限)。
- [首次使用排查](docs/install.md#第一次打开) · [迁移与回滚](docs/install.md#迁移与回滚) · [停用与卸载](docs/install.md#停用与卸载) · [跨平台设计](docs/portable-design.md)
- 由 [Icecube-Ss](https://github.com/Icecube-Ss) 维护。普通问题请提交 [Issue](https://github.com/Icecube-Ss/agent-orchestra/issues)，代码和文档改动请按[贡献指南](CONTRIBUTING.md)提交 Pull Request。敏感问题请[私下报告](SECURITY.md)。

## 商用与许可

本项目公开源码，采用 [Agent Orchestra 非商业使用许可协议 1.0](LICENSE)。允许按协议用于个人学习、非商业教学、研究和社区交流。分发时须保留版权声明和许可全文，并注明修改。

**商用须事先取得作者书面许可。** 企业内部业务使用、商业产品集成、收费服务和客户交付请联系 [johnicessss@gmail.com](mailto:johnicessss@gmail.com)，说明使用主体、版本、用途和范围。
