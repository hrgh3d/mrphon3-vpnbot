"""Panel display order: an optional admin-chosen position that survives row updates."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models.panel.panels import PanelSettingsResponse, PanelSettingsSaveRequest
from app.services.panels.settings import (
    FEATURE_DISPLAY_ORDER,
    MAX_DISPLAY_ORDER,
    apply_feature_settings_patch,
    panel_display_order,
    parse_display_order,
    sort_panels_by_display_order,
)


def _panel(code: int, feature: dict | None = None):
    return SimpleNamespace(code=code, feature_settings=dict(feature or {}))


def test_unset_order_reads_as_none():
    assert panel_display_order(_panel(1)) is None
    assert panel_display_order(SimpleNamespace(feature_settings=None)) is None
    assert panel_display_order(None) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (1, 1),
        ("2", 2),
        (9999, 9999),
        (0, 1),
        (-5, 1),
        (100000, MAX_DISPLAY_ORDER),
        ("x", None),
        (None, None),
        (True, None),
    ],
)
def test_parse_display_order_clamps_and_rejects(raw, expected):
    assert parse_display_order(raw) == expected


def test_sort_puts_ordered_panels_first_and_keeps_rest_stable():
    panels = [
        _panel(77777),
        _panel(77778),
        _panel(5, {FEATURE_DISPLAY_ORDER: 2}),
        _panel(6, {FEATURE_DISPLAY_ORDER: 1}),
    ]

    ordered = sort_panels_by_display_order(panels)

    # 6 (order 1) then 5 (order 2), then the unordered panels in their original row order.
    assert [panel.code for panel in ordered] == [6, 5, 77777, 77778]


def test_sort_is_a_no_op_when_no_order_is_set():
    panels = [_panel(3), _panel(1), _panel(2)]
    assert [panel.code for panel in sort_panels_by_display_order(panels)] == [3, 1, 2]


def test_sort_ties_keep_row_order():
    panels = [_panel(10, {FEATURE_DISPLAY_ORDER: 1}), _panel(20, {FEATURE_DISPLAY_ORDER: 1})]
    assert [panel.code for panel in sort_panels_by_display_order(panels)] == [10, 20]


def test_patch_sets_and_clears_display_order():
    panel = _panel(1, {"sales": {"shop_enabled": False}})

    feature = apply_feature_settings_patch(panel, display_order=2)
    assert feature[FEATURE_DISPLAY_ORDER] == 2
    assert feature["sales"] == {"shop_enabled": False}

    feature = apply_feature_settings_patch(_panel(1, feature), display_order=None)
    assert FEATURE_DISPLAY_ORDER not in feature


def test_patch_leaves_display_order_untouched_when_not_sent():
    panel = _panel(1, {FEATURE_DISPLAY_ORDER: 4})
    feature = apply_feature_settings_patch(panel, sales={"shop_enabled": True})
    assert feature[FEATURE_DISPLAY_ORDER] == 4


def test_payload_accepts_valid_order_and_rejects_out_of_range():
    request = PanelSettingsSaveRequest(code=1, display_order=2)
    assert request.display_order == 2
    assert "display_order" in request.model_fields_set
    assert PanelSettingsSaveRequest(code=1).display_order is None
    assert "display_order" not in PanelSettingsSaveRequest(code=1).model_fields_set
    with pytest.raises(ValidationError):
        PanelSettingsSaveRequest(code=1, display_order=0)
    with pytest.raises(ValidationError):
        PanelSettingsSaveRequest(code=1, display_order=10000)


def test_response_exposes_display_order_with_none_default():
    assert PanelSettingsResponse(code=1).display_order is None
    assert PanelSettingsResponse(code=1, display_order=1).display_order == 1
