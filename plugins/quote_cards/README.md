# 语录卡片

v0.1.0 · 需要 SoulBot v2.8.0+。

选择自定义分类语录、引用消息、直接文本或主题创作，生成带可选发言人头像的图片，并按设置保存表情库。

语录来源四选一：text、topic、from_library=true、from_reply=true。管理员操作 list_quotes/add_quote/delete_quote 管理私有语录库（最多 500 条）。引用/直接文本默认 include_avatar=true，优先回复目标头像；主题与库内条目保留来源署名。头像失败降级文字卡。归档需管理员 archive_enabled=true 且工具 archive=true。

在插件市场安装、核对来源并由管理员启用；工具最终权限遵循宿主设置。输出是工具结果或媒体引用，sent=false 表示没有确认 QQ 已发送。

依赖与开发细节见 [开发文档](../../docs/FEATURE_DEVELOPMENT.md) 和 [SDK 规范](../../PLUGIN_SPEC.md)。运行状态仅写私有 data/plugins/<id>/，不写入源包。

发布范围：开发阶段曾运行隔离回归；按用户要求停止最终检查，当前版本的后续改动未重新测试。真实 QQ/远程平台及当前 macOS Chromium 最终业务验收尚未完成。
