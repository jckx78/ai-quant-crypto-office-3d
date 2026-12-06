"""Paper trading engine with partial take profits, breakeven SL move, fees, slippage, and journal metrics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import desc, select

from app.db.database import AsyncSessionLocal
from app.db.models import PaperTradeDB, SignalDB
from app.models.trading import (
    JournalSummary,
    PaperTradeRecord,
    SignalDirection,
    SignalStatus,
    SystemSettingsModel,
)


def _to_record(row: PaperTradeDB) -> PaperTradeRecord:
    return PaperTradeRecord(
        id=row.id,
        signal_id=row.signal_id,
        symbol=row.symbol,
        timeframe=row.timeframe,
        direction=SignalDirection(row.direction),
        status=row.status,
        entry_price=row.entry_price,
        effective_entry_price=row.effective_entry_price,
        stop_loss=row.stop_loss,
        current_sl=row.current_sl,
        tp1=row.tp1,
        tp2=row.tp2,
        tp3=row.tp3,
        tp1_hit=row.tp1_hit,
        tp2_hit=row.tp2_hit,
        tp3_hit=row.tp3_hit,
        initial_qty=row.initial_qty,
        remaining_qty=row.remaining_qty,
        position_size_usdt=row.position_size_usdt,
        risk_amount_usdt=row.risk_amount_usdt,
        fees_paid_usdt=row.fees_paid_usdt,
        slippage_cost_usdt=row.slippage_cost_usdt,
        realized_pnl_usdt=row.realized_pnl_usdt,
        unrealized_pnl_usdt=row.unrealized_pnl_usdt,
        last_price=row.last_price,
        exit_price=row.exit_price,
        close_reason=row.close_reason,
        opened_at=row.opened_at,
        closed_at=row.closed_at,
        updated_at=row.updated_at,
    )


class PaperTradingEngine:
    """Simulates signal execution and tracks realized/unrealized P&L in SQLite/PostgreSQL."""

    async def count_open_trades(self) -> int:
        async with AsyncSessionLocal() as session:
            rows = (
                await session.scalars(
                    select(PaperTradeDB).where(PaperTradeDB.status.in_(["OPEN", "PARTIAL"]))
                )
            ).all()
            return len(rows)

    async def list_trades(self, limit: int = 100) -> List[PaperTradeRecord]:
        async with AsyncSessionLocal() as session:
            rows = (
                await session.scalars(
                    select(PaperTradeDB).order_by(desc(PaperTradeDB.opened_at)).limit(limit)
                )
            ).all()
            return [_to_record(r) for r in rows]

    async def open_trade_from_signal(
        self,
        signal_id: int,
        settings: SystemSettingsModel,
    ) -> Optional[PaperTradeRecord]:
        """Open a simulated paper trade for an APPROVED signal, preventing duplicates."""
        async with AsyncSessionLocal() as session:
            sig = await session.scalar(select(SignalDB).where(SignalDB.id == signal_id))
            if sig is None:
                return None
            if sig.status != SignalStatus.APPROVED.value or sig.direction not in ("LONG", "SHORT"):
                return None
            if (
                sig.entry_price is None
                or sig.stop_loss is None
                or sig.tp1 is None
                or sig.tp2 is None
                or sig.tp3 is None
                or sig.position_qty is None
                or sig.position_size_usdt is None
                or sig.risk_amount_usdt is None
            ):
                return None

            # Prevent duplicate signal execution or duplicate open position for same symbol
            existing_signal_trade = await session.scalar(
                select(PaperTradeDB).where(PaperTradeDB.signal_id == signal_id)
            )
            if existing_signal_trade is not None:
                return None

            active_symbol_trade = await session.scalar(
                select(PaperTradeDB).where(
                    PaperTradeDB.symbol == sig.symbol,
                    PaperTradeDB.status.in_(["OPEN", "PARTIAL"]),
                )
            )
            if active_symbol_trade is not None:
                return None

            open_count = len(
                (
                    await session.scalars(
                        select(PaperTradeDB).where(PaperTradeDB.status.in_(["OPEN", "PARTIAL"]))
                    )
                ).all()
            )
            if open_count >= settings.max_simultaneous_trades:
                return None

            slip_rate = settings.paper_slippage_pct / 100.0
            fee_rate = settings.paper_fee_pct / 100.0
            if sig.direction == "LONG":
                effective_entry = sig.entry_price * (1.0 + slip_rate)
            else:
                effective_entry = sig.entry_price * (1.0 - slip_rate)

            qty = sig.position_qty
            notional = qty * effective_entry
            entry_fee = notional * fee_rate
            slippage_cost = abs(effective_entry - sig.entry_price) * qty
            now = datetime.now(timezone.utc)

            trade = PaperTradeDB(
                signal_id=sig.id,
                symbol=sig.symbol,
                timeframe=sig.timeframe,
                direction=sig.direction,
                status="OPEN",
                entry_price=sig.entry_price,
                effective_entry_price=round(effective_entry, 8),
                stop_loss=sig.stop_loss,
                current_sl=sig.stop_loss,
                tp1=sig.tp1,
                tp2=sig.tp2,
                tp3=sig.tp3,
                initial_qty=qty,
                remaining_qty=qty,
                position_size_usdt=round(notional, 2),
                risk_amount_usdt=sig.risk_amount_usdt,
                fees_paid_usdt=round(entry_fee, 4),
                slippage_cost_usdt=round(slippage_cost, 4),
                realized_pnl_usdt=round(-entry_fee, 4),
                unrealized_pnl_usdt=0.0,
                last_price=sig.entry_price,
                opened_at=now,
                updated_at=now,
            )
            session.add(trade)
            await session.commit()
            await session.refresh(trade)
            return _to_record(trade)

    async def close_trade_manually(
        self,
        trade_id: int,
        exit_price: float,
        settings: SystemSettingsModel,
        reason: str = "MANUAL_CLOSE",
    ) -> Optional[PaperTradeRecord]:
        async with AsyncSessionLocal() as session:
            trade = await session.scalar(select(PaperTradeDB).where(PaperTradeDB.id == trade_id))
            if trade is None or trade.status == "CLOSED":
                return None

            self._settle_portion(
                trade=trade,
                qty_to_close=trade.remaining_qty,
                raw_exit_price=exit_price,
                fee_pct=settings.paper_fee_pct,
                slippage_pct=settings.paper_slippage_pct,
            )
            trade.status = "CLOSED"
            trade.exit_price = exit_price
            trade.close_reason = reason
            trade.unrealized_pnl_usdt = 0.0
            now = datetime.now(timezone.utc)
            trade.closed_at = now
            trade.updated_at = now
            await session.commit()
            await session.refresh(trade)
            return _to_record(trade)

    def _settle_portion(
        self,
        trade: PaperTradeDB,
        qty_to_close: float,
        raw_exit_price: float,
        fee_pct: float,
        slippage_pct: float,
    ) -> None:
        if qty_to_close <= 0:
            return
        slip_rate = slippage_pct / 100.0
        fee_rate = fee_pct / 100.0

        if trade.direction == "LONG":
            fill_price = raw_exit_price * (1.0 - slip_rate)
            gross_pnl = (fill_price - trade.effective_entry_price) * qty_to_close
        else:
            fill_price = raw_exit_price * (1.0 + slip_rate)
            gross_pnl = (trade.effective_entry_price - fill_price) * qty_to_close

        exit_fee = (fill_price * qty_to_close) * fee_rate
        slip_cost = abs(fill_price - raw_exit_price) * qty_to_close

        trade.fees_paid_usdt = round(trade.fees_paid_usdt + exit_fee, 4)
        trade.slippage_cost_usdt = round(trade.slippage_cost_usdt + slip_cost, 4)
        trade.realized_pnl_usdt = round(trade.realized_pnl_usdt + gross_pnl - exit_fee, 4)
        trade.remaining_qty = max(0.0, round(trade.remaining_qty - qty_to_close, 8))

    async def process_price_updates(
        self,
        price_map: Dict[str, float],
        settings: SystemSettingsModel,
    ) -> List[PaperTradeRecord]:
        """Evaluate open trades against latest Binance prices for SL / TP1 / TP2 / TP3 hits."""
        if not price_map:
            return []

        updated_records: List[PaperTradeRecord] = []
        now = datetime.now(timezone.utc)

        async with AsyncSessionLocal() as session:
            open_trades = (
                await session.scalars(
                    select(PaperTradeDB).where(PaperTradeDB.status.in_(["OPEN", "PARTIAL"]))
                )
            ).all()

            for trade in open_trades:
                price = price_map.get(trade.symbol)
                if price is None or price <= 0:
                    continue

                trade.last_price = price
                is_long = trade.direction == "LONG"

                # 1. Check Stop Loss first (conservative risk handling)
                sl_hit = (is_long and price <= trade.current_sl) or (
                    not is_long and price >= trade.current_sl
                )
                if sl_hit:
                    self._settle_portion(
                        trade=trade,
                        qty_to_close=trade.remaining_qty,
                        raw_exit_price=trade.current_sl,
                        fee_pct=settings.paper_fee_pct,
                        slippage_pct=settings.paper_slippage_pct,
                    )
                    trade.status = "CLOSED"
                    trade.exit_price = trade.current_sl
                    trade.close_reason = "BREAKEVEN_SL_HIT" if trade.tp1_hit else "STOP_LOSS_HIT"
                    trade.unrealized_pnl_usdt = 0.0
                    trade.closed_at = now
                    trade.updated_at = now
                    updated_records.append(_to_record(trade))
                    continue

                # 2. Check Partial Take Profits (40% TP1, 35% TP2, remaining 25% TP3)
                tp1_hit = (is_long and price >= trade.tp1) or (not is_long and price <= trade.tp1)
                if tp1_hit and not trade.tp1_hit:
                    qty_tp1 = min(trade.remaining_qty, round(trade.initial_qty * 0.40, 8))
                    self._settle_portion(
                        trade=trade,
                        qty_to_close=qty_tp1,
                        raw_exit_price=trade.tp1,
                        fee_pct=settings.paper_fee_pct,
                        slippage_pct=settings.paper_slippage_pct,
                    )
                    trade.tp1_hit = True
                    # Move stop loss to breakeven once TP1 is captured
                    trade.current_sl = trade.effective_entry_price
                    trade.status = "PARTIAL"

                tp2_hit = (is_long and price >= trade.tp2) or (not is_long and price <= trade.tp2)
                if tp2_hit and not trade.tp2_hit and trade.remaining_qty > 0:
                    qty_tp2 = min(trade.remaining_qty, round(trade.initial_qty * 0.35, 8))
                    self._settle_portion(
                        trade=trade,
                        qty_to_close=qty_tp2,
                        raw_exit_price=trade.tp2,
                        fee_pct=settings.paper_fee_pct,
                        slippage_pct=settings.paper_slippage_pct,
                    )
                    trade.tp2_hit = True
                    trade.status = "PARTIAL"

                tp3_hit = (is_long and price >= trade.tp3) or (not is_long and price <= trade.tp3)
                if tp3_hit and not trade.tp3_hit and trade.remaining_qty > 0:
                    self._settle_portion(
                        trade=trade,
                        qty_to_close=trade.remaining_qty,
                        raw_exit_price=trade.tp3,
                        fee_pct=settings.paper_fee_pct,
                        slippage_pct=settings.paper_slippage_pct,
                    )
                    trade.tp3_hit = True
                    trade.status = "CLOSED"
                    trade.exit_price = trade.tp3
                    trade.close_reason = "TP3_FULL_TARGET"
                    trade.unrealized_pnl_usdt = 0.0
                    trade.closed_at = now

                if trade.status != "CLOSED":
                    if is_long:
                        unrealized = (price - trade.effective_entry_price) * trade.remaining_qty
                    else:
                        unrealized = (trade.effective_entry_price - price) * trade.remaining_qty
                    trade.unrealized_pnl_usdt = round(unrealized, 4)

                trade.updated_at = now
                updated_records.append(_to_record(trade))

            await session.commit()

        return updated_records

    async def get_journal_summary(self, settings: SystemSettingsModel) -> JournalSummary:
        async with AsyncSessionLocal() as session:
            trades = (
                await session.scalars(select(PaperTradeDB).order_by(PaperTradeDB.opened_at))
            ).all()

        initial_eq = settings.account_equity_usdt
        open_trades = [t for t in trades if t.status in ("OPEN", "PARTIAL")]
        closed_trades = [t for t in trades if t.status == "CLOSED"]

        winning = [t for t in closed_trades if t.realized_pnl_usdt > 0]
        losing = [t for t in closed_trades if t.realized_pnl_usdt <= 0]

        gross_profit = sum(t.realized_pnl_usdt for t in winning)
        gross_loss = abs(sum(t.realized_pnl_usdt for t in losing))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (round(gross_profit, 2) if gross_profit > 0 else 0.0)
        win_rate = round((len(winning) / len(closed_trades)) * 100.0, 2) if closed_trades else 0.0

        total_realized = round(sum(t.realized_pnl_usdt for t in trades), 2)
        total_unrealized = round(sum(t.unrealized_pnl_usdt for t in open_trades), 2)
        total_sim = round(total_realized + total_unrealized, 2)

        # Max drawdown across realized equity curve
        equity_curve = [initial_eq]
        running_eq = initial_eq
        for t in closed_trades:
            running_eq += t.realized_pnl_usdt
            equity_curve.append(running_eq)

        peak = initial_eq
        max_dd_pct = 0.0
        for eq in equity_curve:
            if eq > peak:
                peak = eq
            if peak > 0:
                dd = ((peak - eq) / peak) * 100.0
                if dd > max_dd_pct:
                    max_dd_pct = dd

        return JournalSummary(
            account_equity_usdt=round(initial_eq + total_sim, 2),
            initial_equity_usdt=round(initial_eq, 2),
            total_trades=len(trades),
            open_trades=len(open_trades),
            closed_trades=len(closed_trades),
            winning_trades=len(winning),
            losing_trades=len(losing),
            win_rate_pct=win_rate,
            profit_factor=profit_factor,
            max_drawdown_pct=round(max_dd_pct, 2),
            total_realized_pnl_usdt=total_realized,
            total_unrealized_pnl_usdt=total_unrealized,
            total_simulated_pnl_usdt=total_sim,
        )
