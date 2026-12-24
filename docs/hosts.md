# 在不同客户端使用协作卡片

[返回首页](../README.md) · [安装依赖](install.md) · [已验证范围](verification.md)

**宿主是你正在输入任务的客户端。** 例如在 ZCode 中选「ZCode 主导并执行，Antigravity 独立复核」，第一项始终指当前 ZCode 对话。单独调用的同名订阅显示为「ZCode CLI」。每个客户端使用同一套卡片、服务接入、主备模型策略和用量记录。安装宿主不会替你登录、开通或启用外部服务。

## 从哪里开始

在完整解压的源码目录中使用安装时的 Python 3.10+。macOS 和 Linux 请先按[系统说明](install.md#macos-与-linux-安装)准备虚拟环境和 PATH。只装其他客户端时，可以直接选下表对应命令。每次安装一个客户端，重启该客户端，按其提示确认是否信任钩子。除 Codex 默认安装外，这些命令均保留原有 Codex 会话规则。

| 客户端 | 安装命令 | 安装后还需做什么 |
| --- | --- | --- |
| Codex | `python -X utf8 install.py` | 在支持本地命令的客户端新开会话，通过设置页或本机链接选卡 |
| Antigravity | `python -X utf8 install.py --antigravity` | 启用本地插件、钩子与 cards 工具。交互式 CLI 用 `agent-orchestra agy` |
| ZCode | `python -X utf8 install.py --host zcode` | 在 Hooks 中确认已加载 UserPromptSubmit |
| WorkBuddy | `python -X utf8 install.py --host workbuddy` | 检查工作台是否加载用户级钩子。仅支持插件的版本见下文 |
| Qoder | `python -X utf8 install.py --host qoder` | 使用 `.qoder-cn` 用户目录时改用 `--host qoder-cn` |
| TRAE | `python -X utf8 install.py --host trae-cn` | 按客户端显示的全局 Hook 文件路径选择。使用 `.trae` 时改用 `--host trae` |
| DSH | `python -X utf8 install.py --host dsh` | 将生成的本地插件装入 desktop 配置，见下文 |
| 千问 Go | `python -X utf8 install.py --host qwen-go` | 导入技能。企业版有条件使用本机 HTTP 钩子 |
| 豆包 | `python -X utf8 install.py --host doubao` | 按客户端能力导入技能或插件，也可用本机终端 |
| 豆包办公 | `python -X utf8 install.py --host doubao-office` | 在支持本地任务的工作区导入技能或插件 |

打开新对话，单独发送 **打开协作卡片设置** 或 `Open collaboration card settings`。两种命令都直接进入设置，英文不区分大小写。Codex 可在内置浏览器展示设置，其他接入通过本机浏览器打开同一页面。普通消息只有在弹卡范围允许、相应时机已勾选、至少有两张可选卡片且名称可区分时才会触发选择。只装技能的客户端需明确要求「选择协作卡片」。若宿主不能运行本机命令，直接在本机终端操作，例如 `agent-orchestra client doubao-office settings` 或 `agent-orchestra client doubao-office card`。终端命令不会接管另一个应用的对话。

## 选卡时机和外发确认

- **Codex 限时选择**。已打开的设置页直接显示协作卡。没有开着设置页时，可点击会话中的本机链接。核对短编号，在发卡后 60 秒内确认。两个入口同时到期，卡片自动收起。详见[超时与分工](install.md#codex-协作卡超时后会怎样)。
- **对话内选择**。提交钩子给当前轮提供菜单入口和提问指引。何时出现原生问题由客户端决定，可能先显示工具调用或一段回复。若无单选工具，支持本机命令的提交钩子可请求网页选卡。
- **模型收到任务前先选卡**。Antigravity 使用 `python -X utf8 install.py --antigravity web`。ZCode、WorkBuddy、Qoder 和 TRAE 在安装命令后加 `--picker web`。此模式需要宿主同步等待钩子，并允许启动浏览器。网页等待 60 秒，未选择时留在当前会话。切回默认模式只需重新运行原安装命令。
- **外部步骤单独确认**。检查收件服务、角色、模型策略和完整待发文本。拒绝、超时、配置发生变化或无法确认时不发送。MCP 表单需要宿主支持。选卡和安装本身都不授权调用外部服务。
- **会话范围**。其他客户端只展示由当前启动入口提供的目录和会话，避免混入 Codex 的历史会话。单个会话覆盖工作区，工作区覆盖全局。规则共用，排队和插话开关保留给 Codex。未提供首条标记的提交事件以本机首次见到的会话为准。临时会话索引最长保留七天，轮次一小时失效，新提交会替换旧轮次。
- **人工输入边界**。已标记的后台、自动续写、子任务、重复事件会跳过。部分客户端未提供消息 ID 或完整来源，不能保证分辨未标记的自动任务。批处理、远程和无人值守环境请关闭这些钩子，尤其是网页模式。

## 各客户端的安装位置

### Antigravity

插件目录为 `~/.gemini/config/plugins/agent-orchestra/`。插件使用 [SessionStart、PreInvocation 和 Stop](https://antigravity.google/docs/hooks/)。需要提供根会话标识的版本，按官方说明为 App 2.38.0+ 或 CLI 1.5.22+。仅对本机根会话处理输入。不会读取 transcript 内容。CLI 的打印模式不会被视为交互会话。`agent-orchestra agy` 仅在交互终端启动独立的 `agy --no-server`。MCP 单独接入只能提供菜单和分步确认，无法代替消息事件。

### ZCode、WorkBuddy、Qoder、TRAE

| 客户端 | 用户级文件 | 写入内容 |
| --- | --- | --- |
| [ZCode](https://zcode.z.ai/en/docs/hooks) | `~/.zcode/cli/config.json` | 在 `hooks.events.UserPromptSubmit` 加入进程处理器 |
| [WorkBuddy](https://www.codebuddy.cn/docs/cli/plugins-reference) | `~/.workbuddy/settings.json` | 本机命令。版本不读取此文件时改走插件或手动技能 |
| [Qoder](https://docs.qoder.com/zh/qoder/hooks) | `~/.qoder/settings.json` 或 `~/.qoder-cn/settings.json` | 用户提交指令时运行本机命令 |
| [TRAE](https://docs.trae.cn/ide_hook-configuration-reference) | `~/.trae-cn/hooks.json` 或 `~/.trae/hooks.json` | 使用客户端的全局文件，项目内的 `.trae/hooks.json` 不会改动 |

首次修改已有设置前会在同目录备份。只接受格式明确的 JSON。原有钩子、其他设置和已禁用的总开关均受保护。发现冲突时先检查客户端设置，避免多份程序对同一条消息提问。

其他接入产物在 `~/.codex/agent-orchestra/hosts/<客户端标识>/` 下。WorkBuddy 如果走插件导入，先用 `python -X utf8 install.py --remove-hook workbuddy` 移除用户级处理器，再按客户端要求导入或解压 `agent-orchestra-workbuddy.zip`。不要同时安装两份钩子。支持本机 stdio 的客户端还可按 `mcp.local.json` 登记工具，此文件只适合本机。

### DSH

安装器生成 `~/.codex/agent-orchestra/hosts/dsh/agent-orchestra-dsh.tgz`。在提供「添加插件」且支持本地包的 DSH 设置页，选择这个文件的绝对路径。桌面版请使用客户端支持的插件管理入口。若版本不支持本地包，可以先用 `agent-orchestra client dsh settings` 和 `agent-orchestra client dsh card`。

[DSH 的命令行](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/reference/README.md)按配置隔离插件。本次使用的 0.3.0-rc.4 拒绝从普通 CLI 操作 Electron 专用的 desktop 配置。下列命令只适用于 **Web 配置**，需先安装配套的 DSH CLI 和 pnpm。使用本地压缩包可以避免部分 Windows 环境创建目录链接失败。

```sh
dsh plugin --profile web add "$HOME/.codex/agent-orchestra/hosts/dsh/agent-orchestra-dsh.tgz"
dsh plugin --profile web list
```

目标接口为 DSH 0.3.0-rc.4。插件在根会话本轮第一步通过 [userQuestions](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/interaction/user-questions/README.zh.md) 发出单选。上游已拒绝、非用户消息、子任务和自动继续均跳过。没有可交互的应答端时仅用本会话。

### 千问 Go、豆包及豆包办公

`agent-orchestra-skill.zip` 只含技能说明。豆包另生成 `agent-orchestra-plugin.zip`，供支持对应插件格式的版本导入。参考[豆包开放平台](https://open.doubao.com/document)。普通网页聊天和没有本地命令权限的客户端不能通过文字直接启动本机程序。未验证这些客户端具有通用的自动弹卡能力。

千问企业版若获管理权限，且客户端允许访问本机回环地址，可在本机运行 `agent-orchestra client qwen-go http`，按[千问办公 Hooks 指南](https://qwenwork.cn/docs/developer/premium/guide-hooks)设置 `UserPromptSubmit`。本机配置位于 `~/.codex/agent-orchestra/local/qwen-go/UserPromptSubmit.local.json`，仅在服务进程运行时有效。该文件含本机随机授权值，禁止粘贴进聊天、上传仓库或下发给其他设备。需要集中分发密钥或不允许本机 HTTP 时请使用手动技能。端口固定为 `127.0.0.1:17842`。按 Ctrl+C 停止。

## 停用与卸载

- ZCode、WorkBuddy、Qoder、TRAE 执行 `python -X utf8 install.py --remove-hook zcode`，将末尾标识换成安装时使用的值。只移除本工具登记的钩子。备份留在原目录，可能含原有隐私设置，请妥善保管。
- Antigravity 在插件管理中停用。确认目录内有本工具生成的 `.managed` 文件后，可在退出客户端后移除独立插件目录。DSH 在安装时选用的客户端中卸载。命令行装到 Web 配置时运行 `dsh plugin --profile web remove agent-orchestra-dsh`。
- 在客户端中删除手动导入的技能、插件或 MCP 登记。千问本机服务先停止再移除相应登记。最后按[卸载说明](install.md#停用与卸载)处理共用程序。仅停用一个客户端时，请保留共用卡片、凭据和其他客户端入口。

客户端事件的适配参考了 [agent-mode-card 的钩子说明](https://github.com/Icecube-Ss/agent-mode-card)。界面、卡片、分工、用量和授权流程沿用 Agent Orchestra。
