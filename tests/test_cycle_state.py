import asyncio
import importlib.util
import json
import shutil
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from soulbot.app import build_services
from soulbot.core.events import ChatEvent
from soulbot.services.plugin_manifest import Manifest

PACKAGE = Path(__file__).resolve().parents[1] / "plugins/cycle_state"
spec = importlib.util.spec_from_file_location("cycle_state_fixture", PACKAGE / "plugin.py")
cycle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cycle)


def test_manifest_and_cycle_phase_boundaries():
    manifest = Manifest.model_validate(yaml.safe_load((PACKAGE / "config.yaml").read_text()))
    assert manifest.define.version == "v0.1.0"
    assert manifest.capabilities == ["prompt_context"]
    params = {
        "enabled": True,
        "cycle_days": 28,
        "period_days": 5,
        "start_date": "2026-01-01",
    }
    assert cycle._state(params, None, date(2026, 1, 1))["phase"] == "menstrual"
    assert cycle._state(params, None, date(2026, 1, 6))["phase"] == "follicular"
    assert cycle._state(params, None, date(2026, 1, 14))["phase"] == "ovulatory"
    assert cycle._state(params, None, date(2026, 1, 15))["phase"] == "luteal"
    assert cycle._state(params, None, date(2026, 1, 29))["cycle_day"] == 1
    assert cycle._state(params, None, date(2025, 12, 31))["phase"] == "not_started"
    assert cycle._state({**params, "enabled": False}, None)["phase"] == "paused"
    assert cycle._state({**params, "start_date": "bad"}, None)["phase"] == "not_configured"
    assert cycle._state(params, "2026-01-01", date(2026, 1, 1))["phase"] == "cleared"


def test_prompt_is_private_structured_bounded_emotion_and_no_user_body_data(tmp_path):
    class API:
        def __init__(self):
            self.params = {
                "enabled": True,
                "cycle_days": 28,
                "period_days": 5,
                "start_date": date.today().isoformat(),
            }
            self.data_directory = tmp_path

        def prompt_context(self, handler, **kwargs):
            self.prompt_handler = handler
            self.prompt_options = kwargs

        def admin_action(self, **kwargs):
            pass

    api = API()
    cycle.register(api)
    assert api.prompt_options == {"timeout": 0.1, "max_length": 220}
    private = SimpleNamespace(is_private=True, user_id="private-id", scope="private-id")
    result = asyncio.run(api.prompt_handler(private))
    assert set(result) == {"prompt", "emotion"}
    assert set(result["emotion"]) == {"valence", "energy", "sociability"}
    assert all(type(value) is int and -10 <= value <= 10 for value in result["emotion"].values())
    assert "虚构机器人角色" in result["prompt"] and "用户健康信息" in result["prompt"]
    assert "private-id" not in result["prompt"]
    assert asyncio.run(api.prompt_handler(SimpleNamespace(is_private=False))) is None


def test_admin_inspect_pause_and_clear_start_date(tmp_path):
    class API:
        def __init__(self):
            self.params = {
                "enabled": True,
                "cycle_days": 28,
                "period_days": 5,
                "start_date": date.today().isoformat(),
            }
            self.data_directory = tmp_path

        def prompt_context(self, handler, **kwargs):
            self.prompt_handler = handler

        def admin_action(self, **kwargs):
            self.actions = getattr(self, "actions", {})
            self.actions[kwargs["name"]] = kwargs

    api = API()
    cycle.register(api)
    inspect_result = asyncio.run(api.actions["inspect_cycle"]["handler"](cycle.Empty()))
    assert inspect_result["fictional_role_state"] and not inspect_result["medical_assessment"]
    clear = api.actions["clear_cycle_start"]
    assert clear["mutating"] is True
    with pytest.raises(ValueError):
        clear["schema"].model_validate({})
    args = clear["schema"].model_validate({"confirm_word": "clear"})
    result = asyncio.run(clear["handler"](args))
    assert result["cleared"] is True
    record = json.loads((tmp_path / "cycle_start_cleared.json").read_text())
    assert record["start_date"] == api.params["start_date"]
    assert asyncio.run(api.prompt_handler(SimpleNamespace(is_private=True))) is None


def test_cycle_plugin_loads_through_host_and_clear_action_stops_injection(tmp_path):
    services = build_services(tmp_path / "host")
    shutil.copytree(PACKAGE, services.plugins.root / "cycle_state")
    today = date.today().isoformat()
    configured = services.plugins.configure(
        "cycle_state",
        0,
        {"enabled": True, "cycle_days": 28, "period_days": 5, "start_date": today},
        {},
        [],
        "approval",
    )
    asyncio.run(services.plugins.enable("cycle_state", configured["revision"]))
    event = ChatEvent(
        bot_id="10000", user_id="20000", message_id="cycle-host", text="闲聊"
    )
    result = asyncio.run(services.plugins.private_prompt_context(event))
    assert result["prompt"] and result["emotion"] == {
        "valence": -2,
        "energy": -2,
        "sociability": -1,
    }
    assert asyncio.run(
        services.plugins.admin_execute("cycle_state", "inspect_cycle", 2, {}, False)
    )["phase"] == "menstrual"
    cleared = asyncio.run(
        services.plugins.admin_execute(
            "cycle_state", "clear_cycle_start", 2, {"confirm_word": "clear"}, True
        )
    )
    assert cleared["cleared"]
    assert asyncio.run(services.plugins.private_prompt_context(event)) == {
        "prompt": "",
        "emotion": {},
    }
    assert asyncio.run(
        services.plugins.admin_execute("cycle_state", "inspect_cycle", 2, {}, False)
    )["phase"] == "cleared"
    asyncio.run(services.plugins.disable("cycle_state", 2))
    asyncio.run(services.plugins.close())


@pytest.mark.parametrize("cycle_days", [20, 46])
def test_cycle_length_is_bounded_by_manifest(cycle_days):
    manifest = Manifest.model_validate(yaml.safe_load((PACKAGE / "config.yaml").read_text()))
    with pytest.raises(ValueError):
        manifest.parameters["cycle_days"].checked(cycle_days)


@pytest.mark.parametrize("period_days", [1, 11])
def test_period_length_is_bounded_by_manifest(period_days):
    manifest = Manifest.model_validate(yaml.safe_load((PACKAGE / "config.yaml").read_text()))
    with pytest.raises(ValueError):
        manifest.parameters["period_days"].checked(period_days)

