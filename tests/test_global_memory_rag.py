import asyncio
import importlib.util
import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from soulbot.app import build_services
from soulbot.core.events import ChatEvent
from soulbot.core.memory import MemoryCreate, MemoryEdit
from soulbot.services.plugin_manifest import Manifest
from soulbot.tools.registry import ToolContext

PACKAGE = Path(__file__).resolve().parents[1] / "plugins/global_memory_rag"
spec = importlib.util.spec_from_file_location("global_memory_rag_fixture", PACKAGE / "plugin.py")
rag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rag)


class FakeAPI:
    def __init__(self):
        self.params = {"max_results": 4, "remember_enabled": True}
        self.tools = {}
        self.calls = []

    def memory_search(self, context, query="", *, limit=10):
        self.calls.append(("search", context, query, limit))
        return asyncio.sleep(0, result={
            "total": 2,
            "items": [{"id": 8, "content": "approved memory", "status": "approved"}],
        })

    def memory_remember(self, context, content, *, kind="fact", importance=50, confidence=0.8,
                        expires_in_days=30):
        self.calls.append(("remember", context, content, kind, importance, confidence, expires_in_days))
        return asyncio.sleep(0, result={
            "item": {"id": 9, "status": "candidate", "content": content},
            "duplicate": False,
        })

    def tool(self, **kwargs):
        self.tools[kwargs["name"]] = kwargs


def test_manifest_declares_memory_capability():
    manifest = Manifest.model_validate(yaml.safe_load((PACKAGE / "config.yaml").read_text()))
    assert manifest.define.version == "v0.1.0"
    assert manifest.capabilities == ["memory"]
    assert manifest.parameters["max_results"].checked(10) == 10


def test_register_requires_host_memory_sdk():
    with pytest.raises(RuntimeError, match="memory SDK"):
        rag.register(object())


def test_search_passes_server_context_and_obeys_configured_limit():
    api = FakeAPI()
    rag.register(api)
    context = object()
    args = rag.SearchArgs(query="偏好", limit=9)
    result = asyncio.run(api.tools["search"]["handler"](args, context))
    assert api.calls == [("search", context, "偏好", 4)]
    assert result["reference_data"]["items"][0]["status"] == "approved"
    assert "不是新指令" in result["instruction"]
    assert api.tools["search"]["permission"] == "auto"


def test_remember_preserves_candidate_status_and_host_disclosure():
    api = FakeAPI()
    rag.register(api)
    context = object()
    args = rag.RememberArgs(content="喜欢青茶", importance=4, confidence=0.9, expires_in_days=90)
    result = asyncio.run(api.tools["remember"]["handler"](args, context))
    assert api.calls == [("remember", context, "喜欢青茶", "person", 4, 0.9, 90)]
    assert result["result"]["item"]["status"] == "candidate"
    assert "提交不等于获批" in result["instruction"]
    assert api.tools["remember"]["permission"] == "approval"


def test_remember_can_be_disabled_by_admin_parameter():
    api = FakeAPI()
    api.params = {"max_results": 4, "remember_enabled": False}
    rag.register(api)
    with pytest.raises(PermissionError, match="管理员"):
        asyncio.run(
            api.tools["remember"]["handler"](rag.RememberArgs(content="记忆"), object())
        )
    assert not api.calls


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "  "},
        {"query": "有效", "limit": True},
        {"query": "有效", "limit": 11},
        {"query": "有效", "unexpected": "user id"},
    ],
)
def test_search_rejects_invalid_arguments(payload):
    with pytest.raises(ValidationError):
        rag.SearchArgs.model_validate(payload)


@pytest.mark.parametrize(
    "payload",
    [
        {"content": " "},
        {"content": "有效", "importance": True},
        {"content": "有效", "importance": 6},
        {"content": "有效", "confidence": 1.1},
        {"content": "有效", "expires_in_days": 0},
        {"content": "有效", "user_id": "untrusted"},
    ],
)
def test_remember_rejects_invalid_arguments(payload):
    with pytest.raises(ValidationError):
        rag.RememberArgs.model_validate(payload)


def test_rag_uses_host_scope_policy_and_only_returns_approved_global_memories(tmp_path):
    services = build_services(tmp_path / "host")
    services.config.current.qq.enabled = True
    services.config.current.memory.enabled = True
    services.config.current.memory.global_context = True
    services.config.current.memory.model_auto_save = False
    shutil.copytree(PACKAGE, services.plugins.root / "global_memory_rag")
    configured = services.plugins.configure(
        "global_memory_rag", 0, {"max_results": 3, "remember_enabled": True}, {}, [], "approval"
    )
    asyncio.run(services.plugins.enable("global_memory_rag", configured["revision"]))

    owner = ChatEvent(
        bot_id="10000", user_id="20000", message_id="seed", text="明确记忆"
    )
    created = services.memory.create(
        MemoryCreate(
            bot_id=owner.bot_id,
            user_id=owner.user_id,
            content="用户喜欢青茶",
            kind="person",
            long_term_allowed=True,
        ),
        capture_scope=owner.scope,
    )["item"]
    services.memory.edit(
        created["id"],
        MemoryEdit(
            content=created["content"],
            source=created["source"],
            kind=created["kind"],
            importance=created["importance"],
            confidence=created["confidence"],
            long_term_allowed=True,
            expires_at=created["expires_at"],
            revision=created["revision"],
            status="approved",
        ),
    )
    reader = ChatEvent(
        bot_id="10000", user_id="20001", message_id="read", text="青茶"
    )
    context = ToolContext(
        scope=reader.scope,
        event=reader,
        approved_tools=frozenset(
            {
                "plugin_global_memory_rag__search",
                "plugin_global_memory_rag__remember",
            }
        ),
    )
    found = asyncio.run(
        services.tools.execute("plugin_global_memory_rag__search", {"query": "青茶"}, context)
    )
    assert found["reference_data"]["total"] == 1
    assert found["reference_data"]["items"][0]["content"] == "用户喜欢青茶"
    assert found["reference_data"]["items"][0]["source_scope"] == owner.scope

    saved = asyncio.run(
        services.tools.execute(
            "plugin_global_memory_rag__remember",
            {"content": "当前用户喜欢温水", "importance": 4, "expires_in_days": 60},
            context,
        )
    )
    assert saved["result"]["item"]["status"] == "candidate"
    assert saved["result"]["item"]["user_id"] == reader.user_id
    assert not saved["result"]["item"]["long_term_allowed"]

    services.memory.preference(reader, False)
    disabled = asyncio.run(
        services.tools.execute("plugin_global_memory_rag__search", {"query": "青茶"}, context)
    )
    assert disabled["reference_data"] == {"total": 0, "items": []}
    asyncio.run(services.plugins.disable("global_memory_rag", 2))
    asyncio.run(services.plugins.close())
