"""Strict mathematical risk management and position sizing engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.models.trading import SignalDirection, SystemSettingsModel


@dataclass
class RiskEvaluation:
    approved: bool
    position_size_usdt: float
    position_qty: float
    risk_amount_usdt: float
    stop_distance_pct: float
    risk_reward_ratio: float
    tp1: float
    tp2: float
    tp3: float
    assessment: str
    rejection_reason: Optional[str] = None


def evaluate_trade_risk(
    direction: SignalDirection,
    entry_price: float,
    stop_loss: float,
    settings: SystemSettingsModel,
    open_trades_count: int,
    candidate_tp1: Optional[float] = None,
) -> RiskEvaluation:
    """
    Calculate position sizing from stop-loss distance and enforce strict risk limits.
    Never confuses capital allocation (max 25%) with actual capital at risk (max 1%).
    """
    if direction == SignalDirection.WAIT:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=0.0,
            risk_reward_ratio=0.0,
            tp1=entry_price,
            tp2=entry_price,
            tp3=entry_price,
            assessment="No directional trade proposed (WAIT).",
            rejection_reason=None,
        )

    if entry_price <= 0 or stop_loss <= 0:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=0.0,
            risk_reward_ratio=0.0,
            tp1=entry_price,
            tp2=entry_price,
            tp3=entry_price,
            assessment="Invalid non-positive entry or stop-loss price.",
            rejection_reason="Invalid entry or stop-loss price.",
        )

    if direction == SignalDirection.LONG and stop_loss >= entry_price:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=0.0,
            risk_reward_ratio=0.0,
            tp1=entry_price,
            tp2=entry_price,
            tp3=entry_price,
            assessment="LONG stop loss must be strictly below entry price.",
            rejection_reason="Invalid LONG stop-loss placement (>= entry).",
        )

    if direction == SignalDirection.SHORT and stop_loss <= entry_price:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=0.0,
            risk_reward_ratio=0.0,
            tp1=entry_price,
            tp2=entry_price,
            tp3=entry_price,
            assessment="SHORT stop loss must be strictly above entry price.",
            rejection_reason="Invalid SHORT stop-loss placement (<= entry).",
        )

    stop_distance = abs(entry_price - stop_loss)
    stop_distance_pct = (stop_distance / entry_price) * 100.0

    # Derive disciplined TP levels aligned with minimum R:R
    min_rr = settings.min_risk_reward_ratio
    sign = 1.0 if direction == SignalDirection.LONG else -1.0
    tp1 = entry_price + sign * (stop_distance * min_rr)
    if candidate_tp1 is not None:
        cand_rr = abs(candidate_tp1 - entry_price) / stop_distance
        if (direction == SignalDirection.LONG and candidate_tp1 > tp1) or (
            direction == SignalDirection.SHORT and candidate_tp1 < tp1
        ):
            if cand_rr <= 5.0:
                tp1 = candidate_tp1

    tp2 = entry_price + sign * (stop_distance * max(min_rr + 0.8, 2.6))
    tp3 = entry_price + sign * (stop_distance * max(min_rr + 1.7, 3.5))

    rr_ratio = round(abs(tp1 - entry_price) / stop_distance, 2)

    # Check open trade slot capacity
    if open_trades_count >= settings.max_simultaneous_trades:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=round(stop_distance_pct, 3),
            risk_reward_ratio=rr_ratio,
            tp1=round(tp1, 8),
            tp2=round(tp2, 8),
            tp3=round(tp3, 8),
            assessment=(
                f"Rejected: max simultaneous trades reached "
                f"({open_trades_count}/{settings.max_simultaneous_trades})."
            ),
            rejection_reason=(
                f"Maximum simultaneous open trades limit reached "
                f"({open_trades_count}/{settings.max_simultaneous_trades})."
            ),
        )

    # Check stop distance sanity (avoid noise stop-outs < 0.25% or oversized > 12%)
    if stop_distance_pct < 0.25:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=round(stop_distance_pct, 3),
            risk_reward_ratio=rr_ratio,
            tp1=round(tp1, 8),
            tp2=round(tp2, 8),
            tp3=round(tp3, 8),
            assessment=f"Rejected: stop distance ({stop_distance_pct:.2f}%) is tighter than 0.25% noise floor.",
            rejection_reason=f"Stop-loss distance too tight ({stop_distance_pct:.2f}% < 0.25%).",
        )

    if stop_distance_pct > 12.0:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=round(stop_distance_pct, 3),
            risk_reward_ratio=rr_ratio,
            tp1=round(tp1, 8),
            tp2=round(tp2, 8),
            tp3=round(tp3, 8),
            assessment=f"Rejected: stop distance ({stop_distance_pct:.2f}%) exceeds 12.0% volatility cap.",
            rejection_reason=f"Stop-loss distance too wide ({stop_distance_pct:.2f}% > 12.0%).",
        )

    if rr_ratio < min_rr:
        return RiskEvaluation(
            approved=False,
            position_size_usdt=0.0,
            position_qty=0.0,
            risk_amount_usdt=0.0,
            stop_distance_pct=round(stop_distance_pct, 3),
            risk_reward_ratio=rr_ratio,
            tp1=round(tp1, 8),
            tp2=round(tp2, 8),
            tp3=round(tp3, 8),
            assessment=f"Rejected: R:R {rr_ratio:.2f} below minimum 1:{min_rr:.2f}.",
            rejection_reason=f"Risk-to-reward ratio {rr_ratio:.2f} < minimum {min_rr:.2f}.",
        )

    # Mathematical position sizing:
    # max_risk_usdt = equity * (max_risk_per_trade_pct / 100)
    # raw_qty = max_risk_usdt / stop_distance
    # Capped by max_capital_allocation_pct of equity
    equity = settings.account_equity_usdt
    max_risk_usdt = equity * (settings.max_risk_per_trade_pct / 100.0)
    max_notional_usdt = equity * (settings.max_capital_allocation_pct / 100.0)

    raw_qty = max_risk_usdt / stop_distance
    raw_notional = raw_qty * entry_price

    if raw_notional > max_notional_usdt:
        position_size_usdt = max_notional_usdt
        position_qty = position_size_usdt / entry_price
        actual_risk_usdt = position_qty * stop_distance
    else:
        position_size_usdt = raw_notional
        position_qty = raw_qty
        actual_risk_usdt = max_risk_usdt

    assessment = (
        f"Approved: Equity ${equity:,.2f} | Max Risk {settings.max_risk_per_trade_pct:.1f}% "
        f"(${actual_risk_usdt:,.2f}) | Allocation ${position_size_usdt:,.2f} "
        f"({(position_size_usdt / equity) * 100:.1f}% of equity) | "
        f"Stop Dist {stop_distance_pct:.2f}% | R:R 1:{rr_ratio:.2f}"
    )

    return RiskEvaluation(
        approved=True,
        position_size_usdt=round(position_size_usdt, 2),
        position_qty=round(position_qty, 8),
        risk_amount_usdt=round(actual_risk_usdt, 2),
        stop_distance_pct=round(stop_distance_pct, 3),
        risk_reward_ratio=rr_ratio,
        tp1=round(tp1, 8),
        tp2=round(tp2, 8),
        tp3=round(tp3, 8),
        assessment=assessment,
        rejection_reason=None,
    )
