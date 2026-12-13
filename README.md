# SoulBot 插件仓库

v0.3.0 · 2026-12-13

SoulBot 文件夹插件与固定摘要市场索引。八个新功能插件需要 SoulBot v2.8.0+，各包 v0.1.0；原第三方服务托管仍为 v0.2.0。

| 插件 | 功能 |
| --- | --- |
| [service_host](plugins/service_host/README.md) | 第三方服务下载、配置与管理员启停 |
| [global_memory_rag](plugins/global_memory_rag/README.md) | 宿主全局记忆检索与受审核策略控制的写入 |
| [cycle_state](plugins/cycle_state/README.md) | 虚构机器人周期提示及请求级情感参数 |
| [bathroom_scene](plugins/bathroom_scene/README.md) | 普通/紧急及可能没赶上的如厕场景 |
| [media_viewer](plugins/media_viewer/README.md) | QQ 图片/视频与受支持公开视频的画面理解 |
| [douyin_feed](plugins/douyin_feed/README.md) | 抖音公开视频候选搜索与分析 |
| [bilibili_feed](plugins/bilibili_feed/README.md) | 哔哩哔哩公开视频候选搜索与分析 |
| [quote_cards](plugins/quote_cards/README.md) | 自定义分类语录库、发言人头像卡片与表情归档 |
| [group_summary](plugins/group_summary/README.md) | OneBot 当前群历史摘要与 Markdown 图片 |

在 SoulBot 插件市场刷新、安装、核对来源后启用。两个浏览插件依赖 media_viewer，需先安装并启用依赖。图片/视频理解配置 vision，公开视频准备 FFmpeg；卡片功能按宿主说明准备 Chromium 和字体，搜索功能需启用搜索服务。

详见 [开发规范](PLUGIN_SPEC.md) 与 [已实现功能开发文档](docs/FEATURE_DEVELOPMENT.md)。每包包含 config.yaml、plugin.py、README.md 和 LICENSE，index.json 固定实际发布文件 SHA-256。

开发环境可使用相邻主仓库 Python 3.11—3.13 虚拟环境：

```bash
PYTHONPATH=../Soulbot ../Soulbot/.venv/bin/python -m pytest -q
```

开发阶段插件仓库有 81 项回归通过记录；最后阶段按用户要求不再检查或测试，新增头像/语录库及收尾改动没有重新验收。真实 QQ 群总结、远程平台完整业务及当前 macOS Chromium 卡片验收尚未完成。

只发布源代码；配置、密钥、聊天记录、Cookie、虚拟环境、模型与缓存不进入版本。Python 插件是受信任代码，宿主 SDK 权限控制不是操作系统沙箱。
