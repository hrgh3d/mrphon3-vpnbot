from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace

import pytest
from telethon import events

from app.telegram.user.balance import callbacks


def test_direct_payment_cancel_returns_home_even_if_state_is_missing(monkeypatch) -> None:
    calls: list[int] = []

    async def active(_user_id: int) -> bool:
        return True

    async def return_home(event) -> None:
        calls.append(event.sender_id)

    async def unexpected_get_step(_user_id: int) -> str:
        raise AssertionError("direct cancellation must not depend on the conversation step")

    monkeypatch.setattr(callbacks, "is_direct_pay_active", active)
    monkeypatch.setattr(callbacks, "return_to_home_menu", return_home)
    monkeypatch.setattr(callbacks, "get_step", unexpected_get_step)

    event = SimpleNamespace(sender_id=9876)
    handler = inspect.unwrap(callbacks.balance_flow_cancel_callback)
    with pytest.raises(events.StopPropagation):
        asyncio.run(handler(event))

    assert calls == [9876]
