"""Automated Top-100 market scanner, 10-agent pipeline runner, and scheduler controls."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Awaitable, Callable, Dict, List, Optional

from sqlalchemy import desc, select

from app.agents.base import AgentContext
from app.agents.quant_agents import AgentPipelineOrchestrator
from app.db.database import AsyncSessionLocal
from app.db.models import AgentEvaluationDB, MarketScanSnapshotDB, ScanRunDB, SignalDB
from app.engine.indicators import compute_indicators
from app.engine.paper_trader import PaperTradingEngine
from app.models.market import EligiblePair, Timeframe
from app.models.trading import (
    AgentLiveState,
    MarketTrend,
    ScannerRow,
    ScannerState,
    ScannerStatusResponse,
    SignalDirection,
    SignalRecord,
    SignalStatus,
    SystemSettingsModel,
)
from app.services.market_service import MarketDataService
from app.services.settings_service import SettingsService

logger = logging.getLogger(__name__)

BroadcastFn = Callable[[Dict[str, object]], Awaitable[None]]


class AutomatedMarketScanner:
    """Orchestrates automatic & manual Top-100 scans, 10-agent analysis, and paper trading."""

    def __init__(
        self,
        market_service: MarketDataService,
        settings_service: SettingsService,
        paper_trader: PaperTradingEngine,
        orchestrator: AgentPipelineOrchestrator,
    ) -> None:
        self.market_service = market_service
        self.settings_service = settings_service
        self.paper_trader = paper_trader
        self.orchestrator = orchestrator

        self.state: ScannerState = ScannerState.STOPPED
        self._auto_task: Optional[asyncio.Task[None]] = None
        self._active_scan_task: Optional[asyncio.Task[Dict[str, object]]] = None
        self._scan_lock = asyncio.Lock()
        self._broadcast: Optional[BroadcastFn] = None

        self.last_scan_started: Optional[datetime] = None
        self.last_scan_finished: Optional[datetime] = None
        self.last_scan_duration_sec: Optional[float] = None
        self.progress_completed: int = 0
        self.progress_total: int = 0
        self.current_symbol: Optional[str] = None
        self.error_message: Optional[str] = None

        self.latest_rows: List[ScannerRow] = []
        self.latest_counts = {
            "total_coins_scanned": 0,
            "long_signals": 0,
            "short_signals": 0,
            "wait_signals": 0,
            "approved_signals": 0,
            "rejected_signals": 0,
        }

    def set_broadcast(self, fn: BroadcastFn) -> None:
        self._broadcast = fn

    async def _emit(self, event_type: str, data: object) -> None:
        if self._broadcast is not None:
            try:
                await self._broadcast({"type": event_type, "data": data})
            except Exception:
                pass

    async def _on_agent_update(self, live_state: AgentLiveState) -> None:
        await self._emit("agent_update", live_state.model_dump(mode="json"))

    async def start(self) -> None:
        settings = await self.settings_service.get_settings()
        if self._auto_task is None or self._auto_task.done():
            self.state = ScannerState.RUNNING if settings.auto_scan_enabled else ScannerState.STOPPED
            self._auto_task = asyncio.create_task(self._scheduler_loop(), name="quant-auto-scanner")

    async def stop(self) -> None:
        self.state = ScannerState.STOPPED
        if self._active_scan_task is not None and not self._active_scan_task.done():
            self._active_scan_task.cancel()
            try:
                await self._active_scan_task
            except asyncio.CancelledError:
                pass
            self._active_scan_task = None
        if self._auto_task is not None:
            self._auto_task.cancel()
            try:
                await self._auto_task
            except asyncio.CancelledError:
                pass
            self._auto_task = None
        self.current_symbol = None
        await self._emit_status()

    def trigger_scan_background(self, max_pairs_override: Optional[int] = None) -> bool:
        """Start a background scan if none is currently running."""
        if self._scan_lock.locked():
            return False
        if self._active_scan_task is not None and not self._active_scan_task.done():
            return False
        self._active_scan_task = asyncio.create_task(
            self.run_scan_cycle(max_pairs_override=max_pairs_override),
            name="quant-manual-scan",
        )
        return True

    async def pause(self) -> None:
        if self.state in (ScannerState.RUNNING, ScannerState.SCANNING):
            self.state = ScannerState.PAUSED
            await self._emit_status()

    async def resume(self) -> None:
        if self.state == ScannerState.PAUSED:
            self.state = ScannerState.RUNNING
            await self._emit_status()
        elif self.state == ScannerState.STOPPED:
            await self.start()
            await self._emit_status()

    async def _emit_status(self) -> None:
        status = await self.get_status()
        await self._emit("scanner_status", status.model_dump(mode="json"))

    async def get_status(self) -> ScannerStatusResponse:
        settings = await self.settings_service.get_settings()
        return ScannerStatusResponse(
            state=self.state,
            auto_enabled=settings.auto_scan_enabled,
            scan_interval_seconds=settings.scanner_interval_seconds,
            primary_timeframe=settings.primary_timeframe,
            last_scan_started=self.last_scan_started,
            last_scan_finished=self.last_scan_finished,
            last_scan_duration_sec=self.last_scan_duration_sec,
            total_coins_scanned=self.latest_counts["total_coins_scanned"],
            long_signals=self.latest_counts["long_signals"],
            short_signals=self.latest_counts["short_signals"],
            wait_signals=self.latest_counts["wait_signals"],
            approved_signals=self.latest_counts["approved_signals"],
            rejected_signals=self.latest_counts["rejected_signals"],
            progress_completed=self.progress_completed,
            progress_total=self.progress_total,
            current_symbol=self.current_symbol,
            error_message=self.error_message,
        )

    async def _scheduler_loop(self) -> None:
        # Initial brief delay so Binance WS connects before first full scan
        await asyncio.sleep(1.5)
        while self.state != ScannerState.STOPPED:
            settings = await self.settings_service.get_settings()
            if self.state == ScannerState.RUNNING and settings.auto_scan_enabled:
                await self.run_scan_cycle()
            # Sleep in 2-second increments so pause/stop/interval updates react quickly
            elapsed = 0
            while elapsed < settings.scanner_interval_seconds and self.state != ScannerState.STOPPED:
                await asyncio.sleep(2.0)
                elapsed += 2

    async def run_scan_cycle(self, max_pairs_override: Optional[int] = None) -> Dict[str, object]:
        """Execute a full Top-100 multi-timeframe scan + 10-agent analysis + DB persistence."""
        if self._scan_lock.locked():
            return {"status": "already_scanning"}

        async with self._scan_lock:
            prev_state = self.state
            self.state = ScannerState.SCANNING
            self.error_message = None
            started_dt = datetime.now(timezone.utc)
            self.last_scan_started = started_dt
            t0 = time.perf_counter()

            settings = await self.settings_service.get_settings()
            primary_tf = settings.primary_timeframe
            confirm_tf = settings.confirmation_timeframe

            try:
                universe = await self.market_service.get_top_universe(force_refresh=True)
                pairs: List[EligiblePair] = universe.pairs
                if max_pairs_override is not None:
                    pairs = pairs[:max_pairs_override]

                self.progress_total = len(pairs)
                self.progress_completed = 0
                await self._emit_status()

                async with AsyncSessionLocal() as session:
                    scan_run = ScanRunDB(
                        started_at=started_dt,
                        status="RUNNING",
                        primary_timeframe=primary_tf.value,
                        pairs_scanned=0,
                    )
                    session.add(scan_run)
                    await session.commit()
                    await session.refresh(scan_run)
                    scan_run_id = scan_run.id

                open_trades_count = await self.paper_trader.count_open_trades()
                sem = asyncio.Semaphore(8)

                rows: List[ScannerRow] = []
                signals_to_save: List[SignalRecord] = []
                price_map: Dict[str, float] = {}

                async def analyze_pair(pair: EligiblePair, idx: int) -> None:
                    nonlocal open_trades_count
                    async with sem:
                        self.current_symbol = pair.symbol
                        try:
                            async def _run_pair() -> None:
                                primary_kl = await self.market_service.get_klines(
                                    pair.symbol, primary_tf, limit=220
                                )
                                confirm_kl = await self.market_service.get_klines(
                                    pair.symbol, confirm_tf, limit=220
                                )
                                primary_ind = compute_indicators(
                                    pair.symbol, primary_tf, primary_kl.candles
                                )
                                confirm_ind = compute_indicators(
                                    pair.symbol, confirm_tf, confirm_kl.candles
                                )

                                ctx = AgentContext(
                                    pair=pair,
                                    timeframe=primary_tf,
                                    confirmation_timeframe=confirm_tf,
                                    klines=primary_kl,
                                    confirmation_klines=confirm_kl,
                                    indicators=primary_ind,
                                    confirmation_indicators=confirm_ind,
                                    settings=settings,
                                    open_trades_count=open_trades_count,
                                )

                                # Emit live 3D office updates on first few pairs & periodic checkpoints
                                emit_live = idx < 3 or (idx % 10 == 0)
                                sig = await self.orchestrator.run_pipeline(
                                    ctx,
                                    on_agent_update=self._on_agent_update,
                                    emit_live=emit_live,
                                )
                                sig.scan_run_id = scan_run_id

                                price_map[pair.symbol] = primary_ind.close
                                rows.append(
                                    ScannerRow(
                                        rank=pair.rank,
                                        symbol=pair.symbol,
                                        timeframe=primary_tf,
                                        last_price=primary_ind.close,
                                        price_change_pct_24h=pair.price_change_pct_24h,
                                        quote_volume_24h=pair.quote_volume_24h,
                                        trend=ctx.regime,
                                        rsi=primary_ind.rsi,
                                        adx=primary_ind.adx,
                                        macd_hist=primary_ind.macd_hist,
                                        signal_direction=sig.direction,
                                        signal_status=sig.status,
                                        confidence_score=sig.confidence_score,
                                    )
                                )
                                signals_to_save.append(sig)

                            await asyncio.wait_for(_run_pair(), timeout=20.0)
                        except asyncio.TimeoutError:
                            logger.warning("Timed out analyzing %s (>20s); skipping", pair.symbol)
                        except Exception as exc:
                            logger.warning("Failed analyzing %s: %s", pair.symbol, exc)
                        finally:
                            self.progress_completed += 1
                            if self.progress_completed % 5 == 0:
                                self.latest_rows = sorted(rows, key=lambda r: r.rank)
                                self.latest_counts = {
                                    "total_coins_scanned": len(rows),
                                    "long_signals": sum(
                                        1 for r in rows if r.signal_direction == SignalDirection.LONG
                                    ),
                                    "short_signals": sum(
                                        1 for r in rows if r.signal_direction == SignalDirection.SHORT
                                    ),
                                    "wait_signals": sum(
                                        1 for r in rows if r.signal_direction == SignalDirection.WAIT
                                    ),
                                    "approved_signals": sum(
                                        1 for r in rows if r.signal_status == SignalStatus.APPROVED
                                    ),
                                    "rejected_signals": sum(
                                        1 for r in rows if r.signal_status == SignalStatus.REJECTED
                                    ),
                                }
                                await self._emit_status()

                await asyncio.gather(*(analyze_pair(p, i) for i, p in enumerate(pairs)))

                rows.sort(key=lambda r: r.rank)
                self.latest_rows = rows

                long_c = sum(1 for r in rows if r.signal_direction == SignalDirection.LONG)
                short_c = sum(1 for r in rows if r.signal_direction == SignalDirection.SHORT)
                wait_c = sum(1 for r in rows if r.signal_direction == SignalDirection.WAIT)
                approved_c = sum(1 for r in rows if r.signal_status == SignalStatus.APPROVED)
                rejected_c = sum(1 for r in rows if r.signal_status == SignalStatus.REJECTED)

                self.latest_counts = {
                    "total_coins_scanned": len(rows),
                    "long_signals": long_c,
                    "short_signals": short_c,
                    "wait_signals": wait_c,
                    "approved_signals": approved_c,
                    "rejected_signals": rejected_c,
                }

                # Persist snapshots, signals, and agent evaluations
                approved_signal_ids: List[int] = []
                async with AsyncSessionLocal() as session:
                    for r in rows:
                        session.add(
                            MarketScanSnapshotDB(
                                scan_run_id=scan_run_id,
                                symbol=r.symbol,
                                timeframe=r.timeframe.value,
                                rank=r.rank,
                                last_price=r.last_price,
                                price_change_pct_24h=r.price_change_pct_24h,
                                quote_volume_24h=r.quote_volume_24h,
                                trend=r.trend.value,
                                rsi=r.rsi,
                                adx=r.adx,
                                macd_hist=r.macd_hist,
                                signal_direction=r.signal_direction.value,
                                signal_status=r.signal_status.value,
                                scanned_at=r.scanned_at,
                            )
                        )

                    # Batch-insert signals with a single flush (avoids 100x remote DB round-trips)
                    persisted_pairs: List[tuple[SignalRecord, SignalDB]] = []
                    wait_saved = 0
                    for sig in signals_to_save:
                        if sig.direction == SignalDirection.WAIT:
                            if wait_saved >= 15:
                                continue
                            wait_saved += 1
                        sig_row = SignalDB(
                            scan_run_id=scan_run_id,
                            symbol=sig.symbol,
                            timeframe=sig.timeframe.value,
                            direction=sig.direction.value,
                            status=sig.status.value,
                            entry_price=sig.entry_price,
                            stop_loss=sig.stop_loss,
                            tp1=sig.tp1,
                            tp2=sig.tp2,
                            tp3=sig.tp3,
                            risk_reward_ratio=sig.risk_reward_ratio,
                            confidence_score=sig.confidence_score,
                            position_size_usdt=sig.position_size_usdt,
                            position_qty=sig.position_qty,
                            risk_amount_usdt=sig.risk_amount_usdt,
                            technical_explanation=sig.technical_explanation,
                            risk_assessment=sig.risk_assessment,
                            rejection_reason=sig.rejection_reason,
                            created_at=sig.created_at,
                        )
                        session.add(sig_row)
                        persisted_pairs.append((sig, sig_row))

                    await session.flush()

                    for sig, sig_row in persisted_pairs:
                        if sig.status == SignalStatus.APPROVED:
                            approved_signal_ids.append(sig_row.id)
                        if sig.direction != SignalDirection.WAIT:
                            for rep in sig.agent_reports:
                                session.add(
                                    AgentEvaluationDB(
                                        scan_run_id=scan_run_id,
                                        signal_id=sig_row.id,
                                        agent_id=rep.agent_id,
                                        agent_name=rep.agent_name,
                                        symbol=rep.symbol,
                                        status=rep.status.value,
                                        task_summary=rep.task_summary,
                                        decision=rep.decision,
                                        metrics_json=json.dumps(rep.metrics),
                                        rejection_reason=rep.rejection_reason,
                                        created_at=rep.timestamp,
                                    )
                                )

                    scan_obj = await session.scalar(
                        select(ScanRunDB).where(ScanRunDB.id == scan_run_id)
                    )
                    finished_dt = datetime.now(timezone.utc)
                    if scan_obj is not None:
                        scan_obj.finished_at = finished_dt
                        scan_obj.status = "COMPLETED"
                        scan_obj.pairs_scanned = len(rows)
                        scan_obj.long_count = long_c
                        scan_obj.short_count = short_c
                        scan_obj.wait_count = wait_c
                        scan_obj.approved_count = approved_c
                        scan_obj.rejected_count = rejected_c
                    await session.commit()

                # Update open paper trades with fresh prices & auto-execute approved signals
                await self.paper_trader.process_price_updates(price_map, settings)
                if settings.auto_paper_trade:
                    for sig_id in approved_signal_ids:
                        await self.paper_trader.open_trade_from_signal(sig_id, settings)

                self.last_scan_finished = datetime.now(timezone.utc)
                self.last_scan_duration_sec = round(time.perf_counter() - t0, 2)
                self.current_symbol = None
                await self._emit("scan_completed", self.latest_counts)
                return {"status": "completed", "scan_run_id": scan_run_id, **self.latest_counts}

            except Exception as exc:
                self.error_message = str(exc)
                logger.exception("Scan cycle failed: %s", exc)
                return {"status": "error", "error": str(exc)}
            finally:
                if self.state == ScannerState.SCANNING:
                    self.state = (
                        ScannerState.RUNNING
                        if prev_state in (ScannerState.RUNNING, ScannerState.SCANNING)
                        else prev_state
                    )
                await self._emit_status()

    async def load_latest_from_db(self) -> None:
        """Hydrate latest scanner counts & snapshot rows on server startup."""
        async with AsyncSessionLocal() as session:
            latest_run = await session.scalar(
                select(ScanRunDB)
                .where(ScanRunDB.status == "COMPLETED")
                .order_by(desc(ScanRunDB.id))
                .limit(1)
            )
            if latest_run is None:
                return

            snaps = (
                await session.scalars(
                    select(MarketScanSnapshotDB)
                    .where(MarketScanSnapshotDB.scan_run_id == latest_run.id)
                    .order_by(MarketScanSnapshotDB.rank)
                )
            ).all()

            self.latest_rows = [
                ScannerRow(
                    rank=s.rank,
                    symbol=s.symbol,
                    timeframe=Timeframe(s.timeframe),
                    last_price=s.last_price,
                    price_change_pct_24h=s.price_change_pct_24h,
                    quote_volume_24h=s.quote_volume_24h,
                    trend=MarketTrend(s.trend),
                    rsi=s.rsi,
                    adx=s.adx,
                    macd_hist=s.macd_hist,
                    signal_direction=SignalDirection(s.signal_direction),
                    signal_status=SignalStatus(s.signal_status),
                    scanned_at=s.scanned_at,
                )
                for s in snaps
            ]
            self.latest_counts = {
                "total_coins_scanned": latest_run.pairs_scanned,
                "long_signals": latest_run.long_count,
                "short_signals": latest_run.short_count,
                "wait_signals": latest_run.wait_count,
                "approved_signals": latest_run.approved_count,
                "rejected_signals": latest_run.rejected_count,
            }
            self.last_scan_started = latest_run.started_at
            self.last_scan_finished = latest_run.finished_at
