"""get_all_panels honours the optional display_order and keeps row order otherwise."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.crud import panels as panels_crud
from app.db.crud.panels import PanelsManager
from app.db.models.panels import Panels


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'panels.db'}")

    async def setup():
        async with engine.begin() as conn:
            await conn.run_sync(Panels.metadata.create_all, tables=[Panels.__table__])
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            session.add_all(
                [
                    Panels(
                        code=77777,
                        name="main",
                        enable=True,
                        base_url="https://a",
                        username="-",
                        password="p",
                        cookie="c",
                    ),
                    Panels(
                        code=77778,
                        name="bridge",
                        enable=True,
                        base_url="https://b",
                        username="admin",
                        password="p",
                        cookie="c",
                    ),
                ]
            )
            await session.commit()
        return maker

    maker = asyncio.run(setup())
    monkeypatch.setattr(panels_crud, "Session", maker)
    return maker


def _update(maker, code: int, feature: dict) -> None:
    async def run():
        async with maker() as session:
            panel = await session.get(Panels, code)
            panel.feature_settings = feature
            await session.commit()

    asyncio.run(run())


def test_row_order_is_default(db) -> None:
    codes = asyncio.run(_codes())
    assert codes == [77777, 77778]


def test_display_order_wins_over_row_order(db) -> None:
    _update(db, 77778, {"display_order": 1})
    _update(db, 77777, {"display_order": 2})
    assert asyncio.run(_codes()) == [77778, 77777]


def test_update_to_other_fields_does_not_change_the_order(db) -> None:
    _update(db, 77778, {"display_order": 1})
    _update(db, 77777, {"display_order": 2})
    _update(db, 77778, {"display_order": 1, "sales": {"shop_enabled": True}})
    assert asyncio.run(_codes()) == [77778, 77777]


async def _codes() -> list[int]:
    return [int(panel.code) for panel in await PanelsManager().get_all_panels()]
