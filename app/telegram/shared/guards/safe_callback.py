"""Safety net for user-facing callback handlers.

Telethon has no global error handler in this project: an exception raised inside
a ``CallbackQuery`` handler is logged by Telethon but the customer sees nothing
except a spinner that never stops (the "dead button" class of bug).

``guard_callback`` wraps a handler so that any unexpected exception is caught,
logged with the callback payload, and turned into a friendly alert + a
``event.answer()`` so the per-client loading spinner always clears.

It is applied at *registration* sites only (``register()`` functions), so the
handler bodies stay unchanged and existing direct-call unit tests are
unaffected.
"""

from __future__ import annotations

import functools
import logging
from typing import Any

from telethon import events

logger = logging.getLogger(__name__)

USER_FACING_ERROR = "❌ خطایی رخ داد. لطفاً دوباره تلاش کنید یا از منوی اصلی شروع کنید."


async def _safe_answer(event: Any, text: str | None = None) -> None:
    try:
        await event.answer(text or "")
    except Exception:  # already answered / query too old / non-callback event
        logger.debug("could not answer callback", exc_info=True)


def guard_callback(handler):
    """Wrap a CallbackQuery handler with a last-resort try/except.

    ``StopPropagation`` (and subclasses) are re-raised untouched so the routing
    semantics of the wrapped handler do not change.
    """

    @functools.wraps(handler)
    async def wrapper(event, *args, **kwargs):
        try:
            return await handler(event, *args, **kwargs)
        except events.StopPropagation:
            raise
        except Exception:
            payload = getattr(event, "data", None)
            if isinstance(payload, bytes | bytearray):
                payload = payload.decode("utf-8", "ignore")
            logger.exception(
                "unhandled error in callback handler %s data=%r",
                getattr(handler, "__name__", "?"),
                payload,
            )
            await _safe_answer(event, USER_FACING_ERROR)
            return None

    return wrapper
