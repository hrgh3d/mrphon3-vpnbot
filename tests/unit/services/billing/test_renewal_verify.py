"""Renewal must verify the panel actually applied the new expire.

The 3x-ui bridge once returned {"success": true} without changing expire —
a 59-day customer renewal failed silently. Our fix reads the user back and
compares; on mismatch it raises so the caller refunds the wallet debit.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest


def _make_plan(duration: int = 30, storage_gb: float = 10.0):
    return SimpleNamespace(
        plan_type="normal",
        data_limit_reset_strategy=None,
        duration=duration,
        storage=storage_gb,
        ip_limit=0,
        price=100,
    )


def _make_panel_user():
    return SimpleNamespace(
        data_limit=1_073_741_824,
        used_traffic=0,
        expire=None,
        lifetime_used_traffic=0,
        status="active",
    )


def _make_panel():
    return SimpleNamespace(
        base_url="https://panel.invalid",
        cookie="c",
        code=1,
        renewal_settings={},  # defaults: renew_volume_remaining_mode=False
    )


class FakeAPI:
    """Minimal SDK surrogate with the two methods apply_panel_user_renewal calls."""

    def __init__(self, *, reported_expire=None, raise_on_get=False):
        self.calls: list[tuple] = []
        self.reported_expire = reported_expire
        self.raise_on_get = raise_on_get

    async def reset_user_data_usage_by_id(self, *, user_id, token):
        self.calls.append(("reset", user_id))

    async def modify_user_by_id(self, *, user_id, user, token):
        self.calls.append(("modify", user_id, user.expire))

    async def get_user_by_id(self, *, user_id, token):
        self.calls.append(("get", user_id))
        if self.raise_on_get:
            raise RuntimeError("network loss on read")
        return SimpleNamespace(expire=self.reported_expire)


# ---------- tests ----------


@pytest.mark.asyncio
async def test_renewal_verifies_success():
    """Panel applied the expire — no exception, new data_limit returned."""
    from app.services.billing.renewal import apply_panel_user_renewal, plan_duration_to_expire

    plan = _make_plan()
    api = FakeAPI()
    # Simulate the panel accepting the expire exactly as requested.
    target = plan_duration_to_expire(plan.duration)
    api.reported_expire = target

    result = await apply_panel_user_renewal(_make_panel(), 42, _make_panel_user(), plan, api=api)
    assert result > 0
    methods = [c[0] for c in api.calls]
    assert "modify" in methods
    assert "get" in methods, "renewal must read the user back"


@pytest.mark.asyncio
async def test_renewal_raises_when_panel_lies_about_expire():
    """The exact bug 3x-ui warned about: panel returns success but expire unchanged."""
    from app.services.billing.renewal import apply_panel_user_renewal

    plan = _make_plan()
    api = FakeAPI()
    # Wrong expire (e.g. still None or an unrelated timestamp)
    api.reported_expire = 1_600_000_000

    with pytest.raises(RuntimeError, match="did not apply renewal"):
        await apply_panel_user_renewal(_make_panel(), 42, _make_panel_user(), plan, api=api)


@pytest.mark.asyncio
async def test_renewal_raises_when_verification_read_fails():
    """If the verification GET fails, we must NOT silently accept the renewal."""
    from app.services.billing.renewal import apply_panel_user_renewal

    plan = _make_plan()
    api = FakeAPI()
    api.reported_expire = 0
    api.raise_on_get = True

    with pytest.raises(RuntimeError):
        await apply_panel_user_renewal(_make_panel(), 42, _make_panel_user(), plan, api=api)


@pytest.mark.asyncio
async def test_renewal_accepts_datetime_expire():
    """SDK models expire as Union[datetime, int] — datetime must be normalized."""
    from app.services.billing.renewal import apply_panel_user_renewal, plan_duration_to_expire

    plan = _make_plan()
    api = FakeAPI()
    # Report the same instant as a datetime.
    target = plan_duration_to_expire(plan.duration)
    api.reported_expire = datetime.fromtimestamp(target, tz=UTC)

    result = await apply_panel_user_renewal(_make_panel(), 42, _make_panel_user(), plan, api=api)
    assert result > 0


@pytest.mark.asyncio
async def test_renewal_tolerates_60s_clock_skew():
    """Panel may round the timestamp — ±60s must pass."""
    from app.services.billing.renewal import apply_panel_user_renewal, plan_duration_to_expire

    plan = _make_plan()
    api = FakeAPI()
    target = plan_duration_to_expire(plan.duration)
    api.reported_expire = target - 55  # within 60s tolerance

    result = await apply_panel_user_renewal(_make_panel(), 42, _make_panel_user(), plan, api=api)
    assert result > 0
