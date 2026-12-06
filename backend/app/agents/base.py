"""Shared context and base definitions for the 10 AI Quant Agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.engine.risk_manager import RiskEvaluation
from app.models.market import EligiblePair, KlineResponse, Timeframe
from app.models.trading import (
    AgentResult,
    IndicatorSnapshot,
    MarketTrend,
    SignalDirection,
    SystemSettingsModel,
)


@dataclass
class AgentContext:
    """Mutable analytical context passed sequentially through Agents 01 to 10."""

    pair: EligiblePair
    timeframe: Timeframe
    confirmation_timeframe: Timeframe
    klines: KlineResponse
    confirmation_klines: Optional[KlineResponse]
    indicators: IndicatorSnapshot
    confirmation_indicators: Optional[IndicatorSnapshot]
    settings: SystemSettingsModel
    open_trades_count: int = 0

    # Outputs populated deterministically by agents
    data_valid: bool = True
    regime: MarketTrend = MarketTrend.SIDEWAYS
    regime_strength: float = 0.0
    breakout_bias: SignalDirection = SignalDirection.WAIT
    breakout_score: float = 0.0
    structure_bias: SignalDirection = SignalDirection.WAIT
    oscillator_bias: SignalDirection = SignalDirection.WAIT
    momentum_score: float = 0.0

    proposed_direction: SignalDirection = SignalDirection.WAIT
    proposed_entry: Optional[float] = None
    proposed_sl: Optional[float] = None
    proposed_tp1: Optional[float] = None
    confidence_score: float = 0.0

    risk_eval: Optional[RiskEvaluation] = None
    audit_passed: bool = False
    committee_approved: bool = False
    rejection_reasons: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    results: List[AgentResult] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)
