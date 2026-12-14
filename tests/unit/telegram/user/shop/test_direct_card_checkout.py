from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

from app.telegram.user.shop import helpers


def test_direct_checkout_keeps_user_selected_config_name(monkeypatch) -> None:
    captured: dict[str, Any] = {}
    plan = SimpleNamespace(
        price=120_000,
        duration=30,
        name="5 GB monthly",
        plan_type="volume",
        data_limit_reset_strategy=None,
    )
    panel = SimpleNamespace(code="77777")

    async def enabled() -> bool:
        return True

    async def get_data_many(_user_id: int, _keys: tuple[str, ...]) -> dict[str, Any]:
        return {"panel": "77777", "gig": 5}

    async def get_data(_user_id: int, key: str) -> Any:
        return {"msgid_Buy": 880}.get(key)

    async def set_data(_user_id: int, key: str, value: Any) -> None:
        captured[key] = value

    async def get_panel_by_code(_self, *, code: str) -> SimpleNamespace:
        assert code == "77777"
        return panel

    async def resolve_plan(_user_id: int) -> SimpleNamespace:
        return plan

    async def no_sticky(_user_id: int) -> None:
        return None

    async def build_payload(_user_id: int) -> dict[str, Any]:
        return {"panel": "77777", "username": captured["username"]}

    async def start_card(_event, *, amount: int, payload: dict[str, Any], display_message_id=None) -> bool:
        captured.update(
            amount=amount,
            payload=payload,
            display_message_id=display_message_id,
        )
        return True

    monkeypatch.setattr(helpers, "is_direct_pay_enabled", enabled)
    monkeypatch.setattr(helpers, "get_data_many", get_data_many)
    monkeypatch.setattr(helpers, "get_data", get_data)
    monkeypatch.setattr(helpers, "set_data", set_data)
    monkeypatch.setattr(helpers.PanelsManager, "get_panel_by_code", get_panel_by_code)
    monkeypatch.setattr(helpers, "resolve_buy_plan_from_session", resolve_plan)
    monkeypatch.setattr(helpers, "get_sticky_discount", no_sticky)
    monkeypatch.setattr(helpers, "convert_storage", lambda *_args: "5 GB")
    monkeypatch.setattr(helpers, "build_vpn_payload_from_session", build_payload)
    monkeypatch.setattr(helpers, "start_direct_pay_manual_card", start_card)

    event = SimpleNamespace(sender_id=1234)
    assert asyncio.run(helpers.start_direct_vpn_purchase(event, username="chosen_name")) is True

    assert captured["username"] == "chosen_name"
    assert captured["payload"]["username"] == "chosen_name"
    assert captured["payload"]["volume"] == "5 GB"
    assert captured["payload"]["duration"] == 30
    assert captured["amount"] == 120_000
    assert captured["display_message_id"] == 880
