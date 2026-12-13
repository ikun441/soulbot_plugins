# 全局记忆 RAG

v0.1.0 · 需要 SoulBot v2.8.0+。

调用宿主 memory_search 检索已审核全局记忆，并通过 memory_remember 提交受宿主策略控制的记忆候选。

需 memory 能力和宿主记忆策略授权；不内置向量数据库或 embedding 服务。

在插件市场安装、核对来源并由管理员启用；工具最终权限遵循宿主设置。输出是工具结果或媒体引用，sent=false 表示没有确认 QQ 已发送。

依赖与开发细节见 [开发文档](../../docs/FEATURE_DEVELOPMENT.md) 和 [SDK 规范](../../PLUGIN_SPEC.md)。运行状态仅写私有 data/plugins/<id>/，不写入源包。

发布范围：开发阶段曾运行隔离回归；按用户要求停止最终检查，当前版本的后续改动未重新测试。真实 QQ/远程平台及当前 macOS Chromium 最终业务验收尚未完成。
