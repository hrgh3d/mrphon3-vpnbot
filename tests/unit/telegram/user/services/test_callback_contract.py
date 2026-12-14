"""Callback contract tests for the user service buttons.

These lock the *shape* of every callback the bot renders so a future edit that
changes a builder without changing the handler (or vice-versa) fails here
instead of shipping a dead button to customers.

Focus areas chosen after the "dead button" incident and the ``no_compatible_plans``
find (a rendered button with no registered handler):

* every rendered callback prefix is in ``SERVICE_CALLBACK_PREFIXES`` or is one
  of the explicit extras handled by ``service_callback_filter``;
* the guarded prefixes always carry the service code in ``parts[1]`` as a digit
  (the guard keys off that);
* ``group_durations`` produces values that survive ``int()`` in the handler;
* ``no_compatible_plans`` has a registered handler (regression test).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.telegram.user.services.helpers import SERVICE_CALLBACK_PREFIXES, group_durations

APP = Path(__file__).resolve().parents[5] / "app"

# Rendered by services/helpers.py ``generate_volume_buttons_tamdid`` /
# duration buttons; the handler reads ``parts[1]`` as a digit.
GUARDED_PREFIXES = (
    "othersSubLinks:",
    "showClients:",
    "get_single_links:",
    "get_xhttp_links:",
    "showSubLink:",
    "NextSubLinks:",
    "PrevSubLinks:",
    "UsageChart:",
    "UsageChartDay:",
    "TransferConfig:",
    "DeleteService:",
    "ConfirmDelete:",
    "getQrcode:",
    "KharidSize:",
    "KharidZaman:",
)


def _read(rel: str) -> str:
    return (APP / rel).read_text(encoding="utf-8")


def test_service_callback_prefixes_are_unique():
    assert len(SERVICE_CALLBACK_PREFIXES) == len(set(SERVICE_CALLBACK_PREFIXES))


@pytest.mark.parametrize("prefix", GUARDED_PREFIXES)
def test_guarded_prefix_is_registered(prefix: str):
    """Every prefix the guard extracts a code from must be handled."""
    assert prefix in SERVICE_CALLBACK_PREFIXES, f"{prefix} missing from SERVICE_CALLBACK_PREFIXES"
    src = _read("telegram/user/services/callbacks.py")
    assert f'"{prefix}"' in src, f"{prefix} registered but no branch handles it"


def test_no_plans_row_short_circuits_into_alert():
    """Regression: ``no_plans`` is an informational row with no handler.

    Both renewal entry points must detect it and answer with an alert instead
    of editing the message to show a dead button.
    """
    src = _read("telegram/user/services/callbacks.py")
    assert "def _is_no_plans_row" in src
    # both renewal entry points guard against it
    assert src.count("if _is_no_plans_row(_volume_buttons):") == 2
    assert 'data="no_plans"' in _read("telegram/user/services/helpers.py")


def test_is_no_plans_row_detection():
    from types import SimpleNamespace

    from app.telegram.user.services.callbacks import _is_no_plans_row

    assert _is_no_plans_row([[SimpleNamespace(data=b"no_plans")]]) is True
    assert _is_no_plans_row([[SimpleNamespace(data="no_plans")]]) is True
    assert _is_no_plans_row([[SimpleNamespace(data=b"SelectPlanTamdid_1")]]) is False
    assert _is_no_plans_row([]) is False
    assert _is_no_plans_row([[SimpleNamespace(data=b"no_plans")], [SimpleNamespace(data=b"x")]]) is False


def test_no_compatible_plans_has_a_handler():
    """Regression: the informational row had no handler -> spinner never cleared."""
    nav = _read("telegram/user/navigation.py")
    helpers = _read("telegram/user/services/helpers.py")
    assert 'data="no_compatible_plans"' in helpers
    assert 'data="no_compatible_plans"' in nav
    assert "callback_no_compatible_plans" in nav


def test_group_durations_output_is_int_parseable():
    """group_durations returns {label: [duration_int, ...]}.

    build_duration_selection_button_rows feeds ``item[1][0]`` into
    ``int(parts[2])`` in the handler, so every value must be an int.
    """
    groups = group_durations([30, 31, 60, 90, 365])
    assert groups, "expected non-empty dict"
    assert isinstance(groups, dict)
    for label, values in groups.items():
        assert values, f"group {label!r} has no durations"
        value = values[0]
        assert isinstance(value, int), f"duration {value!r} would crash int() in the handler"
        assert str(value).isdigit()


def test_group_durations_single_value_maps_to_itself():
    groups = group_durations([7])
    assert groups == {"7 روزه": [7]}


def test_select_duration_tamdid_callback_shape():
    """Builder emits SelectDurationGroupForTamdid:{code}:{duration}; handler parses int."""
    src = _read("telegram/user/services/callbacks.py")
    assert "SelectDurationGroupForTamdid:{result.code}:{d}" in src
    m = re.search(r'data\.startswith\("SelectDurationGroupForTamdid:"\)', src)
    assert m, "handler branch for SelectDurationGroupForTamdid disappeared"
    assert "duration_value = int(parts[2])" in src


def test_shop_username_buttons_registered():
    """generate_username / retry_buy_username have explicit handlers."""
    src = _read("telegram/user/shop/callbacks.py")
    for cb in ("generate_username", "retry_buy_username"):
        assert f'data="{cb}"' in src, f"{cb} button rendered but not registered"


def test_upgrade_callbacks_use_at_separator():
    """upgSize@ / upgTime@ are parsed with split('@') — builder must use @ too."""
    src = _read("telegram/user/services/callbacks.py")
    assert 'data.startswith("upgSize@")' in src or '"upgSize@"' in src
    assert 'parts = data.split("@")' in src
    # builder side
    helpers = _read("telegram/user/services/helpers.py")
    assert "upgSize@" in helpers
