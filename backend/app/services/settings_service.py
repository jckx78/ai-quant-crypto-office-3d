"""Persistent system settings backed by SQLite/PostgreSQL."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select

from app.config import Settings, get_settings
from app.db.database import AsyncSessionLocal
from app.db.models import SystemConfigDB
from app.models.trading import SystemSettingsModel

SETTINGS_KEY = "system_settings"


class SettingsService:
    """Reads and persists configurable scanner & risk settings in DB."""

    def __init__(self, env_settings: Optional[Settings] = None) -> None:
        self._env = env_settings or get_settings()
        self._cached: Optional[SystemSettingsModel] = None

    def _default_model(self) -> SystemSettingsModel:
        return SystemSettingsModel(
            scanner_interval_seconds=self._env.scan_interval_seconds,
            top_pairs_limit=self._env.top_pairs_limit,
            min_quote_volume_24h_usdt=self._env.min_quote_volume_24h_usdt,
            account_equity_usdt=self._env.default_account_equity_usdt,
            max_risk_per_trade_pct=self._env.max_risk_per_trade_pct,
            max_capital_allocation_pct=self._env.max_capital_allocation_pct,
            min_risk_reward_ratio=self._env.min_risk_reward_ratio,
            max_simultaneous_trades=self._env.max_simultaneous_trades,
            paper_fee_pct=self._env.paper_fee_pct,
            paper_slippage_pct=self._env.paper_slippage_pct,
        )

    async def get_settings(self) -> SystemSettingsModel:
        if self._cached is not None:
            return self._cached

        async with AsyncSessionLocal() as session:
            row = await session.scalar(
                select(SystemConfigDB).where(SystemConfigDB.key == SETTINGS_KEY)
            )
            if row is None:
                model = self._default_model()
                session.add(
                    SystemConfigDB(
                        key=SETTINGS_KEY,
                        value_json=model.model_dump_json(),
                        updated_at=datetime.now(timezone.utc),
                    )
                )
                await session.commit()
                self._cached = model
                return model

            data = json.loads(row.value_json)
            model = SystemSettingsModel.model_validate(data)
            self._cached = model
            return model

    async def update_settings(self, updated: SystemSettingsModel) -> SystemSettingsModel:
        async with AsyncSessionLocal() as session:
            row = await session.scalar(
                select(SystemConfigDB).where(SystemConfigDB.key == SETTINGS_KEY)
            )
            now = datetime.now(timezone.utc)
            if row is None:
                row = SystemConfigDB(
                    key=SETTINGS_KEY,
                    value_json=updated.model_dump_json(),
                    updated_at=now,
                )
                session.add(row)
            else:
                row.value_json = updated.model_dump_json()
                row.updated_at = now
            await session.commit()

        self._cached = updated
        return updated
