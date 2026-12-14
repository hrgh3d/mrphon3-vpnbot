from __future__ import annotations

from types import SimpleNamespace

import pytest
from pasarguard import ConfigFormat

from app.services.panels import config_links


@pytest.mark.parametrize("panel_code", [77777, 77778])
async def test_single_config_links_are_fetched_for_both_panels(monkeypatch, panel_code: int):
    calls: list[dict] = []

    class FakePanelAPI:
        def __init__(self, *, base_url: str):
            self.base_url = base_url

        async def get_user_subscription_by_id(self, **kwargs):
            calls.append({"base_url": self.base_url, **kwargs})
            return [
                f"vless://uuid@{panel_code}.example:443#device-a",
                f"vless://uuid@{panel_code}.example:443#device-b",
            ]

    monkeypatch.setattr(config_links, "PasarguardAPI", FakePanelAPI)
    panel = SimpleNamespace(code=panel_code, base_url=f"https://panel-{panel_code}.example", cookie="panel-cookie")

    links = await config_links.fetch_user_config_links(panel, 12345)

    assert len(links) == 2
    assert calls == [
        {
            "base_url": panel.base_url,
            "user_id": 12345,
            "client_type": ConfigFormat.LINKS,
            "token": "panel-cookie",
        }
    ]
