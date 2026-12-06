"""SQLAlchemy ORM models for scans, signals, agent evaluations, paper trades, and settings."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ScanRunDB(Base):
    __tablename__ = "scan_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="RUNNING")
    primary_timeframe: Mapped[str] = mapped_column(String(16), default="1h")
    pairs_scanned: Mapped[int] = mapped_column(Integer, default=0)
    long_count: Mapped[int] = mapped_column(Integer, default=0)
    short_count: Mapped[int] = mapped_column(Integer, default=0)
    wait_count: Mapped[int] = mapped_column(Integer, default=0)
    approved_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class MarketScanSnapshotDB(Base):
    __tablename__ = "market_scan_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_run_id: Mapped[int] = mapped_column(ForeignKey("scan_runs.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16))
    rank: Mapped[int] = mapped_column(Integer)
    last_price: Mapped[float] = mapped_column(Float)
    price_change_pct_24h: Mapped[float] = mapped_column(Float)
    quote_volume_24h: Mapped[float] = mapped_column(Float)
    trend: Mapped[str] = mapped_column(String(24))
    rsi: Mapped[float] = mapped_column(Float)
    adx: Mapped[float] = mapped_column(Float)
    macd_hist: Mapped[float] = mapped_column(Float)
    signal_direction: Mapped[str] = mapped_column(String(16))
    signal_status: Mapped[str] = mapped_column(String(24))
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SignalDB(Base):
    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("scan_runs.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), index=True)
    direction: Mapped[str] = mapped_column(String(16), index=True)  # LONG / SHORT / WAIT
    status: Mapped[str] = mapped_column(String(24), index=True)  # APPROVED / REJECTED / WAIT
    entry_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tp1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tp2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tp3: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_reward_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    position_size_usdt: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    position_qty: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_amount_usdt: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    technical_explanation: Mapped[str] = mapped_column(Text)
    risk_assessment: Mapped[str] = mapped_column(Text)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    indicators_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class AgentEvaluationDB(Base):
    __tablename__ = "agent_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("scan_runs.id", ondelete="SET NULL"), nullable=True)
    signal_id: Mapped[Optional[int]] = mapped_column(ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[str] = mapped_column(String(16), index=True)  # AGENT_01 .. AGENT_10
    agent_name: Mapped[str] = mapped_column(String(64))
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(24))  # IDLE / ANALYZING / COMPLETED / APPROVED / REJECTED / ERROR
    task_summary: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(32))
    metrics_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class PaperTradeDB(Base):
    __tablename__ = "paper_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    signal_id: Mapped[Optional[int]] = mapped_column(ForeignKey("signals.id", ondelete="SET NULL"), nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16))
    direction: Mapped[str] = mapped_column(String(16))  # LONG / SHORT
    status: Mapped[str] = mapped_column(String(24), default="OPEN", index=True)  # OPEN / PARTIAL / CLOSED
    entry_price: Mapped[float] = mapped_column(Float)
    effective_entry_price: Mapped[float] = mapped_column(Float)
    stop_loss: Mapped[float] = mapped_column(Float)
    current_sl: Mapped[float] = mapped_column(Float)
    tp1: Mapped[float] = mapped_column(Float)
    tp2: Mapped[float] = mapped_column(Float)
    tp3: Mapped[float] = mapped_column(Float)
    tp1_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    tp2_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    tp3_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    initial_qty: Mapped[float] = mapped_column(Float)
    remaining_qty: Mapped[float] = mapped_column(Float)
    position_size_usdt: Mapped[float] = mapped_column(Float)
    risk_amount_usdt: Mapped[float] = mapped_column(Float)
    fees_paid_usdt: Mapped[float] = mapped_column(Float, default=0.0)
    slippage_cost_usdt: Mapped[float] = mapped_column(Float, default=0.0)
    realized_pnl_usdt: Mapped[float] = mapped_column(Float, default=0.0)
    unrealized_pnl_usdt: Mapped[float] = mapped_column(Float, default=0.0)
    last_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    close_reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SystemConfigDB(Base):
    __tablename__ = "system_configs"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
