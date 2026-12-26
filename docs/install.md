# 安装与使用 Agent Orchestra

本机版为 0.4.1 试用版。默认安装在 Codex 新会话中加载分工说明，按需启动本机网页。使用 Antigravity、ZCode、WorkBuddy、Qoder、DSH、千问 Go、TRAE、豆包或豆包办公时，请先选[对应客户端的安装命令](hosts.md)。各入口使用同一套配置。仓库里的离线 HTML 仅供演示。

## Windows 安装

- 需要 Windows、Python 3.10+ 和 pip。选择默认会话入口时需安装 Codex 客户端。终端运行 `python --version` 核对版本。当前仅支持默认的用户目录 `~/.codex`。请使用长期保留的 Python 环境。
- 下载 ZIP 后完整解压，核对 [安装脚本](../install.py) 和 [将添加的规则](../runtime/instructions.md)。双击 `install.cmd`。第一次提示输入 `y` 可创建桌面快捷方式，安装结束时输入 `y` 可立即用系统浏览器打开设置。两次都可以按回车跳过。终端可用 `python -X utf8 install.py` 无交互安装，需要桌面入口时加 `--desktop`。缺少 pywin32 时通过 pip 安装到当前 Python 环境。
- 安装文件在 `~/.codex/agent-orchestra`。安装器向当前用户 PATH 追加该目录的 bin 子目录。默认安装会先备份已有 AGENTS.md，再更新标记区间。其他客户端的专用安装命令不会更新该文件。重复运行保留选项。检测到旧版全局协作规则时停止，避免重复弹卡。请勿直接覆盖旧版目录。

## macOS 与 Linux 安装

使用长期保留的 Python 3.10 或更新版本。下载 ZIP 后解压，在项目根目录执行以下命令。使用独立虚拟环境可以避免覆盖系统依赖。

```sh
python3 -m venv "$HOME/.local/share/agent-orchestra-venv"
PY="$HOME/.local/share/agent-orchestra-venv/bin/python"
"$PY" -m pip install keyring
"$PY" -X utf8 install.py
"$HOME/.local/bin/agent-orchestra" settings
```

只需要手动入口时，把安装命令改成 `"$PY" -X utf8 install.py --standalone`。Windows 也可运行 `python -X utf8 install.py --standalone`。独立安装保留既有 Codex 指令，首次安装时不写入协作规则。已启用的规则不会由这个选项撤销。三系统都使用当前用户的默认 `~/.codex/agent-orchestra`，无需管理员权限。macOS 与 Linux 安装器创建个人命令链接，不修改 shell 启动文件。遇到同名其他程序会停止。

Windows 使用系统凭据管理器。macOS 与 Linux 通过 [keyring](https://keyring.readthedocs.io/en/latest/) 分别指定 Keychain、Secret Service 后端。Linux 需要可用的桌面密钥环和会话总线。未解锁或未安装依赖时，保存密钥会失败，仍可使用离线功能。安装不包括厂商的客户端和登录授权。Antigravity 需能找到 agy 命令，ZCode 需客户端带有兼容的 CLI 模块。登录、CLI 版本和套餐请用自己的账户验证。

## Codex 协作卡超时后会怎样？

发卡后，Codex 最多等 60 秒，以收到回复的时间为准。超时后会先在会话里提示，再继续工作。最终答复会保留超时原因和实际分工。例如，普通请求超时后会看到以下说明。

> 协作卡超时（60 秒），本轮由 Codex 独立完成，未调用外部模型。

客户端可能仍显示你随后选中的选项。迟到的选择不会启动外部调用，会话会明确说明该选择未生效。如果同时回答了其他问题，其他有效答案照常处理。执行中插话的协作卡超时，原分工继续有效。

## 终端、网页和其他宿主

- `agent-orchestra settings` 打开本机设置页。首次使用时需要先配置服务并保存卡片。
- `agent-orchestra choose` 在交互终端选择，`agent-orchestra web` 打印仅限本机使用的一次性选择链接。只有默认项时直接返回。两者都只输出分工，60 秒未选择时使用当前会话。不要转发带片段的链接。
- `agent-orchestra run` 在交互终端选择一张卡、一个步骤并输入脱敏文本。核对服务、角色和内容后输入 `SEND`，仅请求这一步。宿主步骤留在本地，后续步骤需要重新确认。
- `agent-orchestra mcp` 启动标准输入输出服务。需要支持 [MCP 表单确认](https://modelcontextprotocol.io/specification/2025-06-18/client/elicitation) 的可信客户端才能请求外部角色。未提供确认能力时只能查看分工。手动入口遵循全局和当前目录范围，不模拟 Codex 的聊天事件。

在支持 stdio 的宿主中注册名为 `agent-orchestra` 的本机服务。请将下例的两个占位符换成安装时的解释器绝对路径和用户目录绝对路径，Windows 的 JSON 路径可使用正斜杠。可参考 [Claude Code](https://code.claude.com/docs/en/mcp) 与 [Codex](https://developers.openai.com/codex/mcp/) 的宿主配置说明。

```json
{
  "mcpServers": {
    "agent-orchestra": {
      "command": "<python>",
      "args": ["-X", "utf8", "<home>/.codex/agent-orchestra/launch.py", "mcp"]
    }
  }
}
```

先调用 `orchestra_menu` 列出可用卡片。用户选定分工后，宿主将返回的 revision、从 1 开始的 card 和 step、需要发送的 text 交给 `orchestra_step`。每步显示实际渠道、角色和待发文本。外部请求可能计费，60 秒内未确认、拒绝或配置变更时不发送。不同客户端对确认弹窗的支持各异。此入口按步骤调用，宿主负责准备上下文和汇总结果。只在可信工作区使用，CLI 可能具有本机工具权限。

## 迁移与回滚

同一安装目录直接重装会保留偏好。跨设备可在源码目录运行 `python -X utf8 portable.py --config options.json --export plan.json`，仅复制导出的清单。导出会移除标签、密钥、接口、会话和路径。请保留原文件，先在目标端配置需要重新绑定的自定义服务，保持未启用状态。

下列命令使用安装时的 Python 运行。macOS 和 Linux 可直接使用 `~/.local/bin/agent-orchestra` 代替 `python -X utf8 "$HOME/.codex/agent-orchestra/launch.py"`。

```sh
python -X utf8 "$HOME/.codex/agent-orchestra/launch.py" import-plan plan.json
python -X utf8 "$HOME/.codex/agent-orchestra/launch.py" import-plan plan.json --apply
python -X utf8 "$HOME/.codex/agent-orchestra/launch.py" rollback REVISION
```

第一条只检查。若有匿名服务，第二条需按检查结果为每项追加 `--bind external:provider-1=external:demo`，右侧填写目标服务 ID。导入只接受初始卡片、默认范围和无已启用服务的目标，按分工生成名称，保留顺序、启停、策略、全局开关。导入后外部渠道仍需手动启用。第三条用于撤销本次导入，把占位符换成导入输出的 revision，导入后的配置已有更改时拒绝覆盖。旧程序版本可从原下载包恢复，导入回滚只还原卡片配置。

## 本机统计

「用量概览」只展示通过本机适配器发出的外部服务调用，包括连接测试和重试。首次安装、还没有记录或只用当前会话时，可能显示「暂无记录」。宿主聊天、其他工具直接发出的请求和服务商后台历史不会自动导入。不能根据此页推算套餐余量或账单。

- **进行中** 表示已登记调用，尚未计入总数。超过等待时间仍未收到结果时，会提示「未收到完成回执」。
- **未返回用量** 表示调用已结束，但适配器未收到可用的 Token 数。调用次数照常统计，缺少的 Token 不计入合计。服务商明确报告的 0 Token 仍算已报告。失败次数另列。
- **查看按日明细** 可核对服务、模型和已报告次数。热力图默认查看本机今天，悬停或键盘聚焦可预览其他日期，移出后恢复。切换年份只影响年度汇总、热力图和明细。选择「今天」查看本机当天的调用次数和模型占比，选择「近 7 天」或「近 30 天」查看截至今天的趋势和占比。如果近 30 天的已报告用量全部落在近 7 天内，两个周期的占比相同，模型列表下方会说明原因。

概览在前台时每 10 秒检查一次。切到后台或返回设置时暂停，重新显示时检查。关掉自动刷新后可以手动「刷新」。读取失败时保留上次成功结果。关闭自动刷新不影响设置页保持连接。

本地 SQLite 文件 `card-editor/usage.sqlite3` 仅保存日期、随机标识、服务、模型、可用的角色信息、结果状态与计数。进行中的请求还记录等待截止时间。模型名和自定义服务 ID 可能包含内部信息，不要上传数据库。运行 `agent-orchestra usage` 可查看汇总。如需清空，使用安装时的解释器运行 `python -X utf8 "$HOME/.codex/agent-orchestra/launch.py" usage --clear`。在交互终端输入 CLEAR 确认。此操作不会影响服务商记录。

## 第一次打开

1. 在 Codex 新会话里单独发送 **打开协作卡片设置** 或 `Open collaboration card settings`，直接进入设置，不会先询问协作模式。中英文命令都可以在任一界面语言下使用，英文不区分大小写。在问题中提到这些词或同时交代其他任务时，仍按普通请求处理。会话入口需要宿主支持本地命令及内置浏览器，无需预先配置外部服务。
2. 也可在新终端执行 `agent-orchestra settings`，或双击 Windows 桌面的 **Agent Orchestra** 快捷方式（如已创建）。PATH 未刷新时可用 PowerShell 运行 `python -X utf8 "$HOME/.codex/agent-orchestra/launch.py" settings`。
3. 在「服务与接入」配置自己的账号，启用目标渠道并补齐组合。检查模型和分工，点击「一键整体保存」。刷新后核对默认模型和卡片选项。
4. 「弹卡范围」默认展开。确认项目或会话允许弹卡。默认首条和空闲后续触发，排队及插话关闭。向 Codex 发送普通任务。只有至少两个可用选项才会弹卡。无交互工具、无法判断消息来源或不满足触发条件时仅使用当前会话。弹卡依赖宿主遵循指令和本地会话记录格式，无法拦截宿主在调用工具前的处理。

**为什么旧地址打不开？** 每次从入口打开设置时，系统都会按需启动一个本机服务。启动链接仅限本机使用，3 分钟内有效且只能兑换一次，请勿转发或收藏。页面保持连接时，即使切到后台或超过一小时没有操作，服务也会继续运行。关闭最后一个关联页面约 2 分钟后，服务会自动退出，方便在这段时间内刷新。服务不会随系统登录启动。

如果重启电脑、浏览器释放了标签页，或看到「拒绝连接」，从上述入口重新打开即可。已保存的设置会保留，关闭页面前请先保存修改。

**长任务会反复弹卡吗？** 按默认设置，同一条 Codex 人工请求最多询问一次。长任务中的工具调用、上下文压缩和回复卡片不会再次询问。任务结束后新发的独立请求会重新判断。若单独开启排队或插话，新指令还需满足相应的来源和范围条件。

### 预览与保存

- 「选项预览」按当前草稿列出启用且可用的选项。底部仅标明服务名，例如 AliBailian、Ark。选择单人执行时，「未安排独立复核」表示没有指定其他服务检查结果。「调用预览」展示各角色会调用哪项服务、哪款模型及其思考强度。两种预览都不会保存或发送任务。
- 单击名称进入编辑。要一次移除多项，勾选名称右侧的复选框，点击右下角「删除所选」，核对列表后确认。全选只包含当前可见的可删除项。第一项始终保留。点击「撤销未保存更改」会一并撤销未保存的修改。
- 卡片列表显示总数、启用数和剩余保存容量。当前 Codex [异步提问接口](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/request_user_input_async.rs)没有声明固定的选项数量上限。本机编辑器每次保存最多提交 256 KiB 的 UTF-8 JSON，含分工、服务、版本和对应范围。选项长度不同，可容纳的条数会变化。新增、补齐组合和保存都会检查容量，无法全部放下的组合不会部分写入。
- 「保存选项」保存整份卡片列表，保留尚未提交的弹卡范围和模型修改。如果还改了服务启用状态，页面会询问是否一起保存。
- 顶部「一键整体保存」会保存各服务修改过的默认模型、备选模型、思考强度，以及弹卡范围、服务启用状态和卡片。新建接入、更改地址或更换密钥时，请先在对应服务点击「保存接入设置」。整体保存不会提交输入框里的密钥，也不会测试连接。
- 切换服务或语言时，页面会保留模型草稿。点击「撤销模型修改」只撤销当前渠道的模型改动。若部分保存失败，已确认的修改会保留，处理提示后重试即可。刷新或关闭页面前请先保存草稿。
- 服务列表在接入前只显示「未配置」。配置后，列表会显示「登录方式 · 未启用」或「登录方式 · 已启用」。切换右侧标签只会改变正在查看的表单。登录待确认或渠道暂不可用时，可查看状态提示和右侧本机检测结果。绿色圆点表示已启用且通过本机检测，无法据此判断剩余配额。
- 当前 Codex 正在使用订阅时，OpenAI 可显示「订阅登录 · 已启用」。在右侧详情可确认是否另行启用了独立调用。当前宿主不计入外部服务数。ZCode 依据本机订阅配置和登录记录判断，未联网检查有效期。MiniMax 按实际渠道显示 Token Plan 或 API Key。Kimi 和 Grok 的官方接口使用 API Key。

### 管理模型候选

Antigravity 的默认和备选模型要来自不同额度组。「互换主备模型」会同时交换思考强度。未选择备选或无法刷新模型列表时，互换按钮不可用。

下图中，已保存的默认模型是 Claude Opus 5.5。Gemini Carbon 仍标为「未保存」，调用预览继续显示已生效的模型。点击「一键整体保存」或「保存 Antigravity 设置」，核对「已保存」一行的默认模型已变为 Gemini Carbon。下一次使用固定默认或智能切换策略时，才会先调用 Gemini Carbon。

![示例配置中，已保存和未保存两行分别列出互换前后的默认模型、备选模型及其思考强度。](model-save.png)

在百炼 Token Plan 页面，使用[套餐专属密钥与北京地区 Base URL](https://help.aliyun.com/zh/model-studio/use-chat-client-or-development-tool/)。初始列表是本地候选。点击「获取模型列表」才会使用输入的密钥或此渠道已保存的密钥，向同一服务查询模型 ID。查询不会发送对话或试调每个模型。接口可能不可用，返回的列表也不能保证每个模型都能调用。查询失败会保留原列表，可继续输入自定义 ID。按量地址没有此按钮。

在支持主备的模型下拉框中，右键单击模型或点右侧「⋯」，选择「从列表删除」并确认。键盘可用方向键定位模型，再按 Shift+F10。该操作同时从本机当前渠道的默认和备选列表移除模型，刷新或再次获取列表后仍隐藏。在列表底部点「恢复已删除模型」即可恢复此渠道的候选。

删除当前选中的候选会清空对应的表单选择。请重新选择或停用备选，再点「保存接入设置」。此前保存的模型和密钥会继续生效。已保存但未列出的模型会显示为自定义 ID。候选偏好单独存放在 `card-editor/model-menu.json`。

Ark 的按量接入页仅支持已在火山引擎单独开通付费的模型，此入口暂不支持 Token Plan。

### 密钥与存储位置

输入 API Key 后，点输入框右侧的眼睛可核对这次输入的内容。再次点击、按 Esc、离开输入框和按钮区域或等待 20 秒，密钥都会重新隐藏。输入框留空时，已保存的密钥不会回填到页面。

「存储位置」默认展开。以 Ark 为例，模型设置显示实际配置文件的完整路径，API Key 显示系统凭据库和目标名称。使用环境变量时只显示变量名。尚未创建的配置文件会标为「保存后写入」。分享屏幕或截图前可以收起这一栏。[查看示例](key-and-location.png)

## 数据与权限

首次安装不启用外部服务。API 密钥使用系统凭据库的 AgentOrchestra 条目，订阅登录由相应客户端管理。OpenAI 也支持当前进程环境变量。模型和卡片偏好位于安装目录的 card-editor 子目录。Codex 按本机项目、会话目录与本地事件判断弹卡。其他客户端由本轮钩子提供目录和会话。临时索引 `card-editor/host-turns.sqlite3` 只保留去重、范围匹配和选卡所需的摘要、标识及状态，不记录用户消息正文。外部模型调用可能产生费用，测试连接也可能计费。

只有在可信工作区使用 CLI。外部客户端有各自的权限，可能读取工作区，命令行参数也可能包含任务内容。请勿传入敏感资料。本版不自动批准 Antigravity 权限请求，不读取 ZCode 客户端加密主密钥。ZCode 需要兼容的已登录客户端，非标准安装位置可设置 ZCODE_INSTALL_DIR。若客户端不能独立完成认证，调用会失败。未逐一验证各厂商真实账号与套餐。

## 停用与卸载

如已接入其他客户端，请先[停用对应的钩子、技能和插件](hosts.md#停用与卸载)，避免客户端继续调用已移除的本机命令。

暂时停用时在「弹卡范围」关闭全部触发时机并保存。卸载时先关闭编辑页，等待服务退出。macOS 和 Linux 可以先移除本工具创建的个人命令链接。仅移除用户 AGENTS.md 中 agent-orchestra:start 到 agent-orchestra:end 的完整标记块，并从用户 PATH 中移除本工具的 bin 路径。备份需要保留的偏好后移除安装目录和可选快捷方式。凭据管理器中的 AgentOrchestra 条目按需单独删除。不要删除其他应用的凭据、整个 .codex 或其他会话规则。

## 离线自测

从解压目录执行 `python -X utf8 tests/install_smoke.py`。测试使用临时目录、模拟消息和占位配置，不提交模型任务。运行 `python -B -X utf8 -m unittest discover -s tests -p "test_*.py"` 可检查分工、授权、迁移和本机统计。另可安装 Playwright 及 Chromium 后运行 `python -B -X utf8 tests/usage_browser.py` 进行无头浏览器测试。

## 管理外部服务

在「服务与接入」点击「添加外部服务」。官方目录隐藏已有服务，选中后会访问对应官方文档核对接口。页面无法核对时会标明使用内置模板，请打开文档确认。可参考 [Kimi](https://platform.kimi.com/docs/get-api-key) 和 [腾讯混元](https://cloud.tencent.com/document/product/1823/131382)。

ZCode 的订阅设置可选 BigModel（中国大陆）或 Z.AI（国际）。「添加外部服务」不再重复列出智谱 BigModel，已有的独立接入仍可编辑。

「恢复默认」补回左侧列表中缺失的八项内置服务入口，包括 MiniMax、OpenAI、Claude、Alibaba Cloud Model Studio、DeepSeek API、Antigravity、Ark 和 ZCode。它保留现有渠道、配置、卡片和自定义服务。补回的入口仍需手动启用，已删除的卡片不会自动恢复。

自定义服务填写唯一 ID、显示名、协议、基础地址和密钥。仅信任的服务才应接收密钥和任务。仅本机回环地址允许 HTTP 和免密。点击「获取可用模型」会向该地址请求模型列表，也可手动添加模型 ID。选择默认模型后创建，密钥保存在系统凭据库。创建后还需启用并保存才能参与协作，调用可能按量计费。

点击「删除外部服务」会列出受影响的卡片。确认后立即移除服务和所有关联卡片，包括停用的卡片。新增服务的配置及专用密钥同时移除。内置服务保留原登录和配置，可在目录中重新添加，原卡片不会恢复。

### 百炼 Base URL 与模型名称

在百炼的 API Key 表单中点「填入套餐地址」或「填入按量地址」，再填写对应密钥。[百炼官方 Base URL](https://help.aliyun.com/zh/model-studio/base-url) 区分两种北京地址。

| 方式 | Base URL |
| --- | --- |
| Token Plan | `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` |
| 按量 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |

编辑器会补齐一次 `/chat/completions`，已保存的完整地址也可使用。两种密钥分开保存。Token Plan 仅用于符合[套餐使用规则](https://help.aliyun.com/zh/model-studio/token-plan-faq)的人工交互，不用于自动化、批处理或后台服务。

「测试连接」会发送一次请求，可能计费。成功显示 ✅，失败显示 ❌ 和原因。填入地址或测试连接都不会改变卡片的调用渠道。要切换渠道，先保存接入设置，再点「启用服务」和「一键整体保存」。[查看百炼与 Ark 的模型显示示例](gallery.md#按模型策略显示名称)。
