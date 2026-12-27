# 参与 Agent Orchestra

[返回首页](README.md) · [跨平台设计](docs/portable-design.md) · [测试记录](docs/verification.md) · [许可](LICENSE)

## 反馈问题

在 [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues) 中说明系统、Python 版本、宿主、使用入口、复现步骤、预期和实际结果。遇到界面问题，请补充浏览器、窗口宽度和主题。功能建议请附一个具体任务场景。

请用虚构数据复现。不要公开密钥、登录信息、对话内容、个人路径、未脱敏截图或本机数据库。敏感问题请按[私下报告指南](SECURITY.md)处理。

## 本地验证

在项目根目录使用 Python 3.10 或更新版本。Windows 测试环境需安装 `pywin32`。建议使用独立虚拟环境。

```sh
python -B -X utf8 tests/install_smoke.py
python -B -X utf8 -m unittest discover -s tests -p "test_*.py"
```

修改编辑器、用量或离线页面时，请补充浏览器验证。这些测试在后台运行，不更新图集。

```sh
python -m pip install playwright
python -m playwright install chromium
python -B -X utf8 tests/usage_browser.py
python -B -X utf8 tests/task_fit_browser.py
python -B -X utf8 tests/host_browser.py
python -B -X utf8 tests/preview.py
```

### 验证客户端接入

修改消息钩子时，加入根会话、重复事件、来源不明、自动任务、取消、过期和范围变更的测试。使用临时主目录和本机模拟服务。不要上传厂商登录信息、用户配置或真实会话。

- Antigravity 使用 Python 3.13 安装 `google-antigravity==0.1.24` 后运行 `python -B -X utf8 tests/antigravity_host.py`。本机如有 `agy` 会额外检查临时插件的清单和加载状态。
- DSH 使用 Node.js 24 和 [工作流](.github/workflows/portable.yml)中的依赖版本。`AO_DSH_SDK` 指向临时 npm 安装前缀，运行 `python -B -X utf8 tests/dsh_host.py`。要另测安装包，请准备 pnpm，将 `AO_DSH_CLI` 指向 DSH 的 `lib/bin.js`，运行 `python -B -X utf8 tests/dsh_package.py`。测试仅操作临时 Web 配置。

## 更新图集

仅在需要更新文档图片时，使用安装了中文字体的环境运行 `python -B -X utf8 tools/capture_docs.py`。此命令会重建 `docs` 和 `docs/posters` 下的项目预览图。它在浏览器中拦截编辑器请求，使用固定日期和虚构数据，并直接打开两个独立的离线 HTML。版式见 [preview_frames.js](tools/preview_frames.js)。

检查两种 GitHub 主题下的图文可读性、标题、替代文本和相对链接。请勿提交与改动无关的字体差异、账号信息或本机配置。

## 提交 Pull Request

1. 从最新 `main` 创建分支。没有写入权限时请先 Fork 仓库，使用自己的分支提交 PR。
2. 一次解决一个问题。涉及服务接入时，覆盖用户取消、未确认、额度不足和计费渠道切换等适用情形。默认测试不调用真实模型。
3. 说明改动动机、影响范围、验证命令与结果，列出仍待验证的系统或宿主。界面改动请附脱敏截图。
4. 等待维护者审阅和合并。提交前请阅读[项目许可](LICENSE)，确保有权提交相关内容，注明第三方材料的来源和许可。

贡献者保留其作品的版权。若后续商业授权需要使用你的贡献，维护者须确认已获得相应的授权。
