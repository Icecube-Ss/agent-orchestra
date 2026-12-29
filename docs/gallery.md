# Agent Orchestra 功能图集

[返回首页](../README.md) · [安装与使用](install.md) · [服务与渠道](#服务与渠道) · [模型与额度](#模型与额度) · [时机与范围](#时机与范围) · [用量统计](#用量统计) · [离线预演](#离线预演)

协作设置图使用示例配置，用量概览图使用模拟数据。「三家外部服务实测」单独列出经脱敏的个人记录和人工核对的套餐额度。分步说明图为便于阅读重新排版，设置全览、选项预览、主备模型对照和用量概览取自 V0.4.1 本机编辑器。点击图片可放大。

## 一次代码复核

假设要修改一段导出逻辑。让 Codex 负责判断需求和修改代码，ZCode 只检查结果。先看预览，确认服务、模型和分工。

![本轮由 Codex 主导并执行，ZCode 独立复核。调用预览不会发起请求。](posters/01-cover.png)

### 保存常用组合

为不同任务保存不同分工。停用一个选项会保留配置，重新启用后还能继续用。

![卡片选项列表。第二张是代码开发与独立复核，其他任务可选方案评审或多方复核。](posters/02-presets.png)

<details>
<summary>查看「选项预览」中的卡片顺序与分工</summary>

点击列表上方的「选项预览」，可在保存前检查哪些选项会出现在协作卡里。下方的分工只列服务商名称，未选复核方时会注明「未安排独立复核」。预览不会调用外部模型。

![卡片草稿预览。只列出当前启用并且可用的选项。](option-preview.png)

</details>

### 批量删除选项

勾选卡片名称右侧的复选框。右下角的「删除所选」会随勾选数量更新，第一项无法删除。确认后仍需保存才生效。

[![选中三项后，右下角显示删除所选。列表上方展示本次保存的剩余容量。](card-selection.png)](confirm-selection.png)

[查看确认时列出的三项](confirm-selection.png) · [保存范围与容量](install.md#预览与保存)

### 分配角色

只启用一个外部服务，且主导和执行由不同方负责时，默认由主导方复核。例如，Antigravity 主导、Codex CLI 执行，执行成功后由 Antigravity 复核结果。若主导方是外部服务，复核会多发一次请求，需另行确认，可能计费。

执行方交付后，状态为「待复核」。原主导方需要核对交付结果，给出「通过」或「需修改」的结论和依据。没有收到有效结论时，复核仍未完成。

![Antigravity 主导、Codex CLI 执行时的主导方复核说明和实际分工](lead-review.png)

主导方复核不计为独立复核。主导与执行由同一方负责，或启用了多个外部服务时，仍可选择其他参与方独立复核，支持多选。

![项目主导与实际执行均为 Codex，独立复核使用 ZCode 默认模型。](posters/03-roles.png)

## 服务与渠道

[查看三种服务状态](service-sign-in.png)。未配置的服务只显示「未配置」。配置后，登录方式旁会显示「未启用」或「已启用」。详情区会区分当前会话和独立调用。「恢复默认」可补回移除的内置入口。[互换主备模型、管理模型候选](install.md#管理模型候选)。

切换标签页只改变正在查看的配置。下图中，OpenAI 正通过订阅登录调用。打开 API Key 标签后，点「切换到 API Key」并保存才会更换渠道。此时「停用服务」仍针对已启用的订阅渠道，确认停用会删除关联卡片。

![已启用订阅登录，查看 API Key 配置时可切换渠道或停用当前服务。](active-channel.png)

![ZCode 订阅与 API Key 共用一个服务入口，示例中启用了订阅。](posters/04-channels.png)

<details>
<summary><strong>核对 API Key 和存储位置</strong> · 查看 Ark 设置示例</summary>

输入后点眼睛可短暂显示本次输入。下方分别显示模型配置文件和系统凭据库条目。截图使用示例路径和虚构的输入内容。

![Ark 的 API Key 输入框右侧有可见性按钮。下方列出模型配置路径和 Windows 凭据管理器中的条目名称。](key-and-location.png)

</details>

<details>
<summary><strong>添加外部服务</strong> · 查看官方目录和自定义 API 入口</summary>

选择官方目录里的服务，或在「自定义模型 API」里填写服务 ID、显示名称、协议和基础地址。可手动添加模型，也可从信任的服务获取模型列表。创建后需另行启用。[接入与删除说明](install.md#管理外部服务)

![添加外部服务对话框。支持 OpenAI Chat Completions、Anthropic Messages 和 Gemini generateContent。](external.png)

</details>

### 三家外部服务实测

本机记录中，Antigravity 成功调用 2 次，ZCode 成功调用 1 次。阿里云百炼仅验证了连接，未验证完整任务。**套餐额度由我在各服务商后台手动核对。Agent Orchestra 不读取套餐余额。** 图中已移除账号和时间信息。

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="service-check-zh-mobile.png">
    <img src="service-check-zh.png" width="100%" alt="本机调用成功记录与手动核对的服务商额度。Antigravity 成功 2 次，ZCode 成功 1 次，百炼仅通过连接测试。">
  </picture>
</p>

## 模型与额度

Antigravity 的主备模型需要分属不同额度组。ZCode 订阅共享资源池，达到上限后停止调用，不自动改用密钥。

![示例中分别为 Claude 和 Gemini 选择了默认与备选思考强度。](posters/05-fallback.png)

### 智能调用

同一张由 Codex 主导、百炼执行的卡片，主模型为 `qwen4-max`，备选为 `glm-5.4`。选择「文档编写」时主模型得分 82.4，备选 78.9。改为「代码修复」后分别为 58.3 和 64.7，选中备选。下图来自临时配置，预演未调用模型。[查看权重和限制](install.md#智能调用)

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="task-fit-mobile.png">
    <img src="task-fit.png" width="100%" alt="主备模型各自的六维能力图。桌面截图预演代码修复并选择 GLM-5.4，移动截图预演文档编写并选择 Qwen4-Max。">
  </picture>
</p>

### 预演额度不足

勾选「模拟默认模型额度用尽」检查备用路径。智能切换只在明确报告额度不足且满足条件时重试一次，下一次任务仍从默认模型开始。

![模拟主模型额度不足后，Antigravity 复核步骤显示 Gemini 备选模型。](posters/06-simulation.png)

### 按模型策略显示名称

同一张卡片中，让百炼执行、Ark 复核。为两个角色分别切换模型策略后，自动生成的卡片名称会随之更新。

| 模型策略 | 执行 | 复核 | 查看截图 |
| --- | --- | --- | --- |
| 固定默认模型 | AliBailian Qwen4 | Ark DeepSeek | [切换前](card-models-default.png) |
| 固定备选模型 | AliBailian DeepSeek | Ark Doubao | [切换后](card-models-backup.png) |

例如，`deepseek-v4.1-flash` 在卡片上简写为 DeepSeek。「调用预览」的执行和复核两行左侧只列服务名「AliBailian」和「Ark」，右侧保留完整型号与思考强度。

![切到备选模型后，百炼使用 DeepSeek 执行，Ark 使用 Doubao 复核。左下角按服务与型号分栏展示。](card-models-backup.png)

## 时机与范围

Codex 默认在新会话首条消息和空闲后的后续请求时询问。排队消息出队、执行中插话可以分开设置。

![前两项时机默认开启，排队消息和执行中插话默认关闭。](posters/07-timing.png)

### 按工作区或会话设置例外

「继承」会跟随上一级。若某个会话单独设为「不弹卡」，它所在的工作区允许弹卡时，这个会话仍会跳过。

![全局允许弹卡，阅读器和文档站继承默认值，个人实验工作区单独关闭。](posters/08-scope.png)

<details>
<summary><strong>协作设置全览</strong> · 查看示例卡片及模型策略</summary>

安装会话规则后，在 Codex 新会话输入 **打开协作卡片设置**。宽屏时「调用预览」位于卡片列表下方，窄屏时移到角色设置下方。

![本机设置分栏示意。上方默认展开弹卡范围和服务设置，下方选择并编辑卡片。](orchestra-settings.png)

</details>

## 用量统计

年度热力图下方的波浪图展示外部服务每天报告的 Token 总量。悬停、轻触或用左右方向键查看当天数值。橙色虚线标出有调用记录却没有用量数据的日期。圆环展示同一时段的模型占比。切换周期后，同一模型保留原来的颜色。选择「今天」可查看当天的调用次数和模型占比。下图为近 7 天，也可查看 [30 天示例](analytics.png)。

<picture>
  <source media="(max-width: 600px)" srcset="orchestra-usage-mobile.png">
  <img src="orchestra-usage.png" width="100%" alt="近 7 天每日已报告 Token 波浪图、年度热力图与模型占比。所有数字均为模拟数据。">
</picture>

## 离线预演

下载 [V0.4 单文件预演](OrchestraLab-20261222-Codex-V0.4.html)，在本机浏览器打开。可以修改消息来源或模拟服务不可用，观察卡片列表如何变化。所有操作仅用于演示。

![V0.4 离线预演。左侧选择协作卡，右侧查看各步骤、调用渠道与交互方式。](lab.png)

<details>
<summary>历史版本 · V0.2 离线原型与模拟统计</summary>

[下载 V0.2 HTML](AgentOrchestra-20261222-Codex-V0.2.html) 后离线打开。示例只在当前页面生效，刷新重置。

![V0.2 历史演示的协作设置和本轮预演。](preview.png)

![V0.2 历史演示的用量统计，使用内置示例数据。](usage-tab.png)

</details>

[返回图集顶部](#agent-orchestra-功能图集) · [返回首页](../README.md)
