"""Tests for mathematical risk sizing, DB persistence, and paper trading lifecycle."""

from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings
from app.db import database as db_mod
from app.db.database import Base, prepare_async_db_url
from app.db.models import SignalDB
from app.engine import paper_trader as pt_mod
from app.engine.paper_trader import PaperTradingEngine
from app.engine.risk_manager import evaluate_trade_risk
from app.models.trading import SignalDirection, SystemSettingsModel


def test_risk_manager_math_and_caps() -> None:
    # $1,000 equity, 1% risk = $10 max planned loss
    # Entry $100, SL $95 (5% stop distance):
    # raw_qty = 10 / 5 = 2.0 units -> notional = $200 (20% of equity <= 25% cap)
    settings = SystemSettingsModel(
        account_equity_usdt=1000.0,
        max_risk_per_trade_pct=1.0,
        max_capital_allocation_pct=25.0,
        min_risk_reward_ratio=1.8,
        max_simultaneous_trades=5,
    )
    ev = evaluate_trade_risk(
        direction=SignalDirection.LONG,
        entry_price=100.0,
        stop_loss=95.0,
        settings=settings,
        open_trades_count=0,
    )
    assert ev.approved is True
    assert ev.risk_amount_usdt == pytest.approx(10.0)
    assert ev.position_size_usdt == pytest.approx(200.0)
    assert ev.position_qty == pytest.approx(2.0)
    assert ev.risk_reward_ratio >= 1.8
    assert ev.tp1 == pytest.approx(109.0)  # 100 + 5 * 1.8

    # Tight stop (0.5% distance): raw notional would be $2,000, must be capped at 25% ($250)!
    ev_capped = evaluate_trade_risk(
        direction=SignalDirection.LONG,
        entry_price=100.0,
        stop_loss=99.5,
        settings=settings,
        open_trades_count=0,
    )
    assert ev_capped.approved is True
    assert ev_capped.position_size_usdt == pytest.approx(250.0)
    assert ev_capped.risk_amount_usdt < 10.0  # Actual risk is capped to $1.25


def test_risk_manager_rejects_invalid_sl_and_capacity() -> None:
    settings = SystemSettingsModel(max_simultaneous_trades=1)
    bad_sl = evaluate_trade_risk(
        direction=SignalDirection.LONG,
        entry_price=100.0,
        stop_loss=102.0,
        settings=settings,
        open_trades_count=0,
    )
    assert bad_sl.approved is False

    full = evaluate_trade_risk(
        direction=SignalDirection.SHORT,
        entry_price=100.0,
        stop_loss=103.0,
        settings=settings,
        open_trades_count=1,
    )
    assert full.approved is False
    assert full.rejection_reason is not None


@pytest.mark.asyncio
async def test_paper_trading_partial_tps_and_breakeven(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "test_paper.db"
    test_engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", future=True)
    test_session_maker = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", test_session_maker)
    monkeypatch.setattr(pt_mod, "AsyncSessionLocal", test_session_maker)

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed an APPROVED LONG signal
    async with test_session_maker() as session:
        sig = SignalDB(
            symbol="BTCUSDT",
            timeframe="1h",
            direction="LONG",
            status="APPROVED",
            entry_price=100.0,
            stop_loss=95.0,
            tp1=109.0,
            tp2=113.0,
            tp3=117.5,
            risk_reward_ratio=1.8,
            confidence_score=80.0,
            position_size_usdt=200.0,
            position_qty=2.0,
            risk_amount_usdt=10.0,
            technical_explanation="Bullish breakout",
            risk_assessment="Approved",
            created_at=datetime.now(timezone.utc),
        )
        session.add(sig)
        await session.commit()
        await session.refresh(sig)
        sig_id = sig.id

    settings = SystemSettingsModel(
        account_equity_usdt=1000.0,
        paper_fee_pct=0.1,
        paper_slippage_pct=0.0,
    )
    trader = PaperTradingEngine()

    trade = await trader.open_trade_from_signal(sig_id, settings)
    assert trade is not None
    assert trade.status == "OPEN"
    assert trade.initial_qty == pytest.approx(2.0)

    # Duplicate open must be prevented
    dup = await trader.open_trade_from_signal(sig_id, settings)
    assert dup is None

    # Hit TP1 -> closes 40% (0.8 units) and moves SL to breakeven (100.0)
    await trader.process_price_updates({"BTCUSDT": 109.5}, settings)
    trades = await trader.list_trades()
    assert trades[0].tp1_hit is True
    assert trades[0].status == "PARTIAL"
    assert trades[0].remaining_qty == pytest.approx(1.2)
    assert trades[0].current_sl == pytest.approx(100.0)

    # Hit TP2 and TP3 -> fully closed with positive realized P&L
    await trader.process_price_updates({"BTCUSDT": 118.0}, settings)
    trades = await trader.list_trades()
    assert trades[0].status == "CLOSED"
    assert trades[0].tp3_hit is True
    assert trades[0].realized_pnl_usdt > 20.0

    journal = await trader.get_journal_summary(settings)
    assert journal.closed_trades == 1
    assert journal.winning_trades == 1
    assert journal.win_rate_pct == pytest.approx(100.0)
    assert journal.total_realized_pnl_usdt > 20.0

    await test_engine.dispose()


def test_neon_postgres_url_normalization() -> None:
    s = Settings(
        database_url="postgresql://user:pass@ep-test.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    assert s.database_url.startswith("postgresql+asyncpg://")
    cleaned, connect_args = prepare_async_db_url(s.database_url)
    assert "sslmode" not in cleaned
    assert "channel_binding" not in cleaned
    assert connect_args == {"ssl": "require"}
