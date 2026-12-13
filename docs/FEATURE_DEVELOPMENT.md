# SoulBot v2.8.0 / 插件仓库 v0.3.0 开发文档

本文描述已实现接口与八个 v0.1.0 插件。运行环境 Python 3.11—3.13；宿主依赖由 requirements/pyproject 安装，固定 yt-dlp==2026.12.12。FFmpeg 需在 PATH；HTML 卡片用宿主项目内 Chromium 和校验字体。搜索、文本模型、vision 与 OneBot 在管理台配置。

## 安装和调用路径

管理员在市场安装包、核对来源并启用。media_viewer 必须先于 douyin_feed/bilibili_feed 启用。模型工具名为 plugin_<插件ID>__<工具名>，经过参数 Schema、宿主工具权限、次数、超时和会话权限；工具产物交由 QQ 执行器发送，插件不伪造平台成功。

```yaml
api_version: 1
define:
  name: 图片与视频理解
  author: ikun441
  version: v0.1.0
  info: 理解当前消息或支持的平台视频
capabilities: [media]
requires: []
parameters: {}
config: {}
```

capabilities 可选项：memory/search/prompt_context/group_history/text_generation/render/emoji/media。requires 为已安装插件 ID 列表。启用和工具调用复核依赖与摘要，重启按依赖顺序恢复，缺失、禁用、变化或循环依赖会阻止使用。依赖不自动下载或执行任意包。

## 宿主 SDK

每个异步服务的第一个参数都是服务端 ToolContext。事件 scope 必须匹配，插件及当前 QQ 访问权限必须仍然有效。

| 方法 | 参数与行为 |
| --- | --- |
| memory_search(context, query='', limit=10) | memory；query<=200，limit 1—20；只返回宿主策略可用的已审核全局记忆 |
| memory_remember(context, content, kind='person', importance=3, confidence=0.8, expires_in_days=365) | memory；正文 1—1000，importance 1—5，confidence 0—1，天数 1—3650；由宿主决定候选/生效状态 |
| group_history(context, count=50) | group_history；当前群 1—100 条，OneBot get_group_msg_history 扩展，不支持时明确报错 |
| generate_text(context, prompt, system='', max_chars=6000) | text_generation；prompt<=24000，system<=4000，max_chars 1—12000；禁用工具和隐式记忆，资料作为不可信引用 |
| render_card(context, card, archive_category=None, speaker=None) | render；固定 note/quote/list/markdown 模板；归档另需 emoji；返回 media 引用 |
| public_search(context, query, limit=5) | search；query 1—200，limit 1—10，复用已配置搜索与用量记账 |
| browse_media(context, platform, query='', limit=3) | search；douyin/bilibili，query<=120，limit 1—5，返回公开链接与摘要 |
| inspect_media(context, source='', question=...) | media；source<=2048、问题<=500；显式来源优先，否则取当前 QQ 附件；必须有可用 vision 模型 |

CardRequest 字段 template/theme/title/body/items/footer；主题 pink/lilac/mint，标题最多 80、footer 最多 100。普通正文最多 1200，Markdown 正文最多 12000。Markdown 只支持安全子集（标题、无序列表、粗体、行内代码和段落），不执行 HTML、脚本、外部图片或 CSS。

render_card(..., speaker='auto') 仅支持 quote。auto 优先被回复消息发言人，否则当前发言人；current 和 reply 显式选择对应身份。身份来自 OneBot 事件，头像仅从固定 QQ 公共头像服务下载，最多 2MiB，经图片校验后 Pillow 合成；浏览器不因头像获取网络权限。归档与媒体引用使用同一成品。返回 speaker.user_id/name/source/included；头像不可用时 included=false 并附降级说明。调用者不能指定任意头像网址或本地路径。

api.prompt_context(async_handler, timeout=0.25, max_length=300) 仅允许声明 prompt_context 能力的插件注册，最多四个回调，超时 0.01—2 秒，单回调 max_length 1—2000。结果由宿主限制后进入当前私聊请求，不持久修改全局情感。cycle_state 给出回调实现示例。

## 八个插件的实现

- global_memory_rag：包装宿主全局记忆，不自建向量库；查询、写入及审核策略均沿用宿主。
- cycle_state：虚构机器人周期模拟，默认关闭、管理员启用、私聊提示注入，请求级 valence/energy/sociability 增量；可查看/清除。
- bathroom_scene：角色扮演 mode 默认 roleplay；urgency normal/urgent，outcome auto/made_it/too_late，管理员 accident_chance 默认 25（0—100），可切 companion。
- media_viewer：处理当前图片/视频或显式平台链接，最多采样前 24 秒，无音轨转写。下载和片段限制 32MiB，临时下载阈值 64MiB，下载 50 秒，解码 12 秒及拼图上限 8MiB；取消/失败清理子进程。外部站点和 CDN 请求仍受 yt-dlp 实现与平台限制。
- douyin_feed/bilibili_feed：公开搜索候选，不是官方推荐接口；空 query 搜索热门视频，依赖 media_viewer 分析。
- quote_cards：text/topic/from_library/from_reply 四选一，自定义 category/kind；管理员 list_quotes/add_quote/delete_quote 管理私有 quotes.json（500 条以内、2MB以内，原子写入）。引用/直接文本默认附发言人头像；主题生成及无可验证 QQ 身份的库内语录保留来源署名。archive 需管理员 archive_enabled 且本次明确请求。
- group_summary：count 1—100、style 最多 200，读取当前 OneBot 实际可读记录，无本地缓存回退或完整历史保证。JSON 输入预算 21000 字，输出披露纳入/省略数量；render 默认开启，渲染失败仍保留文本草稿。

## 开发环境与发布

从插件仓库可使用相邻主仓库环境运行隔离测试：

```bash
PYTHONPATH=../Soulbot ../Soulbot/.venv/bin/python -m pytest -q
```

插件入口是同步 register(api)，工具处理器异步；可用 api.admin_action 注册管理员操作、api.data_directory 保存私有状态、api.on_close 注册清理。不要把状态写回源包，不提交密钥、聊天记录、模型、Cookie 或环境。Python 插件为受信任代码，SDK 不是 OS 沙箱。

发布时版本来自每包 define.version，index.json 列出实际发布源码、说明及许可证的 SHA-256；用户安装固定提交并校验文件，不执行下载内容。主仓库版本 v2.8.0、仓库版本 v0.3.0，新插件均 v0.1.0，service_host 保持 v0.2.0。

本次验证范围：开发阶段主程序 790 项、插件 81 项回归通过，另有视频处理 13 项专项及真实 FFmpeg 1/10/26 秒片段通过。随后按用户要求停止检查/测试，头像、语录库与发布收尾未重新验收。当前 macOS Chromium 启动受阻，最终中文 Markdown/头像图端到端未完成，也未完成真实 QQ 群总结或远程平台完整业务实测。
