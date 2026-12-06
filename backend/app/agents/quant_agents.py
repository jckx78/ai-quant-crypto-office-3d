"""Implementation of the 10 deterministic quantitative AI agents and pipeline orchestrator."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Awaitable, Callable, Dict, List, Optional

from app.agents.base import AgentContext
from app.agents.registry import AGENT_DEFINITIONS
from app.engine.risk_manager import evaluate_trade_risk
from app.models.trading import (
    AgentLiveState,
    AgentResult,
    AgentStatus,
    MarketTrend,
    SignalDirection,
    SignalRecord,
    SignalStatus,
)

AgentStateCallback = Callable[[AgentLiveState], Awaitable[None]]


class BaseQuantAgent:
    agent_id: str
    agent_name: str
    role: str

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        raise NotImplementedError


class DataScoutAgent(BaseQuantAgent):
    agent_id = "AGENT_01"
    agent_name = "DATA SCOUT"
    role = "Market Data & Liquidity Validator"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        pair = ctx.pair
        kl = ctx.klines
        issues: List[str] = []

        if pair.quote_volume_24h < ctx.settings.min_quote_volume_24h_usdt:
            issues.append(
                f"24h quote volume ${pair.quote_volume_24h:,.0f} below minimum ${ctx.settings.min_quote_volume_24h_usdt:,.0f}"
            )
        if kl.count < 60:
            issues.append(f"Insufficient candles ({kl.count} < 60)")
        if kl.missing_candles_count > 3:
            issues.append(f"Too many missing candle gaps ({kl.missing_candles_count})")
        if pair.spread_pct is not None and pair.spread_pct > 0.5:
            issues.append(f"Spread too wide ({pair.spread_pct:.2f}% > 0.50%)")

        ctx.data_valid = len(issues) == 0
        metrics = {
            "quote_volume_24h_m": round(pair.quote_volume_24h / 1_000_000.0, 2),
            "candle_count": kl.count,
            "missing_candles": kl.missing_candles_count,
            "spread_pct": pair.spread_pct,
        }
        if not ctx.data_valid:
            reason = "; ".join(issues)
            ctx.rejection_reasons.append(f"[DATA SCOUT] {reason}")
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=pair.symbol,
                status=AgentStatus.REJECTED,
                task_summary=f"Validated {pair.symbol} liquidity & {kl.count} candles",
                decision="REJECTED",
                metrics=metrics,
                rejection_reason=reason,
            )

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=f"Verified ${pair.quote_volume_24h/1e6:.1f}M vol & {kl.count} clean candles",
            decision="VALIDATED",
            metrics=metrics,
        )


class RegimeAnalystAgent(BaseQuantAgent):
    agent_id = "AGENT_02"
    agent_name = "REGIME ANALYST"
    role = "EMA & ADX Trend Regime Classifier"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        ind = ctx.indicators
        bull_stack = ind.close > ind.ema20 > ind.ema50 and ind.ema50 >= ind.ema200 * 0.995
        bear_stack = ind.close < ind.ema20 < ind.ema50 and ind.ema50 <= ind.ema200 * 1.005

        if ind.adx >= 20.0 and bull_stack and ind.plus_di > ind.minus_di:
            ctx.regime = MarketTrend.BULLISH
            ctx.regime_strength = min(100.0, ind.adx * 2.0)
        elif ind.adx >= 20.0 and bear_stack and ind.minus_di > ind.plus_di:
            ctx.regime = MarketTrend.BEARISH
            ctx.regime_strength = min(100.0, ind.adx * 2.0)
        elif ind.close > ind.ema50 > ind.ema200 and ind.adx >= 18.0:
            ctx.regime = MarketTrend.BULLISH
            ctx.regime_strength = min(85.0, ind.adx * 1.7)
        elif ind.close < ind.ema50 < ind.ema200 and ind.adx >= 18.0:
            ctx.regime = MarketTrend.BEARISH
            ctx.regime_strength = min(85.0, ind.adx * 1.7)
        else:
            ctx.regime = MarketTrend.SIDEWAYS
            ctx.regime_strength = max(10.0, ind.adx)

        ctx.notes.append(f"Regime {ctx.regime.value} (ADX={ind.adx:.1f})")
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=f"Regime={ctx.regime.value} | ADX={ind.adx:.1f} | EMA20/50/200 stack",
            decision=ctx.regime.value,
            metrics={
                "regime": ctx.regime.value,
                "adx": ind.adx,
                "ema20": round(ind.ema20, 6),
                "ema50": round(ind.ema50, 6),
                "ema200": round(ind.ema200, 6),
            },
        )


class BreakoutHunterAgent(BaseQuantAgent):
    agent_id = "AGENT_03"
    agent_name = "BREAKOUT HUNTER"
    role = "Volume & S/R Breakout Detector"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        ind = ctx.indicators
        candles = ctx.klines.candles
        recent_high = max(c.high for c in candles[-21:-1])
        recent_low = min(c.low for c in candles[-21:-1])

        vol_expand = ind.volume_ratio >= 1.25
        broke_res = ind.close > recent_high * 0.999
        broke_sup = ind.close < recent_low * 1.001

        if broke_res and vol_expand:
            ctx.breakout_bias = SignalDirection.LONG
            ctx.breakout_score = min(100.0, 60.0 + ind.volume_ratio * 15.0)
        elif broke_sup and vol_expand:
            ctx.breakout_bias = SignalDirection.SHORT
            ctx.breakout_score = min(100.0, 60.0 + ind.volume_ratio * 15.0)
        elif ind.close > ind.ema20 and ind.volume_ratio >= 1.1:
            ctx.breakout_bias = SignalDirection.LONG
            ctx.breakout_score = 45.0
        elif ind.close < ind.ema20 and ind.volume_ratio >= 1.1:
            ctx.breakout_bias = SignalDirection.SHORT
            ctx.breakout_score = 45.0
        else:
            ctx.breakout_bias = SignalDirection.WAIT
            ctx.breakout_score = 20.0

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=f"Vol ratio={ind.volume_ratio:.2f}x | Breakout={ctx.breakout_bias.value}",
            decision=ctx.breakout_bias.value,
            metrics={
                "volume_ratio": ind.volume_ratio,
                "recent_resistance": round(recent_high, 6),
                "recent_support": round(recent_low, 6),
                "breakout_score": round(ctx.breakout_score, 1),
            },
        )


class StructureSpecialistAgent(BaseQuantAgent):
    agent_id = "AGENT_04"
    agent_name = "STRUCTURE SPECIALIST"
    role = "HH/HL/LH/LL & BOS/CHoCH Analyst"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        ind = ctx.indicators
        if ind.structure_label == "HH/HL" or ind.bos_detected == "BULLISH_BOS" or ind.choch_detected == "BULLISH_CHOCH":
            ctx.structure_bias = SignalDirection.LONG
        elif ind.structure_label == "LH/LL" or ind.bos_detected == "BEARISH_BOS" or ind.choch_detected == "BEARISH_CHOCH":
            ctx.structure_bias = SignalDirection.SHORT
        else:
            ctx.structure_bias = SignalDirection.WAIT

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=(
                f"Structure={ind.structure_label} | BOS={ind.bos_detected or 'NONE'} "
                f"| CHoCH={ind.choch_detected or 'NONE'}"
            ),
            decision=ctx.structure_bias.value,
            metrics={
                "structure": ind.structure_label,
                "bos": ind.bos_detected,
                "choch": ind.choch_detected,
                "swing_high": round(ind.swing_high, 6),
                "swing_low": round(ind.swing_low, 6),
            },
        )


class QuantOscillatorAgent(BaseQuantAgent):
    agent_id = "AGENT_05"
    agent_name = "QUANT OSCILLATOR"
    role = "RSI, MACD & Momentum Evaluator"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        ind = ctx.indicators
        # Avoid chasing extreme overbought (>75) for LONG or oversold (<25) for SHORT
        if 48.0 <= ind.rsi <= 68.0 and ind.macd_hist > 0 and ind.macd_line > ind.macd_signal:
            ctx.oscillator_bias = SignalDirection.LONG
            ctx.momentum_score = min(100.0, 65.0 + (ind.rsi - 48.0))
        elif 32.0 <= ind.rsi <= 52.0 and ind.macd_hist < 0 and ind.macd_line < ind.macd_signal:
            ctx.oscillator_bias = SignalDirection.SHORT
            ctx.momentum_score = min(100.0, 65.0 + (52.0 - ind.rsi))
        else:
            ctx.oscillator_bias = SignalDirection.WAIT
            ctx.momentum_score = 30.0

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=f"RSI={ind.rsi:.1f} | MACD Hist={ind.macd_hist:.6f} -> {ctx.oscillator_bias.value}",
            decision=ctx.oscillator_bias.value,
            metrics={
                "rsi": ind.rsi,
                "macd_line": round(ind.macd_line, 6),
                "macd_signal": round(ind.macd_signal, 6),
                "macd_hist": round(ind.macd_hist, 6),
                "momentum_score": round(ctx.momentum_score, 1),
            },
        )


class StrategyArchitectAgent(BaseQuantAgent):
    agent_id = "AGENT_06"
    agent_name = "STRATEGY ARCHITECT"
    role = "Multi-Factor Strategy Synthesizer"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        ind = ctx.indicators
        if not ctx.data_valid or ctx.regime == MarketTrend.SIDEWAYS:
            ctx.proposed_direction = SignalDirection.WAIT
            ctx.confidence_score = 25.0
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.COMPLETED,
                task_summary="Market regime unclear/sideways; recommending WAIT",
                decision="WAIT",
                metrics={"confidence": 25.0, "regime": ctx.regime.value},
            )

        long_votes = sum(
            [
                ctx.regime == MarketTrend.BULLISH,
                ctx.breakout_bias == SignalDirection.LONG,
                ctx.structure_bias == SignalDirection.LONG,
                ctx.oscillator_bias == SignalDirection.LONG,
            ]
        )
        short_votes = sum(
            [
                ctx.regime == MarketTrend.BEARISH,
                ctx.breakout_bias == SignalDirection.SHORT,
                ctx.structure_bias == SignalDirection.SHORT,
                ctx.oscillator_bias == SignalDirection.SHORT,
            ]
        )

        # Higher timeframe alignment bonus / gate
        htf_aligned = True
        if ctx.confirmation_indicators is not None:
            htf = ctx.confirmation_indicators
            if long_votes >= 3 and htf.close < htf.ema50 and htf.ema20 < htf.ema50:
                htf_aligned = False
            if short_votes >= 3 and htf.close > htf.ema50 and htf.ema20 > htf.ema50:
                htf_aligned = False

        atr_buf = max(ind.atr * 1.5, ind.close * 0.004)
        if long_votes >= 3 and ctx.regime == MarketTrend.BULLISH and htf_aligned:
            ctx.proposed_direction = SignalDirection.LONG
            ctx.proposed_entry = ind.close
            structural_sl = min(ind.swing_low, ind.close - atr_buf)
            # Cap SL distance if swing_low is abnormally far (> 4 ATR)
            if (ind.close - structural_sl) > ind.atr * 4.0:
                structural_sl = ind.close - (ind.atr * 2.0)
            ctx.proposed_sl = round(structural_sl, 8)
            ctx.confidence_score = round(min(95.0, 55.0 + long_votes * 8.0 + min(ind.adx, 35.0) * 0.35), 1)
        elif short_votes >= 3 and ctx.regime == MarketTrend.BEARISH and htf_aligned:
            ctx.proposed_direction = SignalDirection.SHORT
            ctx.proposed_entry = ind.close
            structural_sl = max(ind.swing_high, ind.close + atr_buf)
            if (structural_sl - ind.close) > ind.atr * 4.0:
                structural_sl = ind.close + (ind.atr * 2.0)
            ctx.proposed_sl = round(structural_sl, 8)
            ctx.confidence_score = round(min(95.0, 55.0 + short_votes * 8.0 + min(ind.adx, 35.0) * 0.35), 1)
        else:
            ctx.proposed_direction = SignalDirection.WAIT
            ctx.confidence_score = round(35.0 + max(long_votes, short_votes) * 5.0, 1)

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.COMPLETED,
            task_summary=(
                f"Consensus: {ctx.proposed_direction.value} "
                f"(L={long_votes}, S={short_votes}, HTF_ok={htf_aligned})"
            ),
            decision=ctx.proposed_direction.value,
            metrics={
                "long_votes": long_votes,
                "short_votes": short_votes,
                "htf_aligned": htf_aligned,
                "confidence": ctx.confidence_score,
                "entry": ctx.proposed_entry,
                "stop_loss": ctx.proposed_sl,
            },
        )


class RiskManagerAgent(BaseQuantAgent):
    agent_id = "AGENT_07"
    agent_name = "RISK MANAGER"
    role = "Position Sizing & Risk Enforcer"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        if ctx.proposed_direction == SignalDirection.WAIT:
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.COMPLETED,
                task_summary="No directional setup; capital preserved (WAIT)",
                decision="WAIT",
            )

        assert ctx.proposed_entry is not None and ctx.proposed_sl is not None
        risk_eval = evaluate_trade_risk(
            direction=ctx.proposed_direction,
            entry_price=ctx.proposed_entry,
            stop_loss=ctx.proposed_sl,
            settings=ctx.settings,
            open_trades_count=ctx.open_trades_count,
        )
        ctx.risk_eval = risk_eval

        if not risk_eval.approved:
            ctx.rejection_reasons.append(f"[RISK MANAGER] {risk_eval.rejection_reason}")
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.REJECTED,
                task_summary=f"Rejected {ctx.proposed_direction.value} trade: {risk_eval.rejection_reason}",
                decision="REJECTED",
                metrics={
                    "stop_distance_pct": risk_eval.stop_distance_pct,
                    "risk_reward_ratio": risk_eval.risk_reward_ratio,
                },
                rejection_reason=risk_eval.rejection_reason,
            )

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.APPROVED,
            task_summary=(
                f"Sized ${risk_eval.position_size_usdt:,.2f} "
                f"(Risk ${risk_eval.risk_amount_usdt:.2f}, R:R 1:{risk_eval.risk_reward_ratio})"
            ),
            decision="APPROVED",
            metrics={
                "position_size_usdt": risk_eval.position_size_usdt,
                "position_qty": risk_eval.position_qty,
                "risk_amount_usdt": risk_eval.risk_amount_usdt,
                "risk_reward_ratio": risk_eval.risk_reward_ratio,
                "tp1": risk_eval.tp1,
                "tp2": risk_eval.tp2,
                "tp3": risk_eval.tp3,
            },
        )


class InternalAuditorAgent(BaseQuantAgent):
    agent_id = "AGENT_08"
    agent_name = "INTERNAL AUDITOR"
    role = "Entry Validity & R:R Verifier"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        if ctx.proposed_direction == SignalDirection.WAIT:
            ctx.audit_passed = True
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.COMPLETED,
                task_summary="Audited WAIT outcome — consistent with market filter",
                decision="WAIT",
            )

        issues: List[str] = []
        ind = ctx.indicators
        if ctx.risk_eval is None or not ctx.risk_eval.approved:
            issues.append("Risk Manager did not approve trade")
        if ctx.proposed_entry is not None and ind.atr > 0:
            extension_atr = abs(ctx.proposed_entry - ind.ema20) / ind.atr
            if extension_atr > 3.0:
                issues.append(f"Overextended entry ({extension_atr:.2f} ATR from EMA20 > 3.0)")
        if ctx.confidence_score < 60.0:
            issues.append(f"Confidence {ctx.confidence_score:.1f}% below 60% audit floor")

        ctx.audit_passed = len(issues) == 0
        if not ctx.audit_passed:
            reason = "; ".join(issues)
            ctx.rejection_reasons.append(f"[INTERNAL AUDITOR] {reason}")
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.REJECTED,
                task_summary=f"Audit failed: {reason}",
                decision="REJECTED",
                metrics={"confidence": ctx.confidence_score},
                rejection_reason=reason,
            )

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.APPROVED,
            task_summary="Entry extension, R:R, and SL/TP geometry verified",
            decision="PASSED",
            metrics={"confidence": ctx.confidence_score},
        )


class InvestmentCommitteeAgent(BaseQuantAgent):
    agent_id = "AGENT_09"
    agent_name = "INVESTMENT COMMITTEE"
    role = "Final Consensus & Approval Authority"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        if ctx.proposed_direction == SignalDirection.WAIT:
            ctx.committee_approved = False
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.COMPLETED,
                task_summary="Committee confirms WAIT — preserving capital",
                decision="WAIT",
            )

        approved = (
            ctx.data_valid
            and ctx.risk_eval is not None
            and ctx.risk_eval.approved
            and ctx.audit_passed
        )
        ctx.committee_approved = approved
        if not approved:
            reason = "; ".join(ctx.rejection_reasons) or "Failed committee consensus"
            return AgentResult(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                role=self.role,
                symbol=ctx.pair.symbol,
                status=AgentStatus.REJECTED,
                task_summary=f"Committee rejected {ctx.proposed_direction.value} proposal",
                decision="REJECTED",
                rejection_reason=reason,
            )

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=AgentStatus.APPROVED,
            task_summary=f"Committee APPROVED {ctx.proposed_direction.value} on {ctx.pair.symbol}",
            decision="APPROVED",
            metrics={"confidence": ctx.confidence_score},
        )


class DeskReporterAgent(BaseQuantAgent):
    agent_id = "AGENT_10"
    agent_name = "DESK REPORTER"
    role = "Decision Logging & Executive Briefing"

    def evaluate(self, ctx: AgentContext) -> AgentResult:
        if ctx.proposed_direction == SignalDirection.WAIT:
            final_decision = "WAIT"
            status = AgentStatus.COMPLETED
        elif ctx.committee_approved:
            final_decision = f"APPROVED_{ctx.proposed_direction.value}"
            status = AgentStatus.APPROVED
        else:
            final_decision = f"REJECTED_{ctx.proposed_direction.value}"
            status = AgentStatus.REJECTED

        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            symbol=ctx.pair.symbol,
            status=status,
            task_summary=f"Compiled full 10-agent report for {ctx.pair.symbol}: {final_decision}",
            decision=final_decision,
            metrics={
                "direction": ctx.proposed_direction.value,
                "confidence": ctx.confidence_score,
                "regime": ctx.regime.value,
            },
            rejection_reason="; ".join(ctx.rejection_reasons) if ctx.rejection_reasons else None,
        )


class AgentPipelineOrchestrator:
    """Runs all 10 deterministic analytical agents and maintains live office states."""

    def __init__(self) -> None:
        self.agents: List[BaseQuantAgent] = [
            DataScoutAgent(),
            RegimeAnalystAgent(),
            BreakoutHunterAgent(),
            StructureSpecialistAgent(),
            QuantOscillatorAgent(),
            StrategyArchitectAgent(),
            RiskManagerAgent(),
            InternalAuditorAgent(),
            InvestmentCommitteeAgent(),
            DeskReporterAgent(),
        ]
        self.live_states: Dict[str, AgentLiveState] = {
            defn["agent_id"]: AgentLiveState(
                agent_id=defn["agent_id"],
                agent_name=defn["agent_name"],
                role=defn["role"],
                status=AgentStatus.IDLE,
                current_task="Awaiting market scan cycle",
            )
            for defn in AGENT_DEFINITIONS
        }
        self.history: List[AgentResult] = []

    def get_all_live_states(self) -> List[AgentLiveState]:
        return [self.live_states[d["agent_id"]] for d in AGENT_DEFINITIONS]

    def set_all_idle(self) -> None:
        now = datetime.now(timezone.utc)
        for state in self.live_states.values():
            state.status = AgentStatus.IDLE
            state.current_task = "Standing by for next market scan"
            state.updated_at = now

    async def run_pipeline(
        self,
        ctx: AgentContext,
        on_agent_update: Optional[AgentStateCallback] = None,
        emit_live: bool = True,
    ) -> SignalRecord:
        """Execute Agents 01..10 sequentially on real data and compile SignalRecord."""
        results: List[AgentResult] = []

        for agent in self.agents:
            if emit_live:
                live = self.live_states[agent.agent_id]
                live.status = AgentStatus.ANALYZING
                live.current_symbol = ctx.pair.symbol
                live.current_task = f"Analyzing {ctx.pair.symbol} ({ctx.timeframe.value})"
                live.updated_at = datetime.now(timezone.utc)
                if on_agent_update is not None:
                    await on_agent_update(live)

            res = agent.evaluate(ctx)
            results.append(res)
            ctx.results.append(res)

            live = self.live_states[agent.agent_id]
            live.status = res.status
            live.current_symbol = ctx.pair.symbol
            live.current_task = res.task_summary
            live.latest_result = res.decision
            live.latest_metrics = res.metrics
            live.rejection_reason = res.rejection_reason
            live.updated_at = res.timestamp

            if emit_live and on_agent_update is not None:
                await on_agent_update(live)

        # Keep bounded in-memory history (last 200 evaluations)
        self.history = (results + self.history)[:200]

        ind = ctx.indicators
        if ctx.proposed_direction == SignalDirection.WAIT:
            sig_status = SignalStatus.WAIT
        elif ctx.committee_approved:
            sig_status = SignalStatus.APPROVED
        else:
            sig_status = SignalStatus.REJECTED

        explanation = (
            f"Regime: {ctx.regime.value} (ADX {ind.adx:.1f}) | "
            f"Structure: {ind.structure_label}"
            f"{' / ' + ind.bos_detected if ind.bos_detected else ''}"
            f"{' / ' + ind.choch_detected if ind.choch_detected else ''} | "
            f"RSI: {ind.rsi:.1f}, MACD Hist: {ind.macd_hist:.6f}, Vol Ratio: {ind.volume_ratio:.2f}x | "
            f"Proposed: {ctx.proposed_direction.value} ({ctx.confidence_score:.1f}% confidence)."
        )

        risk_eval = ctx.risk_eval
        risk_assessment = (
            risk_eval.assessment
            if risk_eval is not None
            else "No position sized (WAIT decision)."
        )

        return SignalRecord(
            symbol=ctx.pair.symbol,
            timeframe=ctx.timeframe,
            direction=ctx.proposed_direction,
            status=sig_status,
            entry_price=ctx.proposed_entry,
            stop_loss=ctx.proposed_sl,
            tp1=risk_eval.tp1 if risk_eval else None,
            tp2=risk_eval.tp2 if risk_eval else None,
            tp3=risk_eval.tp3 if risk_eval else None,
            risk_reward_ratio=risk_eval.risk_reward_ratio if risk_eval else None,
            confidence_score=ctx.confidence_score,
            position_size_usdt=risk_eval.position_size_usdt if (risk_eval and risk_eval.approved) else None,
            position_qty=risk_eval.position_qty if (risk_eval and risk_eval.approved) else None,
            risk_amount_usdt=risk_eval.risk_amount_usdt if (risk_eval and risk_eval.approved) else None,
            technical_explanation=explanation,
            risk_assessment=risk_assessment,
            rejection_reason="; ".join(ctx.rejection_reasons) if ctx.rejection_reasons else None,
            agent_reports=results,
        )
