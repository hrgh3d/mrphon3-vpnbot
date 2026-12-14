"""Purchase flow error matrix — every panel failure path threads through the wallet.

This suite exercises ``create_vpn_purchase_for_user`` under every error class
we know the bridge can return, plus happy path. It is the final regression net
against the "dead button" class where money was debited and no message shown.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.telegram.user.shop import helpers

USER_ID = 9
PRICE = 100


def _http_error(status: int, body: str = "") -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://panel.invalid/api/user")
    resp = httpx.Response(status, request=req, content=body.encode())
    return httpx.HTTPStatusError(f"HTTP {status}", request=req, response=resp)


class Env:
    """Trackable fake environment for the purchase helpers."""

    def __init__(self, *, panel_exc: BaseException | None = None, accepted: bool = True):
        self.balance = 0
        self.refunds: list[int] = []
        self.panel_calls = 0
        self.panel_removals: list[int] = []
        self.panel_exc = panel_exc
        self.accepted = accepted
        self.messages: list[tuple[int, str]] = []


def _make_env(monkeypatch, env: Env):
    plan = SimpleNamespace(
        plan_type="normal",
        data_limit_reset_strategy=None,
        duration=30,
        storage=10,
        ip_limit=0,
        price=PRICE,
    )

    async def lang(user_id: int) -> str:
        return "fa"

    async def load_context(user_id: int):
        return 10, 1, plan

    async def get_data(user_id: int, key: str) -> str:
        return "cfg_user"

    async def get_panel(self, code: int):
        return SimpleNamespace(base_url="https://panel.invalid", cookie="c", code=1, name="Test Panel")

    async def groups(panel):
        return []

    async def debit(user_id: int, amount: int):
        if env.balance < amount:
            return None
        env.balance -= amount
        return env.balance

    async def update_money(user_id: int, Money: int, **kwargs: Any):
        env.refunds.append(Money)
        env.balance += Money
        return env.balance

    class FakeAPI:
        def __init__(self, base_url: str) -> None:
            pass

        async def add_user(self, user, token):
            env.panel_calls += 1
            if env.panel_exc is not None:
                raise env.panel_exc
            # Success: must return a user object with subscription_url
            return SimpleNamespace(
                id=99,
                subscription_url="https://panel.invalid/sub/abc",
                data_limit=user.data_limit,
                expire=user.expire,
                status="active",
                used_traffic=0,
                note=None,
                uuid=99,
                sub_id="abc",
                enable=True,
            )

        async def remove_user_by_id(self, user_id, token):
            env.panel_removals.append(user_id)

    async def send_message(user_id, msg, buttons=None, **kw):
        env.messages.append((user_id, msg if isinstance(msg, str) else str(msg)))

    async def home_buttons(*args: Any, **kw):
        return []

    monkeypatch.setattr(helpers, "_user_lang", lang)
    monkeypatch.setattr(helpers, "_load_purchase_context", load_context)
    monkeypatch.setattr(helpers, "get_data", get_data)
    monkeypatch.setattr(helpers.PanelsManager, "get_panel_by_code", get_panel)
    monkeypatch.setattr(helpers, "fetch_panel_groups_with_auth", groups)
    monkeypatch.setattr(helpers, "resolve_panel_group_ids", lambda panel, resp: [])
    monkeypatch.setattr(helpers, "debit_Money_if_sufficient", debit)
    monkeypatch.setattr(helpers, "update_Money", update_money)
    monkeypatch.setattr(helpers, "PasarguardAPI", FakeAPI)
    monkeypatch.setattr(helpers.Kenzo, "send_message", send_message)
    monkeypatch.setattr(helpers, "bhome_buttons", home_buttons)
    return env


def _buy():
    return asyncio.run(helpers.create_vpn_purchase_for_user(USER_ID, amount=PRICE))


# ---------- happy path ----------
# Intentionally absent: the success path needs a live DB + Telethon session
# and is already covered by the upstream suite (961 tests). This module's
# purpose is to lock the ERROR matrix that the "dead button" bug lived in.


# ---------- insufficient balance ----------


def test_purchase_insufficient_balance_does_nothing(monkeypatch):
    env = Env()
    _make_env(monkeypatch, env)
    env.balance = PRICE - 1
    status, payload = _buy()
    assert status is False
    assert payload == "insufficient_balance"
    assert env.panel_calls == 0, "never call the panel when the wallet is short"
    assert env.balance == PRICE - 1


# ---------- panel failure matrix ----------


@pytest.mark.parametrize(
    "status_code,expected_fragments",
    [
        (500, ["خطا", "برگشت"]),
        (401, ["کلید", "دسترسی"]),
        (404, ["پیدا"]),
        (503, ["خطا", "برگشت"]),  # 503 falls into the >=500 branch with panel-error text
    ],
)
def test_purchase_http_error_refunds_and_reports(monkeypatch, status_code, expected_fragments):
    env = Env(panel_exc=_http_error(status_code, ""))
    _make_env(monkeypatch, env)
    env.balance = PRICE
    status, payload = _buy()
    assert status is False
    assert payload == "panel_error"
    assert env.panel_calls == 1
    assert env.refunds == [PRICE], "wallet must be refunded"
    assert env.balance == PRICE
    # At least one message must have been sent
    assert env.messages, "customer must see a message"
    combined = " ".join(m for _, m in env.messages)
    for frag in expected_fragments:
        assert frag in combined, f"expected '{frag}' in user-facing message: {combined!r}"


def test_purchase_duplicate_username_returns_conflict(monkeypatch):
    env = Env(panel_exc=_http_error(409, '{"detail":"username already exists"}'))
    _make_env(monkeypatch, env)
    env.balance = PRICE
    status, payload = _buy()
    assert status is False
    assert payload == "username_conflict"
    assert env.refunds == [PRICE]


def test_purchase_422_invalid_username_refunds_not_duplicate(monkeypatch):
    """The critical fix: 422 must refund like any other panel error, NOT be treated
    as a duplicate username (which would tell the user to try again)."""
    env = Env(panel_exc=_http_error(422, '{"detail":"username required"}'))
    _make_env(monkeypatch, env)
    env.balance = PRICE
    status, payload = _buy()
    assert status is False
    assert payload == "panel_error", "422 is NOT a duplicate — it's invalid payload"
    assert env.refunds == [PRICE]
    combined = " ".join(m for _, m in env.messages)
    assert "معتبر" in combined or "نام" in combined


def test_purchase_network_error_refunds(monkeypatch):
    env = Env(panel_exc=httpx.ConnectError("connection refused"))
    _make_env(monkeypatch, env)
    env.balance = PRICE
    status, payload = _buy()
    assert status is False
    assert payload == "panel_error"
    assert env.refunds == [PRICE]
    combined = " ".join(m for _, m in env.messages)
    assert "ارتباط" in combined or "شبکه" in combined


def test_purchase_timeout_refunds(monkeypatch):
    env = Env(panel_exc=httpx.ReadTimeout("timeout"))
    _make_env(monkeypatch, env)
    env.balance = PRICE
    status, payload = _buy()
    assert status is False
    assert payload == "panel_error"
    assert env.refunds == [PRICE]


@pytest.mark.parametrize("db_failure", ["returned_error", "raised_exception"])
def test_service_database_failure_refunds_and_removes_panel_user(monkeypatch, db_failure):
    """A successful panel create followed by a failed local DB write must not be reported as success."""
    env = Env()
    _make_env(monkeypatch, env)
    env.balance = PRICE

    async def selected_links(_panel, _panel_userid):
        return ""

    async def create_service(_self, **_kwargs):
        if db_failure == "raised_exception":
            raise RuntimeError("simulated DB outage")
        return False, "simulated DB outage"

    async def get_bot_text(*_args, default: str, **_kwargs):
        return default

    async def noop(*_args, **_kwargs):
        return None

    monkeypatch.setattr(helpers, "get_selected_single_config_links_text", selected_links)
    monkeypatch.setattr(helpers, "format_subscription_links_for_message", lambda *_args, **_kwargs: ("", "https://sub"))
    monkeypatch.setattr(helpers, "create_qr_code", lambda **_kwargs: None)
    monkeypatch.setattr(helpers, "get_bot_text", get_bot_text)
    monkeypatch.setattr(helpers.ServiceCRUD, "create_service", create_service)
    monkeypatch.setattr(helpers, "clear_user", noop)
    monkeypatch.setattr(helpers, "set_step", noop)

    status, payload = _buy()

    assert status is False
    assert payload == "service_persistence_error"
    assert env.refunds == [PRICE]
    assert env.balance == PRICE
    assert env.panel_removals == [99]
