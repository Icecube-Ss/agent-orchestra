# V0.4.1 兼容性与测试记录

[项目首页](../README.md) · [选择客户端入口](hosts.md) · [当前工作流](../.github/workflows/portable.yml) · [最近的运行](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml)

## 三系统运行结果

[PR #4](https://github.com/Icecube-Ss/agent-orchestra/pull/4) 引入了宿主适配。[PR #5](https://github.com/Icecube-Ss/agent-orchestra/pull/5) 的[提交 68ba3ca](https://github.com/Icecube-Ss/agent-orchestra/commit/68ba3cad3bf20022958ae576ec6de5fb65b09364)通过了 [GitHub Actions 运行 #51238845977](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51238845977) 的全部 6 项任务。下表记录该次运行。包含以下新增检查的结果，可查看[主分支最新运行](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain)。

| 测试系统 | Python 3.10 | Python 3.13 | 额外覆盖 |
| --- | --- | --- | --- |
| Windows | 通过 | 通过 | pywin32、Windows 启动器、批处理和本机钩子命令 |
| macOS 15 Intel | 通过 | 通过 | 用户级安装与 POSIX 命令。未覆盖 Apple Silicon |
| Ubuntu | 通过 | 通过 | 3.13 另跑无界面 Chrome 和 DSH CLI 插件包验证 |

该次运行中，每组执行[安装冒烟测试](../tests/install_smoke.py)、62 项单元测试、独立打包和离线演示。Python 3.13 还通过 Google Antigravity SDK 0.1.24 与 DeepSeek Harness 0.3.0-rc.4 的集成验证。测试工作区、任务与复核服务均为本机临时样例，不依赖厂商账号。

## 设置页的启动与退出

[设置页测试](../tests/test_editor_lifetime.py)使用临时本机服务，模拟空闲 24 小时、多个页面依次关闭、两分钟内重连和最后一页关闭后退出。测试也检查无效凭据和用量轮询不能维持连接，以及 Windows 安装结束时只有明确选择打开才调用启动器。[浏览器测试](../tests/usage_browser.py)在临时安装目录验证首次打开和刷新后都能建立连接，再检查选项编辑、保存和用量概览。

## 谁触发选择，谁确认外发

| 客户端 | 已经验证 | 还需要在实际客户端确认 |
| --- | --- | --- |
| Codex | 模拟宿主事件、范围和时机。可在本机浏览器保存设置并刷新 | 实际版本的来源事件和单选控件 |
| Antigravity | [插件处理器](../tests/test_antigravity.py)识别根会话、去重、跳过子任务、处理设置命令。[官方 SDK 测试](../tests/antigravity_host.py)验证宿主名称、菜单、单选、取消、分工与 MCP 确认 | 已登录 IDE 的界面、实际消息时序和真人批准 |
| ZCode | 运行生成的进程命令。与同名外部 CLI 共用卡片时，名称和内部服务标识可区分 | 实际客户端提供的主会话字段、授权和提问工具 |
| WorkBuddy | 用户级命令与插件打包。另在 Windows 用 CodeBuddy 校验插件清单 | WorkBuddy 具体版本读取的入口和原生提问 |
| Qoder、TRAE | 各自两种用户目录，实际运行提交命令。验证重复安装、恢复原有字段和保留第三方钩子 | 客户端是否信任钩子，以及会话内实际显示时机 |
| DSH | [真实事件分发和提问服务](../tests/dsh_host.mjs)配合模拟应答端。用 [DSH CLI](../tests/dsh_package.py)在临时 Web 配置安装、列出、检查唯一注册并卸载 | Desktop 由 Electron 管理，未在已登录的桌面配置上安装 |
| 千问 Go | 技能包、回环 HTTP 请求、鉴权、附加上下文、设置指令 | 企业策略能否使用本机地址，桌面是否有执行权限 |
| 豆包、豆包办公 | [技能包和插件包结构](../tests/test_client_hosts.py)、手动选卡与本机设置入口 | 客户端接受的插件格式与本地命令权限。没有通用自动弹卡的实测依据 |

[浏览器回归](../tests/host_browser.py)在临时目录启动本机编辑器，检查宿主名称、会话范围、保存与刷新、中英文、网页选卡和发送确认。在 1440、1024、851、800、390 像素宽度检查列表、编辑区和调用预览的位置。[编辑器回归](../tests/usage_browser.py)还检查选项预览、分开保存、切换语言时保留草稿、登录标识、连接结果与百炼套餐地址。

### 密钥输入与位置显示

新增 [4 项存储位置测试](../tests/test_storage_locations.py) 后，单元测试共 66 项。测试分别核对 Ark 模型配置、客户端文件、环境变量和凭据库、自定义服务，检查返回的元数据不包含示例密钥值。浏览器还用临时输入验证三处密钥框的点击、键盘操作、超时隐藏、清空和中英文切换。切换可见性不会提交设置或发送测试请求。

### 服务列表和批量选择

[服务目录测试](../tests/test_external.py)新增 3 项。覆盖补回缺少的内置服务、保留旧版 BigModel 接入和根据本机证据判断订阅登录。检测过程中没有查询账户余额。

[模型列表测试](../tests/test_model_menu.py)新增 5 项，单元测试共 74 项。模拟百炼 Token Plan 接口，检查专属地址和密钥、异常响应、单次请求、按渠道移除与恢复候选，以及偏好文件损坏时保留原文件。[浏览器测试](../tests/usage_browser.py)覆盖三种服务状态、「保存选项」在不同宽度下的位置、Antigravity 跨额度组互换模型及思考强度、右键与键盘操作、跨页面保留、切换密钥时忽略过期响应。未使用真实密钥查询套餐权限。

[编辑器测试](../tests/usage_browser.py)在临时目录验证默认展开弹卡范围、单人模式的复核提示、预览中省略模型名、恢复入口时保留草稿，以及单选和批量删除。用例覆盖固定首项、隐藏不可用项、重排后保持选择、取消、撤销、保存与重新载入，并检查 UTF-8 容量边界及补齐组合时的完整性。

### Windows 与 DSH 的补充记录

- [首次 Windows 运行](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51223297357)出现 Antigravity 启动超时，调整启动方式后[三系统复测](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51224468038)通过。合并后[主分支复测](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51225803869)又遇到一次 WorkBuddy 命令超时，原提交的失败任务单独复跑通过。现在解释器路径满足直接启动条件时，Windows 提交钩子使用安装时的 Python，减少每条消息启动 PowerShell 的开销。解释器路径含空格时保留兼容处理。本机另用含中文、空格、单引号和 `&` 的临时目录，分别在 cmd 与 PowerShell 执行 WorkBuddy、TRAE、Qoder 中文版的提交命令。首次出现菜单指引，重复事件跳过。
- DSH 0.3.0-rc.4 的 Web 配置已验证安装、列出、加载和移除。额外的 `--dump-config-schema` 诊断在未安装插件的干净配置和安装后均报告 6 处 `unrecognized Loader tree carrier`，未计入通过项。命令行测试不覆盖 Electron 桌面配置。

## Antigravity 与 Codex 的差异

[早期对照](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51033351994)仅通过 MCP 读取菜单，缺少客户端消息入口。当前版本提供独立插件。Windows 本地使用 `agy` 1.6.1 对临时插件执行了严格校验与列表检查。云端使用真实 SDK、合成的钩子事件和确定性的本机模拟模型，未使用已登录 IDE。

1. 提交符合条件的根会话消息，当前会话显示为 **Antigravity**。同一事件重复送达只产生一次提问。
2. 选择第 2 张卡片时，当前会话承担主导与执行。SDK 在无界面环境取消了 MCP 外发确认，复核端收到 **0** 次请求。取消选择时不会请求外部步骤。
3. 在单独的对照测试中，另一个测试客户端明确同意一次，模拟服务收到 **1** 次请求，统计写入 **17 个示例 Token**。这个数字仅用于检查统计链路。
4. 单独发送「打开协作卡片设置」，测试将本机地址交给无界面浏览器，确认设置能够修改、保存和重新读取。该结果不代表客户端必定使用内置浏览器。

没有验证各厂商账号登录、系统密钥环解锁、真实模型额度、真实账单或线上复核响应。终端和网页手动入口无需客户端自动提问能力。

### 卡片名称与用量回归

- [卡片名称](../tests/test_card_labels.py)覆盖默认和备选模型、不同角色及无法识别的接入点。页面同时检查弹卡名称、服务简称和完整型号。
- [调用统计](../tests/test_metering.py)通过 10 种客户端的 12 个本机 MCP 入口提交模拟复核，核对服务名与调用次数。还检查 ZCode 的不同用量字段、Ark 的 API 和 CLI、Antigravity 额度重试、连接测试、并发回执和超时。这里使用模拟服务，不代表逐个登录客户端验证了真实扣费。
- [用量页测试](../tests/usage_browser.py)覆盖从空白到首笔调用、进行中、自动刷新与暂停、读取失败后恢复、按日明细和近期趋势。浏览器设为上海时间凌晨 00:30 时，UTC 仍为前一天。测试核对本地日期、悬停复位、跨午夜更新，以及无调用、未返回用量和已报告 0 Token 的区别。另测 7 天和 30 天波浪图的纵轴刻度、缺失日期断点、键盘与悬停选日、刷新时保持光标及窄屏日期间距。测试对浏览器绘制的曲线取样，检查曲线是否经过每日实际值，以及陡降和连续等值时是否越界。

## 在实际客户端核对

1. 依照[客户端接入说明](hosts.md)安装并重启客户端。在新对话单独发送「打开协作卡片设置」。检查宿主名称和第一张卡片，二者应指向当前客户端。只装了技能的客户端要先导入技能并允许本地命令。
2. 普通任务需要至少两张可用卡片、开启对应弹卡时机并允许当前工作区和会话。满足条件后发送一条不含隐私的测试消息，选择第一项，确认没有调用外部服务。若只能手动选卡，按接入说明从技能或终端发起。
3. 在「用量概览」展开「查看按日明细」。仅用当前对话不会多出外部服务调用。若已经有外部任务完成，核对服务和模型、当日次数及已报告 Token。一次任务可能包含多次调用，连接测试也会计入。

## 本地复现

按[贡献指南](../CONTRIBUTING.md#本地验证)运行基础命令。SDK 与 DSH CLI 的固定版本、路径变量和测试顺序见[工作流](../.github/workflows/portable.yml)。所有测试只需要临时目录和合成数据。请勿上传客户端配置、凭据、会话记录或本机设置链接。
