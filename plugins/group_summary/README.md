# 群聊总结

v0.1.0 · 需要 SoulBot v2.8.0+。

读取当前群 OneBot 扩展聊天记录，按 count 与 style 生成 Markdown 摘要和可选图片。

count 1—100，style 最多 200 字，render 默认 true。连接端须支持 get_group_msg_history；不提供完整群历史保证，无本地缓存回退。超过输入预算或空白消息会省略并披露数量，渲染失败保留文本草稿。

在插件市场安装、核对来源并由管理员启用；工具最终权限遵循宿主设置。输出是工具结果或媒体引用，sent=false 表示没有确认 QQ 已发送。

依赖与开发细节见 [开发文档](../../docs/FEATURE_DEVELOPMENT.md) 和 [SDK 规范](../../PLUGIN_SPEC.md)。运行状态仅写私有 data/plugins/<id>/，不写入源包。

发布范围：开发阶段曾运行隔离回归；按用户要求停止最终检查，当前版本的后续改动未重新测试。真实 QQ/远程平台及当前 macOS Chromium 最终业务验收尚未完成。
