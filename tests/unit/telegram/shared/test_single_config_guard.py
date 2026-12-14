from __future__ import annotations

from types import SimpleNamespace

from app.telegram.shared.guards import callback_guards
from app.telegram.shared.guards.callback_guards import (
    _extract_service_code_from_callback,
    _user_service_button_allowed,
)


def test_guard_extracts_alphanumeric_service_codes():
    assert _extract_service_code_from_callback("get_single_links:V3I11VQQI") == "V3I11VQQI"
    assert _extract_service_code_from_callback("showSubLink:V3I11VQQI:0") == "V3I11VQQI"


def test_single_config_delivery_is_not_blocked_by_other_links_switch():
    service = SimpleNamespace(is_test=False)
    panel = SimpleNamespace(button_settings={})
    settings = SimpleNamespace(other_links_mode=False)

    assert _user_service_button_allowed("get_single_links:V3I11VQQI", service, panel, settings) is True
    assert _user_service_button_allowed("othersSubLinks:V3I11VQQI", service, panel, settings) is False


async def test_full_guard_allows_owner_to_get_individual_configs(monkeypatch):
    user_id = 98765432101
    service = SimpleNamespace(id=user_id, in_panel=77778, is_test=False)
    panel = SimpleNamespace(button_settings={})
    denied: list[str] = []

    class FakeServices:
        async def get_service(self, *, code):
            assert code == "V3I11VQQI"
            return True, service

    class FakePanels:
        async def get_panel_by_code(self, *, code):
            assert code == 77778
            return panel

    class FakeSettings:
        async def get_settings(self):
            return SimpleNamespace(other_links_mode=False)

    async def answer(message, **_kwargs):
        denied.append(message)

    monkeypatch.setattr(callback_guards, "ServiceCRUD", FakeServices)
    monkeypatch.setattr(callback_guards, "PanelsManager", FakePanels)
    monkeypatch.setattr(callback_guards, "SettingsManager", FakeSettings)
    event = SimpleNamespace(sender_id=user_id, answer=answer)

    assert (
        await callback_guards.guard_user_service_callback(
            event,
            "get_single_links:V3I11VQQI",
        )
        is True
    )
    assert denied == []
