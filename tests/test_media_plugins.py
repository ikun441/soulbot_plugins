import asyncio
import importlib.util
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from soulbot.services.plugin_manifest import Manifest

ROOT = Path(__file__).resolve().parents[1] / "plugins"


def load_plugin(plugin_id):
    path = ROOT / plugin_id / "plugin.py"
    spec = importlib.util.spec_from_file_location(f"{plugin_id}_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("plugin_id", ["media_viewer", "douyin_feed", "bilibili_feed"])
def test_media_plugin_manifests(plugin_id):
    manifest = Manifest.model_validate(yaml.safe_load((ROOT / plugin_id / "config.yaml").read_text()))
    assert manifest.define.version == "v0.1.0"
    assert "media" in manifest.capabilities
    if plugin_id == "media_viewer":
        assert manifest.requires == []
    else:
        assert "search" in manifest.capabilities
        assert manifest.requires == ["media_viewer"]
        assert manifest.parameters["max_results"].checked(5) == 5


def test_media_viewer_uses_current_context_or_platform_source():
    viewer = load_plugin("media_viewer")
    calls = []

    class API:
        def inspect_media(self, context, *, source="", question=""):
            calls.append((context, source, question))
            return asyncio.sleep(0, result="画面中有一只猫。")

        def tool(self, **kwargs):
            self.registered = kwargs

    api = API()
    viewer.register(api)
    context = object()
    args = viewer.InspectArgs(source="https://www.bilibili.com/video/BV123", question="有什么动物？")
    result = asyncio.run(api.registered["handler"](args, context))
    assert calls == [(context, args.source, args.question)]
    assert result["description"] == "画面中有一只猫。"
    assert result["scope"] == "current_message_or_approved_public_source"
    assert result["video_audio_processed"] is False


@pytest.mark.parametrize("plugin_id,platform", [("douyin_feed", "douyin"), ("bilibili_feed", "bilibili")])
def test_feed_plugin_uses_bounded_host_search(plugin_id, platform):
    plugin = load_plugin(plugin_id)
    calls = []

    class API:
        params = {"max_results": 2}

        def browse_media(self, context, *, platform, query="", limit=3):
            calls.append((context, platform, query, limit))
            return asyncio.sleep(0, result={
                "items": [{"title": "公开结果", "url": f"https://www.{platform}.com/video/1", "snippet": "摘要"}],
                "provider": "searxng",
                "notice": "只返回公开搜索结果",
            })

        def tool(self, **kwargs):
            self.registered = kwargs

    api = API()
    plugin.register(api)
    context = object()
    args = plugin.BrowseArgs(query="猫咪", limit=5)
    result = asyncio.run(api.registered["handler"](args, context))
    assert calls == [(context, platform, "猫咪", 2)]
    assert result["platform"] == platform
    assert result["results"]["items"][0]["title"] == "公开结果"
    assert "引用资料" in result["instruction"]
    assert api.registered["permission"] == "approval"


@pytest.mark.parametrize("plugin_id", ["douyin_feed", "bilibili_feed"])
def test_feed_arguments_are_bounded_and_reject_extra_fields(plugin_id):
    plugin = load_plugin(plugin_id)
    with pytest.raises(ValidationError):
        plugin.BrowseArgs(limit=True)
    with pytest.raises(ValidationError):
        plugin.BrowseArgs(query="猫" * 121)
    with pytest.raises(ValidationError):
        plugin.BrowseArgs(untrusted_url="http://127.0.0.1/")


def test_media_source_and_question_are_bounded():
    viewer = load_plugin("media_viewer")
    with pytest.raises(ValidationError):
        viewer.InspectArgs(question=" ")
    with pytest.raises(ValidationError):
        viewer.InspectArgs(source="x" * 2049)
    with pytest.raises(ValidationError):
        viewer.InspectArgs(file_path="/etc/passwd")
