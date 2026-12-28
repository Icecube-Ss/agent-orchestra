<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.fr.md">Français</a></p>

<h1 align="center"><img src="docs/intro-en.svg" alt="Agent Orchestra V0.4.1 · One card sets the lead, executor and independent reviewers." width="100%"></h1>

**Agent Orchestra** is a local tool for coordinating multiple AI assistants. Save a division of work as a card and pick it when you start a task. Use Codex alone for a typo, or have Codex implement a change and ZCode review it independently.

[Installation](docs/install.md) · [Client setup](docs/hosts.md) · [Gallery](docs/gallery.md) · [Supported clients](#supported-clients) · [Test results](docs/verification.md) · [Contributing](CONTRIBUTING.md) · [License](#commercial-use-and-license)

> [!TIP]
> **Open settings** after installing the integration for your client. In a chat that can run local commands, send this command on its own. Capitalization does not matter.
>
> ```text
> Open collaboration card settings
> ```
>
> Codex can open the page in its built-in browser. For other clients, see the [setup guide](docs/hosts.md). You can also run `agent-orchestra settings` in a new terminal.
>
> The local service starts when you open settings. It stays available while a page is connected and stops about two minutes after you close the last one. Use either entry point above to reopen it.

**V0.4.1 preview** · [CI on three operating systems](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) · [Which clients can show the picker?](#supported-clients)

The editor supports Chinese and English. The detailed guides and screenshots are in Chinese.

## Why use cards?

If you already work in Codex and have a subscription to Antigravity or ZCode, you can reuse the same team for similar tasks. Choose who does the work and who checks it each time.

- **Use the official clients.** Subscription access reuses ChatGPT for Codex, `agy` for Antigravity, Claude.ai for Claude Code and the signed-in ZCode client. Credentials stay with the official client or your system keyring. The project stores references.
- **Control how tasks are sent.** Subscription calls strip environment overrides for endpoints and credentials. Codex also uses `--ignore-user-config`. A service uses either its subscription or an API key. A failed subscription call never falls back to a paid key. Antigravity can retry once with a configured model from another quota pool after an explicit quota error.
- **Keep reviews independent.** The lead sets the direction, the executor produces the result and each reviewer sees the same version without seeing the others’ comments. The lead and executor cannot review their own work.

Add [official APIs or a custom service](docs/install.md#管理外部服务) in settings. A new subscription client needs a local adapter. See the [contribution guide](CONTRIBUTING.md) and [coverage notes](docs/verification.md). We have not tested every real account or plan.

### Three external services tested

The local log shows two successful Antigravity calls and one ZCode call. For Alibaba Cloud Bailian, only the connection test was verified. **I checked the quotas manually on each provider’s site or in its app. Agent Orchestra does not read plan balances.** Account and timing details have been omitted.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/service-check-en-mobile.png">
    <img src="docs/service-check-en.png" width="100%" alt="Local records show 2 successful Antigravity calls, 1 ZCode call and a successful Bailian connection test. Quotas were checked manually.">
  </picture>
</p>

## Quick start

Install **Python 3.10+** and pip. Download the [main branch ZIP](https://github.com/Icecube-Ss/agent-orchestra/archive/refs/heads/main.zip) and extract it completely. Review the [installer](install.py) and the [chat instructions it writes](runtime/instructions.md).

| System | Installation | API key storage |
| --- | --- | --- |
| Windows | Double-click [install.cmd](install.cmd). The desktop shortcut is optional. Enter `y` at the final prompt to open settings right away. | Credential Manager |
| macOS | [Create a virtual environment](docs/install.md#macos-与-linux-安装), install `keyring` and run `install.py`. | Keychain |
| Linux | Use the [same commands](docs/install.md#macos-与-linux-安装). Unlock your desktop keyring to save keys. | Secret Service |

These steps install the default Codex integration. For another client, use its [installation command](docs/hosts.md#从哪里开始), for example `python -X utf8 install.py --host zcode`. This preserves existing Codex instructions.

The default installer backs up and updates `~/.codex/AGENTS.md` for your user account. For a first install limited to the terminal or MCP, add `--standalone` to skip that file. Installation does not sign you in or enable external services.

**Try it offline.** Download the [V0.4 demo](docs/OrchestraLab-20261222-Codex-V0.4.html) and open it in a browser. Simulate card selection, an unavailable service or a timeout. The demo needs no key, sends no tasks and leaves your settings untouched.

## Create your first card

1. In **Services and connections**, select ZCode and sign in through the client. Once the local check passes, choose **Enable service**. You can also [add another official service or custom API](docs/install.md#管理外部服务).
2. In **Card options**, choose **Add option**. Pick Codex as both lead and executor, select ZCode as reviewer and name the card. Check the models in the call preview and the order in **Preview options**. Select **Save all** at the top.
3. Send a new task in a Codex chat where the picker is allowed. Choose the saved card. **With just one available option, the picker is skipped.**

[![Codex works in the current chat. ZCode reviews with its default model. Previewing sends no requests.](docs/posters/01-cover.png)](docs/gallery.md)

**Save options** saves the card list and leaves visibility edits in draft. Check the boxes beside cards to [delete several together](docs/gallery.md#批量删除选项). Review their names before confirming. The first option is protected. The list shows the count and [remaining save capacity](docs/install.md#预览与保存).

Before setup, the [service list](docs/service-sign-in.png) shows only **Not configured**. After setup, it shows the sign-in method followed by **Disabled** or **Enabled**. OpenAI details distinguish the current session from separate calls. BigModel (mainland China) and Z.AI (international) share the ZCode entry. **Restore defaults** brings back missing built-in entries without changing existing settings or cards.

To switch between a subscription and an API key, open the destination tab, click **Switch to…** and save. Roles are preserved. **Disabling the service directly removes its cards.** Use **Disable option** to hide a single combination temporarily.

[Preview options](docs/option-preview.png) · [What gets saved](docs/install.md#预览与保存) · [Keys and storage](docs/install.md#密钥与存储位置) · [When and where to ask](docs/gallery.md#时机与范围) · [Full editor](docs/orchestra-settings.png)

## Configure a fallback model

1. In **Services and connections**, select **Antigravity**. Pick [a primary and a fallback](docs/gallery.md#模型与额度) from different quota pools. Select **Save all** or **Save Antigravity settings**. Check the primary model in the **Saved** row.
2. Select Antigravity as a reviewer and choose automatic switching for its review policy.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/model-fallback-mobile.png">
    <img src="docs/model-fallback.png" width="100%" alt="With simulated quota exhaustion, the Antigravity review changes from Claude Opus 5.5 to Gemini Carbon for one retry.">
  </picture>
</p>

In the [call preview](docs/gallery.md#预演额度不足), simulate an exhausted primary quota. The reviewer changes from **Claude Opus 5.5** to **Gemini Carbon** without sending a request. Select **Save options** when ready.

Antigravity retries **once** only after an explicit quota error. The next task starts with the primary model again.

Bailian and Ark can pin a primary or backup per role. Generated names reflect the selected model. The role summary in the picker shows just the service, while the call preview shows the model and reasoning effort separately. [Compare the names](docs/gallery.md#按模型策略显示名称)

### Choose an execution model by task

In Services, configure a primary and backup for Bailian, Ark, or Antigravity. Enable **Task-based selection** and save. When Codex leads and Ark executes, the card shows “Ark”. The lead identifies the task type and the tool uses local scores to pick one model before sending. If the pair lacks comparable scores, you choose for that run.

[See a preview](docs/task-fit.png) · [Scoring and dispatch rules (Chinese)](docs/install.md#智能调用)

## Supported clients

The **host** is where you enter your task. Clients share settings and cards, but each controls how it prompts you. Using ZCode as a reviewer is different from starting the task in ZCode. [Install, disable or remove an integration](docs/hosts.md)

| Host | How to choose | What was checked |
| --- | --- | --- |
| Codex | Chat instructions request a picker. | First messages, follow-ups, queue, interruptions and scope |
| Antigravity | In-chat plugin or web picker first | Host name, simulated submit, SDK selection and cancellation, settings command |
| ZCode | Submit hook or web picker first | Hook execution and distinction from the external CLI |
| WorkBuddy | Hook or plugin | Commands, configuration merging and plugin manifest |
| Qoder | Submit prompt or web picker first | Both configuration directories, execution and removal |
| TRAE | Global hook or web picker first | Both configuration directories, reinstall and preservation of existing settings |
| DSH | Plugin asks at the start of a turn. | Official question service and web configuration plugin install/removal |
| Qwen Go | Manual skill, enterprise hook available | Skill package, local HTTP authorization and events |
| Doubao | Manual terminal picker without local tools | Manual entry only. Automatic prompts in ordinary chat remain unverified. |
| Doubao Office | Manual skill with local permissions | Skill and plugin packages, local settings page |

**Choose before the model receives your task.** Install Antigravity with `--antigravity web`. User hooks for ZCode, WorkBuddy, Qoder and TRAE accept `--picker web`. The client must wait for the hook. The client determines when an in-chat question appears. One available option skips the picker.

**Long Codex tasks.** By default, a single human request prompts at most once. Tool calls and context compaction do not trigger another prompt. New requests are evaluated against [timing and scope](docs/install.md#第一次打开).

**Other entry points.** Run `agent-orchestra choose` or `agent-orchestra web` to select manually. `agent-orchestra run` asks for confirmation at each step. Other clients can use [MCP menus and confirmation forms](docs/install.md#终端网页和其他宿主).

### Test coverage

[CI on main](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) covers Windows, macOS 15 Intel and Ubuntu with Python 3.10 and 3.13. All six jobs check installation, reinstallation, 74 unit tests and offline packaging. Simulated review requests cover 12 MCP entry points across the 10 clients above. Python 3.13 also exercises the Antigravity SDK and the DSH question API. The Ubuntu 3.13 job adds browser interactions and the DSH plugin package.

The tests use synthetic messages and local services. **They do not sign in to every desktop client or make billable calls.** The headless Antigravity SDK cancelled the outgoing request at confirmation. The mock reviewer received zero requests. A separate test client approved one send. [Evidence and reproduction steps](docs/verification.md)

## External service usage

**Usage** at the top right covers only calls to external services. The annual heatmap shows today’s local date and totals by default. Hover over any date for details, then move away to return to today. Choose **Today** for today’s call counts and model shares. **Last 7 days** and **Last 30 days** show daily trends and model shares for the selected period. Annual totals stay the same.

The area chart plots the total tokens reported by external services each day. The smooth curve passes through each daily total. Hover, tap, or use the left and right arrow keys to inspect a date. A dashed amber line marks a day with recorded activity but no reported usage. The illustration uses sample data.

<picture>
  <source media="(max-width: 600px)" srcset="docs/analytics-en-mobile.png">
  <img src="docs/analytics-en.png" width="100%" alt="Annual heatmap, 30-day trend and model share. Calls with and without reported token usage are counted separately.">
</picture>

[7 days with daily details](docs/orchestra-usage-en.png) · [30 days](docs/analytics-en.png) · [Mobile view](docs/orchestra-usage-en-mobile.png)

**When does usage update?** Requests start as pending and enter the totals when they finish. The visible page checks every 10 seconds by default. You can refresh manually. Daily details separate each provider from its model, such as `Ark / deepseek-v4-1-flash-261214`.

**Why is it empty?** A fresh install or a session using only the host can have no records. Calls with missing token counts still count as calls. Previous chats and provider invoices are never imported automatically. Check your provider for host usage, balances and full invoices. [Coverage and cleanup](docs/install.md#本机统计)

## Privacy and help

- External services receive the content needed for their step. Tasks and connection tests may incur charges. A failed call does not switch billing routes automatically.
- The official clients manage subscription sign-in. Keep local settings links, keys, raw configuration and usage databases private. See [data and permissions](docs/install.md#数据与权限).
- [Troubleshooting](docs/install.md#第一次打开) · [Migration and rollback](docs/install.md#迁移与回滚) · [Disable or uninstall](docs/install.md#停用与卸载) · [Cross-platform design](docs/portable-design.md)
- Maintained by [Icecube-Ss](https://github.com/Icecube-Ss). Ask general questions in [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues), submit code and documentation through a [pull request](CONTRIBUTING.md) and [report sensitive matters privately](SECURITY.md).

## Commercial use and license

The source is published under the [Agent Orchestra Non-Commercial Use License 1.0](LICENSE). It permits personal learning, non-commercial teaching, research and community exchange under its terms. Distributions must retain the copyright notice and full license and identify changes.

**Commercial use requires prior written permission from the author.** For internal business use, commercial integration, paid services or client deliveries, contact [johnicessss@gmail.com](mailto:johnicessss@gmail.com) with your organization or name, version, intended use and scope.
