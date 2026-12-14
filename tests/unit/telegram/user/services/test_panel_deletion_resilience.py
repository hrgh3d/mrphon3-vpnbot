"""Panel-deletion resilience tests for user service flows.

Scenario driving these tests: an admin deletes (or a migration drops) a panel
row while customers still have the panel's services in the bot DB. Every flow
that touches ``PanelsManager().get_panel_by_code`` must degrade into a friendly
alert instead of an AttributeError on ``None.base_url`` — which, before the
safety net existed, left the customer with a spinner that never cleared.

The money-critical variants also assert the *order*: the panel is resolved and
checked BEFORE the wallet is debited, so a deleted panel can never take money.
"""

from __future__ import annotations

import ast
from pathlib import Path

CALLBACKS = Path(__file__).resolve().parents[5] / "app" / "telegram" / "user" / "services" / "callbacks.py"


def _src() -> str:
    return CALLBACKS.read_text(encoding="utf-8")


def _function_source(name: str) -> str:
    """Return the source of a top-level function by name."""
    tree = ast.parse(_src())
    lines = _src().splitlines()
    for node in tree.body:
        if isinstance(node, ast.AsyncFunctionDef | ast.FunctionDef) and node.name == name:
            return "\n".join(lines[node.lineno - 1 : node.end_lineno])
    raise AssertionError(f"function {name} not found")


def test_change_link_guards_missing_panel():
    body = _function_source("service_callback_handler")
    segments = body.split('data.startswith("ChangeLink:")')[1]
    head = segments[: segments.find('data.startswith("ChangeSub:")')]
    assert "if InfoPanel is None:" in head
    # guard must come before any attribute use
    assert head.index("if InfoPanel is None:") < head.index("InfoPanel.base_url")


def test_change_sub_guards_missing_panel():
    body = _function_source("service_callback_handler")
    segments = body.split('data.startswith("ChangeSub:")')[1]
    head = segments[: segments.find('data.startswith("KharidSize:")')]
    assert "if InfoPanel is None:" in head
    assert head.index("if InfoPanel is None:") < head.index("InfoPanel.base_url")


def test_qrcode_guards_missing_panel():
    body = _function_source("service_callback_handler")
    head = body.split('data.startswith("getQrcode:")')[1]
    assert "if PANEL is None:" in head
    assert head.index("if PANEL is None:") < head.index("PANEL.base_url")


def test_renewal_checks_panel_before_debit():
    """Both paid renewal paths must resolve the panel before charging."""
    body = _function_source("service_callback_handler")
    for marker in ("panel = await PanelsManager().get_panel_by_code(code=panelcode)",):
        positions = [i for i in range(len(body)) if body.startswith(marker, i)]
        assert positions, "renewal panel lookup disappeared"
        for pos in positions:
            window = body[pos : pos + 300]
            assert "if panel is None:" in window, (
                "renewal panel lookup without a None guard before debit: " + body[pos : pos + 120]
            )


def test_volume_and_time_upgrade_check_panel_before_debit():
    body = _function_source("service_callback_handler")
    marker = "InfoPanel = await PanelsManager().get_panel_by_code(panel_id.in_panel)"
    positions = [i for i in range(len(body)) if body.startswith(marker, i)]
    assert len(positions) == 2, "expected two upgrade paths (volume + time)"
    for pos in positions:
        window = body[pos : pos + 400]
        assert "if InfoPanel is None:" in window
        # the guard must appear before the closure that spends money
        guard_at = window.index("if InfoPanel is None:")
        # the guard must appear before the API call that spends money
        spend_at = window.index("InfoPanel.base_url")
        assert guard_at < spend_at


def test_no_user_money_message_says_nothing_was_charged():
    """The pre-debit guards must reassure the customer money was not taken."""
    body = _function_source("service_callback_handler")
    hits = body.count("مبلغی کسر نشد")
    assert hits >= 4, f"expected the reassurance text on every pre-debit guard, found {hits}"
