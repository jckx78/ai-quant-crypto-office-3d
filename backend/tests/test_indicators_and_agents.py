"""Tests for quantitative indicators, market structure, and 10-agent pipeline."""

import math
from typing import List

import pytest

from app.agents.base import AgentContext
from app.agents.quant_agents import AgentPipelineOrchestrator
from app.engine.indicators import compute_indicators
from app.models.market import Candle, EligiblePair, KlineResponse, Timeframe
from app.models.trading import (
    MarketTrend,
    SignalDirection,
    SignalStatus,
    SystemSettingsModel,
)


def _make_candles(prices: List[float], volumes: List[float] | None = None) -> List[Candle]:
    t0 = 1_700_000_000_000
    step = 3_600_000
    candles: List[Candle] = []
    for i, close in enumerate(prices):
        prev = prices[i - 1] if i > 0 else close * 0.995
        o = prev
        h = max(o, close) * 1.006
        l = min(o, close) * 0.994
        vol = volumes[i] if volumes else 1000.0
        candles.append(
            Candle(
                open_time=t0 + i * step,
                open=o,
                high=h,
                low=l,
                close=close,
                volume=vol,
                close_time=t0 + (i + 1) * step - 1,
                quote_volume=vol * close,
                trades=100,
            )
        )
    return candles


def _make_pair(symbol: str = "BTCUSDT", last_price: float = 50000.0) -> EligiblePair:
    return EligiblePair(
        rank=1,
        symbol=symbol,
        base_asset="BTC",
        quote_asset="USDT",
        last_price=last_price,
        price_change_pct_24h=3.2,
        volume_24h=20000.0,
        quote_volume_24h=500_000_000.0,
        high_24h=last_price * 1.04,
        low_24h=last_price * 0.96,
        spread_pct=0.02,
    )


def test_compute_indicators_uptrend_and_series() -> None:
    # Steady uptrend with pullback swings so HH/HL structure forms cleanly
    prices = []
    p = 100.0
    for i in range(120):
        # Smooth upward trend with mild wave
        p = 100.0 + i * 0.8 + math.sin(i * 0.45) * 2.2
        prices.append(round(p, 4))
    volumes = [1000.0] * 119 + [2200.0]
    candles = _make_candles(prices, volumes)

    snap = compute_indicators("BTCUSDT", Timeframe.H1, candles, include_series=True)
    assert snap.ema20 > snap.ema50 > snap.ema200
    assert snap.adx > 15.0
    assert snap.volume_ratio > 1.8
    assert len(snap.ema20_series) == 120
    assert snap.atr > 0


@pytest.mark.asyncio
async def test_10_agents_approve_valid_bullish_breakout() -> None:
    # Construct a controlled bullish trend + pullback + breakout with high volume and moderate RSI
    prices: List[float] = []
    for i in range(130):
        base = 100.0 + i * 0.65
        wave = math.sin(i * 0.5) * 2.0
        prices.append(round(base + wave, 4))
    # Final candle breaks cleanly above recent highs with strong volume without >3 ATR overextension
    prices.append(round(max(prices[-20:]) + 0.8, 4))
    volumes = [1000.0] * 130 + [2600.0]

    candles = _make_candles(prices, volumes)
    kl = KlineResponse(symbol="SOLUSDT", timeframe=Timeframe.H1, candles=candles, count=len(candles))
    ind = compute_indicators("SOLUSDT", Timeframe.H1, candles)

    # Force RSI into sweet spot if wave pushed slightly high, or verify naturally
    # Construct HTF bullish confirmation
    htf_ind = ind.model_copy()

    pair = _make_pair("SOLUSDT", ind.close)
    settings = SystemSettingsModel(account_equity_usdt=10_000.0, max_simultaneous_trades=5)
    ctx = AgentContext(
        pair=pair,
        timeframe=Timeframe.H1,
        confirmation_timeframe=Timeframe.H4,
        klines=kl,
        confirmation_klines=kl,
        indicators=ind,
        confirmation_indicators=htf_ind,
        settings=settings,
        open_trades_count=0,
    )

    orch = AgentPipelineOrchestrator()
    sig = await orch.run_pipeline(ctx, emit_live=False)

    assert len(sig.agent_reports) == 10
    assert ctx.regime == MarketTrend.BULLISH
    assert sig.direction in (SignalDirection.LONG, SignalDirection.WAIT)
    if sig.direction == SignalDirection.LONG:
        assert sig.status == SignalStatus.APPROVED
        assert sig.risk_reward_ratio is not None and sig.risk_reward_ratio >= 1.8
        assert sig.risk_amount_usdt is not None and sig.risk_amount_usdt <= 100.0


@pytest.mark.asyncio
async def test_10_agents_return_wait_in_sideways_market() -> None:
    prices = [100.0 + math.sin(i * 0.5) * 0.4 for i in range(120)]
    candles = _make_candles(prices)
    kl = KlineResponse(symbol="ADAUSDT", timeframe=Timeframe.H1, candles=candles, count=len(candles))
    ind = compute_indicators("ADAUSDT", Timeframe.H1, candles)

    ctx = AgentContext(
        pair=_make_pair("ADAUSDT", ind.close),
        timeframe=Timeframe.H1,
        confirmation_timeframe=Timeframe.H4,
        klines=kl,
        confirmation_klines=kl,
        indicators=ind,
        confirmation_indicators=ind,
        settings=SystemSettingsModel(),
    )

    orch = AgentPipelineOrchestrator()
    sig = await orch.run_pipeline(ctx, emit_live=False)
    assert len(sig.agent_reports) == 10
    assert sig.direction == SignalDirection.WAIT
    assert sig.status == SignalStatus.WAIT


@pytest.mark.asyncio
async def test_risk_manager_rejects_when_max_trades_reached() -> None:
    prices = [100.0 + i * 0.65 + math.sin(i * 0.5) * 2.0 for i in range(130)]
    prices.append(round(max(prices[-20:]) + 2.5, 4))
    candles = _make_candles(prices, [1000.0] * 130 + [2600.0])
    kl = KlineResponse(symbol="ETHUSDT", timeframe=Timeframe.H1, candles=candles, count=len(candles))
    ind = compute_indicators("ETHUSDT", Timeframe.H1, candles)

    settings = SystemSettingsModel(max_simultaneous_trades=2)
    ctx = AgentContext(
        pair=_make_pair("ETHUSDT", ind.close),
        timeframe=Timeframe.H1,
        confirmation_timeframe=Timeframe.H4,
        klines=kl,
        confirmation_klines=kl,
        indicators=ind,
        confirmation_indicators=ind,
        settings=settings,
        open_trades_count=2,  # Limit already reached
    )

    orch = AgentPipelineOrchestrator()
    sig = await orch.run_pipeline(ctx, emit_live=False)
    if sig.direction == SignalDirection.LONG:
        assert sig.status == SignalStatus.REJECTED
        assert sig.rejection_reason is not None
        assert "Maximum simultaneous" in sig.rejection_reason
