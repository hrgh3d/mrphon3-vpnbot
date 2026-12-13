"""Central mapping of panel HTTP errors to user-facing outcomes.

Bridge (pg-bridge, 3x-ui translator) contract — confirmed by the 3x-ui agent
(see HANDOFF-3XUI-TO-BOT-AGENT.md §3 and ops-log 2026-12-13):

    409 -> username already exists (the ONLY real duplicate-username signal)
    422 -> username missing/invalid payload (NOT a duplicate!)
    401 -> bridge/service key mismatch (operator problem, not user problem)
    404 -> user not found
    500 -> panel-side failure ({"detail": "panel error: ..."})
    405 -> wrong method (bug in caller)

PasarGuard (77777) historically uses 400/409 for conflicts, so `409` is common to
both. Do NOT lump 422 in: on the bridge it means "username empty" and telling the
customer "name already taken" is wrong and makes them retry with random names.
"""

from __future__ import annotations

from httpx import HTTPStatusError

# Codes that genuinely mean "the username already exists on this panel".
DUPLICATE_USERNAME_CODES = frozenset((409,))

# Codes meaning the payload/username was rejected as invalid (not a duplicate).
INVALID_USERNAME_CODES = frozenset((422,))

# PasarGuard panel reports some conflict shapes with 400 too; keep it but only
# treat as duplicate when the body hints at it.
_MISSING = object()


def _body_text(exc: HTTPStatusError) -> str:
    try:
        return (exc.response.text or "")[:500].lower()
    except Exception:  # noqa: BLE001 - body may be unreadable
        return ""


def is_duplicate_username_error(exc: BaseException) -> bool:
    """True only when the panel says the username is already taken."""
    if not isinstance(exc, HTTPStatusError):
        return False
    code = exc.response.status_code
    if code in DUPLICATE_USERNAME_CODES:
        return True
    if code == 400:
        body = _body_text(exc)
        # PasarGuard returns 400 with messages like "username already exists"/"already in use".
        return any(h in body for h in ("already", "exists", "duplicate", "unique", "تکراری"))
    return False


def is_invalid_username_error(exc: BaseException) -> bool:
    """True when the panel rejected the username as empty/invalid (e.g. bridge 422)."""
    if not isinstance(exc, HTTPStatusError):
        return False
    return exc.response.status_code in INVALID_USERNAME_CODES


def panel_error_message(exc: BaseException) -> str:
    """A short, honest, customer-safe Persian message for any panel failure."""
    if isinstance(exc, HTTPStatusError):
        code = exc.response.status_code
        if is_duplicate_username_error(exc):
            return "این نام کانفیگ قبلاً استفاده شده است. نام دیگری انتخاب کنید یا دوباره خرید را انجام دهید."
        if is_invalid_username_error(exc):
            return "نام کانفیگ معتبر نیست. لطفاً یک نام دیگر (فقط حروف انگلیسی/عدد/آندرلاین) وارد کنید."
        if code == 401:
            return "پنل موقتاً در دسترس نیست (خطای کلید دسترسی). لطفاً کمی بعد دوباره تلاش کنید."
        if code == 404:
            return "کاربر موردنظر در پنل پیدا نشد."
        if code >= 500:
            return "پنل در ساخت کانفیگ خطا داد. مبلغ شما برگشت داده شد؛ لطفاً چند دقیقه بعد دوباره تلاش کنید."
        return f"ساخت کانفیگ ناموفق بود (کد پنل: {code}). اگر مبلغی کسر شده، برگشت داده می‌شود."
    # Network/timeout and everything else.
    return "ارتباط با پنل برقرار نشد (timeout/شبکه). مبلغ شما برگشت داده شد؛ لطفاً دوباره تلاش کنید."
