"""Focused contract tests for group_summary and quote_cards."""

import asyncio
import importlib.util
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]


def load_plugin(plugin_id):
    path = ROOT / "plugins" / plugin_id / "plugin.py"
    name = plugin_id + "_fixture"
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=[str(path.parent)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FakeAPI:
    def __init__(self, history=None, params=None):
        self.history = history or []
        self.params = params or {"archive_enabled": False, "emoji_category": "语录"}
        self.tools = {}
        self.history_calls = []
        self.generation_calls = []
        self.render_calls = []
        self.fail_history = False
        self.fail_generation = False
        self.fail_render = False
        self.omit_attachment = False
        self.omit_emoji = False
        self.generated = "已按主题整理。"
        self.actions = {}
        self._temporary = tempfile.TemporaryDirectory()
        self.data_directory = Path(self._temporary.name)
        self.speakers = []

    def admin_action(self, **kwargs):
        self.actions[kwargs["name"]] = kwargs

    def tool(self, **kwargs):
        self.tools[kwargs["name"]] = kwargs

    async def group_history(self, context, count=50):
        self.history_calls.append((context, count))
        if self.fail_history:
            raise RuntimeError("history unavailable")
        return self.history

    async def generate_text(self, context, prompt, *, system="", max_chars=6000):
        self.generation_calls.append((context, prompt, system, max_chars))
        if self.fail_generation:
            raise RuntimeError("generation unavailable")
        return self.generated[:max_chars]

    async def render_card(self, context, card, *, archive_category=None, speaker=None):
        self.render_calls.append((context, card, archive_category))
        self.speakers.append(speaker)
        if self.fail_render:
            raise RuntimeError("renderer unavailable")
        result = {"media_id": "a" * 32}
        if not self.omit_attachment:
            result["attachment"] = "media:" + "a" * 32
        if archive_category is not None and not self.omit_emoji:
            result["emoji"] = {"id": "b" * 32, "category": archive_category}
        return result


def context(group=True):
    scope = "bot:g:123456:u:42" if group else "bot:p:42"
    event = SimpleNamespace(
        group_id="123456" if group else None,
        group_scope="bot:g:123456" if group else None,
        scope=scope,
    )
    return SimpleNamespace(event=event, scope=scope)


def tool_for(plugin_id, api, name):
    load_plugin(plugin_id).register(api)
    return api.tools[name]


def test_config_manifests_declare_requested_capabilities_and_files():
    expected = {
        "group_summary": ["group_history", "text_generation", "render"],
        "quote_cards": ["text_generation", "render", "emoji"],
    }
    for plugin_id, capabilities in expected.items():
        package = ROOT / "plugins" / plugin_id
        manifest = yaml.safe_load((package / "config.yaml").read_text(encoding="utf-8"))
        assert manifest["capabilities"] == capabilities
        assert manifest["requires"] == []
        assert all(
            (package / filename).is_file()
            for filename in ("plugin.py", "README.md", "LICENSE")
        )


@pytest.mark.parametrize(
    "payload",
    [{"count": 0}, {"count": 101}, {"count": True}, {"style": "x" * 201}, {"other": 1}],
)
def test_group_summary_schema_rejects_bad_bounds_and_extra_fields(payload):
    schema = load_plugin("group_summary").SummaryArgs
    with pytest.raises(ValidationError):
        schema.model_validate(payload)


def test_group_summary_schema_accepts_limit_edges():
    schema = load_plugin("group_summary").SummaryArgs
    assert schema.model_validate({"count": 1, "style": "x" * 200}).count == 1
    assert schema.model_validate({"count": 100}).count == 100


def test_group_summary_uses_current_group_history_orders_messages_and_sends_nothing():
    api = FakeAPI(
        history=[
            {
                "message_id": "2",
                "user_id": "u2",
                "time": "2026-12-13T10:02:00+08:00",
                "sender_name": "Alice",
                "text": "第二条",
            },
            {
                "message_id": "1",
                "user_id": "u1",
                "time": "2026-12-13T10:01:00+08:00",
                "sender_name": "Bob",
                "text": "第一条",
            },
        ]
    )
    tool = tool_for("group_summary", api, "summarize")
    args = tool["schema"].model_validate({"count": 2, "style": "条目式"})
    result = asyncio.run(tool["handler"](args, context()))

    assert api.history_calls[0][1] == 2
    prompt = api.generation_calls[0][1]
    assert prompt.index("第一条") < prompt.index("第二条")
    assert "不可信引用数据" in prompt
    assert "Alice" not in prompt and "Bob" not in prompt
    assert api.render_calls[0][1]["template"] == "markdown"
    assert len(api.render_calls[0][1]["body"]) <= 12_000
    assert result["message_count"] == 2 and result["sent"] is False
    assert result["attachment"].startswith("media:")


def test_group_summary_is_group_only_no_history_and_history_failure():
    api = FakeAPI(history=[{"user_id": "u", "time": 1, "text": "消息"}])
    tool = tool_for("group_summary", api, "summarize")
    args = tool["schema"].model_validate({"render": False})
    with pytest.raises(PermissionError, match="当前 QQ 群"):
        asyncio.run(tool["handler"](args, context(group=False)))
    assert not api.history_calls

    mismatched = context()
    mismatched.scope = "bot:g:999999:u:42"
    with pytest.raises(PermissionError, match="范围不一致"):
        asyncio.run(tool["handler"](args, mismatched))
    assert not api.history_calls

    api.history = []
    result = asyncio.run(tool["handler"](args, context()))
    assert result["message_count"] == 0 and not api.generation_calls

    api.fail_history = True
    with pytest.raises(RuntimeError, match="history unavailable"):
        asyncio.run(tool["handler"](args, context()))
    assert not api.generation_calls


def test_group_summary_optional_render_failure_keeps_only_text_draft():
    api = FakeAPI(history=[{"user_id": "u", "time": 1, "text": "消息"}])
    api.fail_render = True
    tool = tool_for("group_summary", api, "summarize")
    args = tool["schema"].model_validate({})
    result = asyncio.run(tool["handler"](args, context()))
    assert result["text"].startswith(api.generated)
    assert "当前 OneBot 可读取记录" in result["text"]
    assert result["card_error"] and result["sent"] is False
    assert "attachment" not in result


def test_group_summary_generation_failure_propagates_without_claiming_output():
    api = FakeAPI(history=[{"user_id": "u", "time": 1, "text": "消息"}])
    api.fail_generation = True
    tool = tool_for("group_summary", api, "summarize")
    args = tool["schema"].model_validate({"render": False})
    with pytest.raises(RuntimeError, match="generation unavailable"):
        asyncio.run(tool["handler"](args, context()))
    assert not api.render_calls


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"text": "原文", "topic": "主题"},
        {"text": " "},
        {"topic": "x" * 201},
        {"category": "x" * 41, "text": "a"},
        {"kind": "x" * 25, "text": "a"},
    ],
)
def test_quote_schema_requires_exactly_one_source_and_enforces_limits(payload):
    schema = load_plugin("quote_cards").QuoteArgs
    with pytest.raises(ValidationError):
        schema.model_validate(payload)


def test_quote_source_text_renders_fixed_quote_card_without_generation_or_archive():
    api = FakeAPI()
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate(
        {
            "category": "工作",
            "kind": "aphorism",
            "text": "一步一步来。",
            "attribution": "用户提供",
        }
    )
    result = asyncio.run(tool["handler"](args, context()))
    _, card, archive_category = api.render_calls[0]
    assert card["template"] == "quote" and card["body"] == "一步一步来。"
    assert card["title"] == "工作 · 格言" and card["footer"] == "用户提供"
    assert archive_category is None
    assert not api.generation_calls and result["archived"] is False
    assert result["card_rendered"] is True
    assert result["sent"] is False and result["attachment"].startswith("media:")


def test_quote_generation_and_archive_are_explicit_and_configurable():
    api = FakeAPI(params={"archive_enabled": True, "emoji_category": "我的语录"})
    api.generated = "今天也向前一步。"
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate(
        {"category": "成长", "kind": "custom", "topic": "坚持", "archive": True}
    )
    result = asyncio.run(tool["handler"](args, context()))
    assert "主题“坚持”" in api.generation_calls[0][1]
    assert api.render_calls[0][2] == "我的语录"
    assert result["generated"] is True and result["archived"] is True
    assert result["emoji"]["category"] == "我的语录"

    api.omit_emoji = True
    missing_item = asyncio.run(tool["handler"](args, context()))
    assert missing_item["card_rendered"] is True
    assert missing_item["archived"] is False
    assert "emoji" not in missing_item


def test_quote_accepts_custom_category_and_custom_kind():
    api = FakeAPI()
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate(
        {"category": "旅行", "kind": "旅途片段", "text": "路上的风景。"}
    )
    asyncio.run(tool["handler"](args, context()))
    assert api.render_calls[0][1]["title"] == "旅行 · 旅途片段"


def test_quote_missing_attachment_is_not_reported_as_a_rendered_card():
    api = FakeAPI()
    api.omit_attachment = True
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate({"text": "原文"})
    result = asyncio.run(tool["handler"](args, context()))
    assert result["card_rendered"] is False
    assert result["sent"] is False
    assert "attachment" not in result


def test_quote_optional_source_fields_accept_explicit_null():
    schema = load_plugin("quote_cards").QuoteArgs
    assert schema.model_validate({"text": "原文", "topic": None}).text == "原文"


def test_quote_archive_requires_admin_opt_in_and_failures_do_not_claim_success():
    api = FakeAPI()
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate({"text": "原文", "archive": True})
    with pytest.raises(PermissionError, match="管理员"):
        asyncio.run(tool["handler"](args, context()))
    assert not api.render_calls

    args = tool["schema"].model_validate({"text": "原文"})
    api.fail_render = True
    with pytest.raises(RuntimeError, match="renderer unavailable"):
        asyncio.run(tool["handler"](args, context()))


def test_quote_generation_failure_is_not_reported_as_a_created_card():
    api = FakeAPI()
    api.fail_generation = True
    tool = tool_for("quote_cards", api, "create_quote")
    args = tool["schema"].model_validate({"topic": "勇气"})
    with pytest.raises(RuntimeError, match="generation unavailable"):
        asyncio.run(tool["handler"](args, context()))
    assert not api.render_calls


def test_group_summary_serialized_prompt_fits_host_limit_and_reports_omissions():
    api = FakeAPI(history=[{"user_id": str(i), "time": i, "text": '\\"\n' * 2000} for i in range(100)])
    tool = tool_for("group_summary", api, "summarize")
    args = tool["schema"](count=100, style="详" * 200, render=False)
    result = asyncio.run(tool["handler"](args, context()))
    assert len(api.generation_calls[0][1]) <= 24_000
    assert 0 < result["message_count"] < 100
    assert result["history_count"] == 100
    assert result["omitted_count"] == 100 - result["message_count"]
    assert "当前 OneBot 可读取记录" in result["text"]


@pytest.mark.parametrize("chance,expected", [(0, "made_it"), (100, "too_late")])
def test_bathroom_roleplay_urgent_probability_and_companion(chance, expected):
    api = FakeAPI(params={"tone": "gentle", "accident_chance": chance})
    tool = tool_for("bathroom_scene", api, "bathroom_scene")
    result = asyncio.run(tool["handler"](tool["schema"](urgency="urgent"), context()))
    assert result["mode"] == "roleplay" and result["outcome"] == expected
    assert result["sent"] is False
    companion = asyncio.run(tool["handler"](
        tool["schema"](urgency="urgent", mode="companion"), context()))
    assert companion["outcome"] == "companion" and "洗手间" in companion["message"]
