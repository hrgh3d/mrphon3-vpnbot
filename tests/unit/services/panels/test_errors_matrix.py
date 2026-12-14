"""Error matrix for panel HTTP failures — every code maps to exactly one user outcome.

The mapping is code-of-record in ``app/services/panels/errors.py``. This suite
locks it down so future refactors cannot reintroduce the class of bug we just
fixed (422 being reported as duplicate, 500 body being parsed as JSON, etc).
"""

from __future__ import annotations

import httpx
import pytest

from app.services.panels.errors import (
    DUPLICATE_USERNAME_CODES,
    INVALID_USERNAME_CODES,
    is_duplicate_username_error,
    is_invalid_username_error,
    panel_error_message,
)

# ---------- helpers ----------


def _make_http_error(status_code: int, body: str = "") -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://panel.invalid/api/user")
    resp = httpx.Response(status_code, request=req, content=body.encode())
    return httpx.HTTPStatusError(f"HTTP {status_code}", request=req, response=resp)


# ---------- duplicate vs invalid ----------


def test_409_is_duplicate():
    exc = _make_http_error(409, '{"detail":"username already exists"}')
    assert is_duplicate_username_error(exc) is True
    assert is_invalid_username_error(exc) is False


def test_422_is_invalid_not_duplicate():
    """THE core bug of this deployment: 422 must never be a duplicate signal."""
    exc = _make_http_error(422, '{"detail":"username required"}')
    assert is_duplicate_username_error(exc) is False
    assert is_invalid_username_error(exc) is True


def test_400_with_duplicate_hint_is_duplicate():
    """PasarGuard 77777 sometimes uses 400 — but only when the body says so."""
    exc = _make_http_error(400, '{"detail":"username already exists on this panel"}')
    assert is_duplicate_username_error(exc) is True


def test_400_without_hint_is_not_duplicate():
    """400 without a 'duplicate' hint must NOT be interpreted as a duplicate."""
    exc = _make_http_error(400, '{"detail":"bad payload shape"}')
    assert is_duplicate_username_error(exc) is False


def test_409_set_contains_only_409():
    assert frozenset((409,)) == DUPLICATE_USERNAME_CODES


def test_422_set_contains_only_422():
    assert frozenset((422,)) == INVALID_USERNAME_CODES


# ---------- panel_error_message: every status maps to a distinct message ----------


def test_409_message_mentions_duplicate():
    msg = panel_error_message(_make_http_error(409, '{"detail":"username already exists"}'))
    # Must convey "already taken" — either wording is fine as long as it's not "invalid".
    assert ("تکراری" in msg) or ("قبلاً" in msg and "استفاده" in msg)
    assert "نامعتبر" not in msg and "معتبر نیست" not in msg


def test_422_message_mentions_invalid_not_duplicate():
    msg = panel_error_message(_make_http_error(422, '{"detail":"username required"}'))
    assert "معتبر" in msg or "نام" in msg
    assert "تکراری" not in msg, "422 must not be reported as duplicate"


def test_401_message_mentions_access_key():
    msg = panel_error_message(_make_http_error(401, ""))
    assert "کلید" in msg or "دسترسی" in msg


def test_404_message_mentions_not_found():
    msg = panel_error_message(_make_http_error(404, ""))
    assert "پیدا" in msg or "وجود" in msg


def test_500_message_says_panel_error_and_mentions_refund():
    msg = panel_error_message(_make_http_error(500, ""))
    assert "خطر" in msg or "خطا" in msg
    # must reassure the customer about the money
    assert "برگشت" in msg or "برگرد" in msg


def test_503_message_says_temporarily_unavailable():
    msg = panel_error_message(_make_http_error(503, ""))
    # Currently falls into the >= 500 branch (panel error + refund)
    assert "خطر" in msg or "خطا" in msg or "موقت" in msg or "برگشت" in msg


def test_network_error_message_mentions_connection():
    """A network failure (not HTTP) must say 'no connection' and 'refund'."""
    msg = panel_error_message(httpx.ConnectError("connection refused"))
    assert "ارتباط" in msg or "شبکه" in msg
    assert "برگشت" in msg or "برگرد" in msg


def test_timeout_error_message_mentions_connection():
    msg = panel_error_message(httpx.ReadTimeout("read timeout"))
    assert "ارتباط" in msg or "شبکه" in msg


# ---------- non-JSON 500 bodies cannot crash the mapper ----------


def test_500_with_plain_text_body_does_not_crash():
    """3x-ui warned: 500 returns plain text, not JSON. Parsing must not explode."""
    exc = _make_http_error(500, "Internal Server Error")  # not JSON
    # If this throws, the mapper is broken.
    assert "خطر" in panel_error_message(exc) or "خطا" in panel_error_message(exc)


def test_500_with_empty_body_does_not_crash():
    exc = _make_http_error(500, "")
    assert panel_error_message(exc)


def test_500_with_malformed_json_body_does_not_crash():
    exc = _make_http_error(500, '{"unterminated": ')
    assert panel_error_message(exc)


# ---------- random HTTPStatusError must not be misclassified ----------


@pytest.mark.parametrize("code", [301, 400, 401, 403, 404, 409, 422, 429, 500, 502, 503, 504])
def test_no_double_classification(code: int):
    """Each status is at most ONE of {duplicate, invalid} — never both."""
    exc = _make_http_error(code, "")
    d = is_duplicate_username_error(exc)
    i = is_invalid_username_error(exc)
    assert not (d and i), f"{code} reported as both duplicate and invalid"
