"""Fictional cycle state for the bot's character, injected in private chats only."""

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClearStartDate(Empty):
    confirm_word: Literal["clear"]


PHASES = {
    "paused": "已暂停",
    "not_configured": "尚未设置起始日",
    "not_started": "周期尚未开始",
    "menstrual": "经期（虚构角色设定）",
    "follicular": "卵泡期（虚构角色设定）",
    "ovulatory": "排卵期（虚构角色设定）",
    "luteal": "黄体期（虚构角色设定）",
    "cleared": "起始日已清除",
}
MOODS = {
    "menstrual": {"valence": -2, "energy": -2, "sociability": -1},
    "follicular": {"valence": 1, "energy": 1, "sociability": 1},
    "ovulatory": {"valence": 1, "energy": 2, "sociability": 2},
    "luteal": {"valence": 0, "energy": -1, "sociability": 0},
}


def _parse_date(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _state(params, cleared_date, today=None):
    today = today or date.today()
    if not params.get("enabled", False):
        return {"phase": "paused", "cycle_day": None, "start_date": None}

    start = params.get("start_date", "")
    parsed = _parse_date(start)
    if parsed is None:
        return {"phase": "not_configured", "cycle_day": None, "start_date": None}
    if cleared_date == start:
        return {"phase": "cleared", "cycle_day": None, "start_date": None}
    elapsed = (today - parsed).days
    if elapsed < 0:
        return {"phase": "not_started", "cycle_day": None, "start_date": start}

    cycle_days = params.get("cycle_days", 28)
    period_days = params.get("period_days", 5)
    cycle_day = elapsed % cycle_days + 1
    ovulation_day = max(period_days + 1, cycle_days // 2)
    if cycle_day <= period_days:
        phase = "menstrual"
    elif cycle_day < ovulation_day:
        phase = "follicular"
    elif cycle_day == ovulation_day:
        phase = "ovulatory"
    else:
        phase = "luteal"
    return {"phase": phase, "cycle_day": cycle_day, "start_date": start}


def register(api):
    marker = "cycle_start_cleared.json"

    def cleared_start_date():
        path = Path(api.data_directory) / marker
        if path.is_symlink():
            raise ValueError("角色状态文件不能使用符号链接")
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError):
            return None
        value = saved.get("start_date") if type(saved) is dict else None
        return value if _parse_date(value) else None

    def snapshot():
        return _state(api.params, cleared_start_date())

    async def prompt_context(context):
        if not getattr(context, "is_private", False):
            return None
        state = snapshot()
        phase = state["phase"]
        if phase not in MOODS:
            return None
        return {
            "prompt": (
                "当前是虚构机器人角色的周期设定："
                f"{PHASES[phase]}，模拟周期第 {state['cycle_day']} 天。"
                "这是角色扮演状态，不是用户健康信息或医学判断；请自然、克制地体现，不要声称真实症状。"
            ),
            "emotion": dict(MOODS[phase]),
        }

    api.prompt_context(prompt_context, timeout=0.1, max_length=220)

    async def inspect_cycle(args):
        del args
        state = snapshot()
        return {
            "message": PHASES[state["phase"]],
            "phase": state["phase"],
            "phase_label": PHASES[state["phase"]],
            "cycle_day": state["cycle_day"],
            "fictional_role_state": True,
            "medical_assessment": False,
        }

    async def clear_cycle_start(args):
        del args
        current = api.params.get("start_date", "")
        if not _parse_date(current):
            raise ValueError("没有有效的角色模拟起始日可清除")
        path = Path(api.data_directory) / marker
        if path.is_symlink():
            raise ValueError("角色状态文件不能使用符号链接")
        path.write_text(
            json.dumps({"start_date": current}, ensure_ascii=False), encoding="utf-8"
        )
        path.chmod(0o600)
        return {
            "message": "已清除当前虚构角色周期起始日。设置新的起始日后即可重新启用模拟。",
            "cleared": True,
        }

    api.admin_action(
        name="inspect_cycle",
        label="检查角色周期阶段",
        description="只读检查管理员配置的虚构机器人角色周期阶段；不读取或保存用户健康信息。",
        schema=Empty,
        handler=inspect_cycle,
        mutating=False,
        timeout=5,
    )
    api.admin_action(
        name="clear_cycle_start",
        label="清除角色周期起始日",
        description="清除当前虚构角色周期起始日并暂停模拟；须由管理员确认。",
        schema=ClearStartDate,
        handler=clear_cycle_start,
        mutating=True,
        timeout=5,
    )
