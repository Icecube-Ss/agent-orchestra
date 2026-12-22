# V0.4 兼容性与测试记录

[项目首页](../README.md) · [接入其他宿主](install.md#终端网页和其他宿主) · [最近的三系统测试](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml)

## 三系统运行结果

[基线版本 d61e317](https://github.com/Icecube-Ss/agent-orchestra/commit/d61e3175ccb6c343817605b43578dc1402a1ce0b) 的 [6 个 GitHub Actions 任务](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51031068158)均通过。对应代码见[工作流](../.github/workflows/portable.yml)。

| 环境 | Python 3.10 | Python 3.13 | 附加验证 |
| --- | --- | --- | --- |
| Windows | 通过 | 通过 | 安装 pywin32 |
| macOS 15 Intel | 通过 | 通过 | 仅覆盖 Intel 运行环境 |
| Ubuntu | 通过 | 通过 | Python 3.13 另跑无界面浏览器用量测试 |

每个环境都在隔离目录安装、保存、重装并检查分工、范围、迁移和打包。测试使用模拟会话与服务。系统凭据库解锁、第三方订阅登录、真实账号的模型权限和计费没有纳入这组测试。

## Codex 与 Antigravity

比较的是**宿主如何接入协作卡片**。把 Antigravity 选为卡片中的复核服务属于另一条调用路径。

[独立测试分支的两项任务](https://github.com/Icecube-Ss/agent-orchestra/actions/runs/51033351994)在 Windows 和 Ubuntu 上均通过。[测试脚本](https://github.com/Icecube-Ss/agent-orchestra/blob/243a0fbeb963eecbfe3181a6b6728749b30cd81f/tests/antigravity_host.py)使用与基线相同的运行时代码、Python 3.13、Google Antigravity SDK 0.1.24、本机模拟模型和模拟复核服务。

| 检查 | 观察到的行为 |
| --- | --- |
| 消息来源 | 模拟 Codex 人工事件满足弹卡条件。缺少 Codex 事件的 Antigravity 环境跳过自动弹卡。 |
| 工具发现 | SDK 找到 `orchestra_menu` 和 `orchestra_step`，读取到两张卡片。 |
| 宿主步骤 | 本地步骤识别出主导与执行由当前会话承担。 |
| 外部复核 | SDK 收到 MCP 表单确认请求，无界面环境返回取消。复核服务收到 0 次请求。 |
| 独立对照 | 另一测试客户端模拟同意，只有 1 次请求到达本机模拟服务，统计记录 17 个示例 Token。 |

**这次通过的判断依据包括取消后没有发送。** 独立对照中的同意操作来自测试客户端。尚未验证已登录 Antigravity IDE 中展示确认表单、由真人批准并完成复核的全过程。

## 本地复现

[贡献指南](../CONTRIBUTING.md#本地验证)列出主分支的测试命令。要重现宿主对比，请在单独的工作目录检出[对比测试提交](https://github.com/Icecube-Ss/agent-orchestra/commit/243a0fbeb963eecbfe3181a6b6728749b30cd81f)，按[独立工作流](https://github.com/Icecube-Ss/agent-orchestra/blob/243a0fbeb963eecbfe3181a6b6728749b30cd81f/.github/workflows/antigravity-host.yml)准备依赖和运行脚本。无需上传账号、令牌或真实工作区。
