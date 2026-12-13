"""User-invoked, text-only bathroom scene replies."""

from typing import Literal

import secrets

from pydantic import BaseModel, ConfigDict


class BathroomSceneArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    urgency: Literal["normal", "urgent"]
    mode: Literal["roleplay", "companion"] = "roleplay"
    outcome: Literal["auto", "made_it", "too_late"] = "auto"


_REPLIES = {
    "playful": {
        "normal": "先暂停聊天，去洗手间办正事吧，回来我们再继续。",
        "urgent": "警报拉响了！先冲最近的洗手间，聊天我这边按暂停，回来再说。",
    },
    "gentle": {
        "normal": "慢慢来，先找个舒服的洗手间处理一下，我会在这里等你回来。",
        "urgent": "别硬撑，先尽快去最近的洗手间，我等你回来再继续聊。",
    },
    "direct": {
        "normal": "先去洗手间处理一下，之后再回来继续聊。",
        "urgent": "现在就去最近的洗手间，先处理好再继续聊。",
    },
}

_SCENES = {
    "playful": {
        "normal": "我先溜去洗手间蹲一会儿，聊天按个暂停键，洗好手就回来！",
        "made_it": "不行不行，快憋不住了——冲！呼，还好赶上了……等我收拾好、洗完手就回来。",
        "too_late": "糟糕，还是没憋住……先别笑我，我得赶紧去洗手间清理一下、换好衣服，洗完手再回来。",
    },
    "gentle": {
        "normal": "我需要去一趟洗手间，稍等我一会儿，洗好手就回来陪你。",
        "made_it": "我有点憋不住了，先去洗手间。还好及时赶到了，等我处理好就回来。",
        "too_late": "还是来不及了，有点尴尬……我先去清理、换洗，处理好后再回来。",
    },
    "direct": {
        "normal": "我先去洗手间，洗完手回来继续。",
        "made_it": "快憋不住了，我先跑一趟。赶上了，处理好就回来。",
        "too_late": "没憋住。我先清理、换洗，之后再聊。",
    },
}


def register(api):
    async def bathroom_scene(args, context):
        del context
        tone = api.params.get("tone", "playful")
        if tone not in _REPLIES:
            tone = "playful"
        outcome = "normal" if args.urgency == "normal" else args.outcome
        if outcome == "auto":
            chance = api.params.get("accident_chance", 25)
            if type(chance) is not int or not 0 <= chance <= 100:
                chance = 25
            outcome = "too_late" if secrets.randbelow(100) < chance else "made_it"
        return {
            "message": (
                _SCENES[tone][outcome] if args.mode == "roleplay" else _REPLIES[tone][args.urgency]
            ),
            "urgency": args.urgency,
            "mode": args.mode,
            "outcome": outcome if args.mode == "roleplay" else "companion",
            "sent": False,
        }

    api.tool(
        name="bathroom_scene",
        description=(
            "用户请求机器人洗手间场景时，生成普通或紧急的虚构角色文本；紧急场景可能来不及。"
            "也支持 companion 模式陪伴用户。只在用户开启话题时使用。"
            "只返回文本，不发送消息、不收集身体状况。"
        ),
        schema=BathroomSceneArgs,
        handler=bathroom_scene,
        permission="auto",
        timeout=5,
        max_calls=2,
    )
