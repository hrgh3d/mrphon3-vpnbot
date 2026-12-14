"""Tests for the callback safety net (``guard_callback``).

Background: Telethon has no global error handler in this project, so any
unhandled exception inside a CallbackQuery handler means the customer's loading
spinner never clears — the "dead button" class of bug. ``guard_callback`` is the
last-resort net applied at registration sites.
"""

from __future__ import annotations

import pytest
from telethon import events

from app.telegram.shared.guards.safe_callback import USER_FACING_ERROR, guard_callback


class FakeEvent:
    def __init__(self, data: bytes = b"Xyz_1"):
        self.data = data
        self.answers: list[str] = []

    async def answer(self, text: str = "", *args, **kwargs):
        self.answers.append(text)


@pytest.mark.asyncio
async def test_success_passthrough_and_return_value():
    @guard_callback
    async def handler(event):
        return "ok"

    ev = FakeEvent()
    assert await handler(ev) == "ok"
    assert ev.answers == []  # nothing answered on the happy path


@pytest.mark.asyncio
async def test_exception_is_swallowed_and_customer_gets_alert():
    @guard_callback
    async def handler(event):
        raise ValueError("boom: int('abc')")

    ev = FakeEvent(b"UsageChart:5:abc:0")
    result = await handler(ev)
    assert result is None
    assert ev.answers == [USER_FACING_ERROR]


@pytest.mark.asyncio
async def test_answer_failure_does_not_escape():
    class BrokenAnswer(FakeEvent):
        async def answer(self, *a, **k):
            raise RuntimeError("query is too old")

    @guard_callback
    async def handler(event):
        raise KeyError("missing")

    await handler(BrokenAnswer())  # must not raise


@pytest.mark.asyncio
async def test_stop_propagation_is_re_raised_untouched():
    @guard_callback
    async def handler(event):
        raise events.StopPropagation

    with pytest.raises(events.StopPropagation):
        await handler(FakeEvent())


@pytest.mark.asyncio
async def test_exception_logged_with_callback_payload(caplog):
    import logging

    @guard_callback
    async def handler(event):
        raise ValueError("int() argument must be a string")

    ev = FakeEvent(b"SelectDurationGroupForTamdid:123:abc")
    with caplog.at_level(logging.ERROR):
        await handler(ev)

    assert any("SelectDurationGroupForTamdid:123:abc" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_str_payload_does_not_crash_logger():
    """event.data may be str on faked events; decoding must be defensive."""

    answered: list[str] = []

    class StrEvent:
        data = "plain-string"

        async def answer(self, text: str = "", *a, **k):
            answered.append(text)

    @guard_callback
    async def handler(event):
        raise RuntimeError("x")

    await handler(StrEvent())
    assert answered == [USER_FACING_ERROR]
