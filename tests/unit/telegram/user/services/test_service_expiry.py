from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.telegram.user.services.helpers import normalize_user_expiry


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1_800_000_000, datetime.fromtimestamp(1_800_000_000, tz=UTC)),
        (datetime(2027, 1, 15, 12), datetime(2027, 1, 15, 12, tzinfo=UTC)),
        (datetime(2027, 1, 15, 12, tzinfo=UTC), datetime(2027, 1, 15, 12, tzinfo=UTC)),
        ("2027-01-15T12:00:00", datetime(2027, 1, 15, 12, tzinfo=UTC)),
    ],
)
def test_normalize_user_expiry_accepts_pasarguard_datetime_and_timestamp(value, expected):
    assert normalize_user_expiry(value) == expected


def test_normalize_user_expiry_keeps_unlimited_as_none():
    assert normalize_user_expiry(None) is None
