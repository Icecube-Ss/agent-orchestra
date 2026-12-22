# Agent Orchestra · 多模型协作中心

**谁来主导、谁来执行、谁来复核？** 在一张协作卡片里安排分工，再从用量统计页查看各模型的 Token 消耗。

[离线交互原型](docs/AgentOrchestra-20261222-Codex-V0.2.html) · [协作设置截图](docs/preview.png) · [统计页截图](docs/usage-tab.png) · [架构与验收](docs/architecture.md)

## 协作卡片图解

点击任意海报可放大查看。前八张介绍协作流程，最后两张展示内置浏览器和用量统计。

> **V0.2 离线预览** · 海报包含本机编辑器和设计示例。仓库中的 HTML 仅供演示，刷新即重置，不会修改真实配置或读取账户用量。

### 从常用组合开始

<p align="center">
  <a href="docs/posters/01-cover.png"><img src="docs/posters/01-cover.png" width="48%" alt="封面：Codex 主导，ZCode 执行，Antigravity 独立复核"></a>
  <a href="docs/posters/02-presets.png"><img src="docs/posters/02-presets.png" width="48%" alt="从常用卡片中选择本轮协作组合"></a>
</p>

### 安排分工，选择调用渠道

<p align="center">
  <a href="docs/posters/03-roles.png"><img src="docs/posters/03-roles.png" width="48%" alt="分别指定项目主导、实际执行和独立复核"></a>
  <a href="docs/posters/04-channels.png"><img src="docs/posters/04-channels.png" width="48%" alt="ZCode 订阅与 API Key 渠道配置"></a>
</p>

### 设置备选模型，预演额度不足

<p align="center">
  <a href="docs/posters/05-fallback.png"><img src="docs/posters/05-fallback.png" width="48%" alt="Antigravity 主备模型与思考强度"></a>
  <a href="docs/posters/06-simulation.png"><img src="docs/posters/06-simulation.png" width="48%" alt="模拟主模型额度不足时的调用路径"></a>
</p>

### 决定何时弹卡、在哪些项目弹卡

<p align="center">
  <a href="docs/posters/07-timing.png"><img src="docs/posters/07-timing.png" width="48%" alt="新会话、后续消息、排队与插话的弹卡时机"></a>
  <a href="docs/posters/08-scope.png"><img src="docs/posters/08-scope.png" width="48%" alt="按工作区和会话设置弹卡范围"></a>
</p>

### 在 Codex 里改设置、看用量

<p align="center">
  <a href="docs/orchestra-settings.png"><img src="docs/orchestra-settings.png" width="48%" alt="在 Codex 内置浏览器修改协作设置"></a>
  <a href="docs/orchestra-usage.png"><img src="docs/orchestra-usage.png" width="48%" alt="全部服务年度热力图、每日趋势和用量占比"></a>
</p>

## 试试这三个场景

下载 [HTML 文件](docs/AgentOrchestra-20261222-Codex-V0.2.html)，在浏览器中打开即可，无需安装插件或填写密钥。

1. **切换调用渠道**　在「服务与接入」中把 ZCode 从订阅切到 API Key。卡片分工保持不变，右侧预演会显示计费提示。
2. **模拟额度不足**　在「卡片分工」中选择 Antigravity 主模型额度不足，对比「固定默认模型」和「智能切换」的处理结果。
3. **查看全部服务用量**　点击右上角「用量统计」，用年度热力图找出活跃日期，再切换近 7 天或 30 天，比较各模型的趋势和占比。页面底部可查看单次协作示例。

## 界面交付

- 目标为 Codex 内置浏览器。顶部切换分工、服务和弹卡范围，左侧编辑，右侧预演。宽度不超过 760 px 时改为上下排列。按桌面 Web 交互设计，省略移动端模拟状态栏和底部标签栏。
- 跟随系统或手动选择浅色、深色。使用原生控件、可见键盘焦点、文字状态、动态读屏提示、最小 44 px 操作高度。无网络加载阶段。
- 覆盖单卡、单复核、角色冲突、无复核、渠道互斥、额度不足、范围继承及禁止弹卡。服务页仅用 ZCode 示范双渠道，模型与强度为示例。完整服务列表、多卡管理、真实授权、持久化和宿主接线留待实现。
- 设计稿与现有独立项目 agent-mode-card 分离。请勿把本目录当作正式插件或技能安装。


