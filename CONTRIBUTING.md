# 参与 Agent Orchestra

[返回项目首页](README.md) · [查看架构与验收方案](docs/architecture.md)

## 报告问题

请在 [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues) 中写明浏览器版本、窗口宽度、复现步骤、预期结果和实际结果。功能建议请描述具体协作场景和希望改变的行为。

只用模拟数据复现。请勿上传 API Key、登录令牌、真实对话、个人路径或未脱敏的截图。发现敏感信息时，请私下通知维护者，不要在 Issue 中粘贴原文。

## 本地验证

演示页可直接离线打开。自动化测试需要 Python、Playwright 和本机已安装的 Microsoft Edge。建议在虚拟环境中，从仓库根目录运行以下命令。

```sh
python -m pip install playwright
python tests/preview.py
```

测试覆盖桌面深色和窄屏浅色布局，并重新生成 `docs/preview.png` 和 `docs/usage-tab.png`。提交前检查图片差异，排除无关的系统字体变化。

## 提交改动

1. 从最新的 `main` 创建分支，每次集中解决一个问题。
2. 保持演示页可离线使用。涉及渠道或模型策略的改动，请同时检查失败路径和计费提示。
3. 在 Pull Request 中说明改动原因、验证结果和已知限制。界面变更请附脱敏截图，文档变更请核对相对链接和图片替代文本。

## 贡献与授权

提交前请阅读[项目许可](LICENSE)，确认你有权提交相关内容，并注明第三方材料的来源和许可。贡献者保留其作品的版权。若后续商业授权需要使用你的贡献，维护者须确认已获得相应的授权。
