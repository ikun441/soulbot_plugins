# SoulBot 插件仓库

用于 SoulBot 的单文件夹插件与市场索引。插件开发契约见 [PLUGIN_SPEC.md](PLUGIN_SPEC.md)，新增功能需求及宿主接口开发方案见 [docs/FEATURE_DEVELOPMENT.md](docs/FEATURE_DEVELOPMENT.md)。

## 已发布插件

| 插件 | 版本 | 宿主要求 | 功能 |
| --- | --- | --- | --- |
| [第三方服务托管](plugins/service_host/README.md) | v0.2.0 | SoulBot v2.0.4+ | NapCat、ComfyUI、meme-generator、本地 TTS/LLM 与自定义服务的官方下载、源码解压、配置引导、启动、停止、重启、状态、详情和脱敏日志 |

在 SoulBot“插件市场”刷新索引并安装，核对来源后启用。服务不会随安装自动启动，实际启动须管理员保存配置并确认。

每个插件放在 `plugins/<插件ID>/`，必须包含 `config.yaml` 与 `plugin.py`。插件名称、作者、版本和功能说明分别来自 `define.name`、`define.author`、`define.version`、`define.info`。管理台根据参数声明显示配置表单。

插件仓库回归测试可在 SoulBot 主仓库的 Python 3.11–3.13 环境中运行：`PYTHONPATH=/path/to/SoulBot python -m pytest -q`。

## 仓库版本 v0.2.1 - 2026-12-13

- 新增所需插件功能的开发方案，明确当前 SDK 边界、宿主接口需求、权限与隐私约束及验收清单。
- 本版本仅包含开发文档；可安装的服务托管插件仍为 v0.2.0，未发布新的运行时功能包。
- 插件仓库 pytest 21 项通过；版本与索引文件 SHA-256 核验通过。

市场从本仓库 `index.json` 读取目录；不会读取 GitHub Token 管理页面。任何令牌、API Key、用户配置、聊天记录或运行缓存均不得上传。

```text
soulbot_plugins/
├── README.md
├── PLUGIN_SPEC.md
├── index.json
└── plugins/
    └── service_host/
        ├── config.yaml
        ├── plugin.py
        ├── README.md
        └── LICENSE
```

本仓库只发布源代码，不包含上游程序、模型文件或运行数据。安装、启用和权限授权分开执行；刷新市场目录不会执行 Python 代码。


## v0.2.0 验证记录（2026-11-04）

- 主程序与插件合计 504 项 Python 回归通过，覆盖固定提交下载、原生包选择、摘要复核、危险重定向拦截、目录穿越、取消清理和中断恢复。
- 本地管理 API 的 NapCat、ComfyUI、meme-generator、Kokoro-FastAPI、Ollama 五类引导均通过；浏览器可显示新版引导。
- 真实下载 MemeCrafters/meme-generator v0.1.14 源码，固定提交 f5ee44f6a3e134b9ac54032f97eab788d6454e3c，324863147 字节，SHA-256 为 a535119b0388a31deb5d8ca34a0f1e735947e45d995d60f1cc52a0023bda7f80；安全解压与后续配置引导通过。没有执行下载内容或安装模型。
- 下载不等同于第三方软件已经完成安装和业务验收；GPU 依赖、模型、QQ 登录及原生安装包仍按对应平台引导准备。
