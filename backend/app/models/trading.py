"""Domain models for technical indicators, AI agents, signals, paper trading, and settings."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.models.market import Timeframe


class MarketTrend(str, Enum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    SIDEWAYS = "SIDEWAYS"


class SignalDirection(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    WAIT = "WAIT"


class SignalStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WAIT = "WAIT"


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    ANALYZING = "ANALYZING"
    COMPLETED = "COMPLETED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ERROR = "ERROR"


class ScannerState(str, Enum):
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    SCANNING = "SCANNING"
    PAUSED = "PAUSED"


class IndicatorSnapshot(BaseModel):
    symbol: str
    timeframe: Timeframe
    close: float
    ema20: float
    ema50: float
    ema200: float
    adx: float
    plus_di: float
    minus_di: float
    rsi: float
    macd_line: float
    macd_signal: float
    macd_hist: float
    atr: float
    atr_pct: float
    volume: float
    volume_sma20: float
    volume_ratio: float
    swing_high: float
    swing_low: float
    structure_label: str  # HH/HL, LH/LL, RANGE
    bos_detected: Optional[str] = None  # BULLISH_BOS / BEARISH_BOS / None
    choch_detected: Optional[str] = None  # BULLISH_CHOCH / BEARISH_CHOCH / None
    ema20_series: List[Dict[str, Any]] = Field(default_factory=list)
    ema50_series: List[Dict[str, Any]] = Field(default_factory=list)
    ema200_series: List[Dict[str, Any]] = Field(default_factory=list)


class AgentResult(BaseModel):
    agent_id: str
    agent_name: str
    role: str
    symbol: str
    status: AgentStatus
    task_summary: str
    decision: str
    metrics: Dict[str, Any] = Field(default_factory=dict)
    rejection_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentLiveState(BaseModel):
    agent_id: str
    agent_name: str
    role: str
    status: AgentStatus
    current_task: str
    current_symbol: Optional[str] = None
    latest_result: Optional[str] = None
    latest_metrics: Dict[str, Any] = Field(default_factory=dict)
    rejection_reason: Optional[str] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SignalRecord(BaseModel):
    id: Optional[int] = None
    scan_run_id: Optional[int] = None
    symbol: str
    timeframe: Timeframe
    direction: SignalDirection
    status: SignalStatus
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    tp1: Optional[float] = None
    tp2: Optional[float] = None
    tp3: Optional[float] = None
    risk_reward_ratio: Optional[float] = None
    confidence_score: float = 0.0
    position_size_usdt: Optional[float] = None
    position_qty: Optional[float] = None
    risk_amount_usdt: Optional[float] = None
    technical_explanation: str
    risk_assessment: str
    rejection_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agent_reports: List[AgentResult] = Field(default_factory=list)


class ScannerRow(BaseModel):
    rank: int
    symbol: str
    timeframe: Timeframe
    last_price: float
    price_change_pct_24h: float
    quote_volume_24h: float
    trend: MarketTrend
    rsi: float
    adx: float
    macd_hist: float
    signal_direction: SignalDirection
    signal_status: SignalStatus
    confidence_score: float = 0.0
    scanned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ScannerStatusResponse(BaseModel):
    state: ScannerState
    auto_enabled: bool
    scan_interval_seconds: int
    primary_timeframe: Timeframe
    last_scan_started: Optional[datetime] = None
    last_scan_finished: Optional[datetime] = None
    last_scan_duration_sec: Optional[float] = None
    total_coins_scanned: int = 0
    long_signals: int = 0
    short_signals: int = 0
    wait_signals: int = 0
    approved_signals: int = 0
    rejected_signals: int = 0
    progress_completed: int = 0
    progress_total: int = 0
    current_symbol: Optional[str] = None
    error_message: Optional[str] = None


class PaperTradeRecord(BaseModel):
    id: Optional[int] = None
    signal_id: Optional[int] = None
    symbol: str
    timeframe: str
    direction: SignalDirection
    status: str
    entry_price: float
    effective_entry_price: float
    stop_loss: float
    current_sl: float
    tp1: float
    tp2: float
    tp3: float
    tp1_hit: bool
    tp2_hit: bool
    tp3_hit: bool
    initial_qty: float
    remaining_qty: float
    position_size_usdt: float
    risk_amount_usdt: float
    fees_paid_usdt: float
    slippage_cost_usdt: float
    realized_pnl_usdt: float
    unrealized_pnl_usdt: float
    last_price: float
    exit_price: Optional[float] = None
    close_reason: Optional[str] = None
    opened_at: datetime
    closed_at: Optional[datetime] = None
    updated_at: datetime


class JournalSummary(BaseModel):
    account_equity_usdt: float
    initial_equity_usdt: float
    total_trades: int
    open_trades: int
    closed_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    profit_factor: float
    max_drawdown_pct: float
    total_realized_pnl_usdt: float
    total_unrealized_pnl_usdt: float
    total_simulated_pnl_usdt: float


class SystemSettingsModel(BaseModel):
    scanner_interval_seconds: int = Field(default=300, ge=30, le=86400)
    primary_timeframe: Timeframe = Timeframe.H1
    confirmation_timeframe: Timeframe = Timeframe.H4
    top_pairs_limit: int = Field(default=100, ge=5, le=200)
    min_quote_volume_24h_usdt: float = Field(default=1_000_000.0, ge=0.0)
    account_equity_usdt: float = Field(default=10_000.0, gt=0.0)
    max_risk_per_trade_pct: float = Field(default=1.0, gt=0.0, le=5.0)
    max_capital_allocation_pct: float = Field(default=25.0, gt=0.0, le=100.0)
    min_risk_reward_ratio: float = Field(default=1.8, ge=1.0, le=10.0)
    max_simultaneous_trades: int = Field(default=5, ge=1, le=50)
    paper_fee_pct: float = Field(default=0.1, ge=0.0, le=2.0)
    paper_slippage_pct: float = Field(default=0.05, ge=0.0, le=2.0)
    auto_scan_enabled: bool = True
    auto_paper_trade: bool = True
