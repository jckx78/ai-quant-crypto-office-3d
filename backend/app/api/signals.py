"""Trading signals endpoints (LONG / SHORT / WAIT, approved/rejected, on-demand pair analysis)."""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import desc, select

from app.agents.base import AgentContext
from app.core.binance_client import BinanceDataUnavailableError
from app.db.database import AsyncSessionLocal
from app.db.models import AgentEvaluationDB, SignalDB
from app.engine.indicators import compute_indicators
from app.engine.scanner_runner import AutomatedMarketScanner
from app.models.market import Timeframe
from app.models.trading import (
    AgentResult,
    AgentStatus,
    SignalDirection,
    SignalRecord,
    SignalStatus,
)

router = APIRouter(prefix="/api/signals", tags=["signals"])


def _db_to_signal(row: SignalDB, agent_rows: List[AgentEvaluationDB]) -> SignalRecord:
    return SignalRecord(
        id=row.id,
        scan_run_id=row.scan_run_id,
        symbol=row.symbol,
        timeframe=Timeframe(row.timeframe),
        direction=SignalDirection(row.direction),
        status=SignalStatus(row.status),
        entry_price=row.entry_price,
        stop_loss=row.stop_loss,
        tp1=row.tp1,
        tp2=row.tp2,
        tp3=row.tp3,
        risk_reward_ratio=row.risk_reward_ratio,
        confidence_score=row.confidence_score,
        position_size_usdt=row.position_size_usdt,
        position_qty=row.position_qty,
        risk_amount_usdt=row.risk_amount_usdt,
        technical_explanation=row.technical_explanation,
        risk_assessment=row.risk_assessment,
        rejection_reason=row.rejection_reason,
        created_at=row.created_at,
        agent_reports=[
            AgentResult(
                agent_id=a.agent_id,
                agent_name=a.agent_name,
                role="",
                symbol=a.symbol,
                status=AgentStatus(a.status),
                task_summary=a.task_summary,
                decision=a.decision,
                metrics=json.loads(a.metrics_json) if a.metrics_json else {},
                rejection_reason=a.rejection_reason,
                timestamp=a.created_at,
            )
            for a in agent_rows
        ],
    )


@router.get("", response_model=List[SignalRecord])
async def list_signals(
    direction: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> List[SignalRecord]:
    async with AsyncSessionLocal() as session:
        stmt = select(SignalDB).order_by(desc(SignalDB.created_at)).limit(limit)
        if direction:
            stmt = stmt.where(SignalDB.direction == direction.upper())
        if status:
            stmt = stmt.where(SignalDB.status == status.upper())
        if symbol:
            stmt = stmt.where(SignalDB.symbol == symbol.upper())

        rows = (await session.scalars(stmt)).all()
        if not rows:
            return []

        sig_ids = [r.id for r in rows]
        eval_rows = (
            await session.scalars(
                select(AgentEvaluationDB).where(AgentEvaluationDB.signal_id.in_(sig_ids))
            )
        ).all()
        eval_map: dict[int, List[AgentEvaluationDB]] = {}
        for ev in eval_rows:
            if ev.signal_id is not None:
                eval_map.setdefault(ev.signal_id, []).append(ev)

        return [_db_to_signal(r, eval_map.get(r.id, [])) for r in rows]


@router.post("/analyze/{symbol}", response_model=SignalRecord)
async def analyze_single_symbol(
    request: Request,
    symbol: str,
    timeframe: Optional[Timeframe] = Query(default=None),
) -> SignalRecord:
    """Run all 10 AI agents on-demand for a specific symbol using live Binance data."""
    scanner: AutomatedMarketScanner = request.app.state.scanner
    settings = await scanner.settings_service.get_settings()
    tf = timeframe or settings.primary_timeframe
    conf_tf = settings.confirmation_timeframe

    try:
        universe = await scanner.market_service.get_top_universe(force_refresh=False)
        pair = next((p for p in universe.pairs if p.symbol == symbol.upper()), None)
        if pair is None:
            raise HTTPException(
                status_code=404,
                detail=f"{symbol.upper()} is not in the current eligible top {settings.top_pairs_limit} universe",
            )

        kl = await scanner.market_service.get_klines(pair.symbol, tf, limit=220)
        conf_kl = await scanner.market_service.get_klines(pair.symbol, conf_tf, limit=220)
        ind = compute_indicators(pair.symbol, tf, kl.candles)
        conf_ind = compute_indicators(pair.symbol, conf_tf, conf_kl.candles)
        open_count = await scanner.paper_trader.count_open_trades()

        ctx = AgentContext(
            pair=pair,
            timeframe=tf,
            confirmation_timeframe=conf_tf,
            klines=kl,
            confirmation_klines=conf_kl,
            indicators=ind,
            confirmation_indicators=conf_ind,
            settings=settings,
            open_trades_count=open_count,
        )
        sig = await scanner.orchestrator.run_pipeline(
            ctx,
            on_agent_update=scanner._on_agent_update,
            emit_live=True,
        )

        # Persist on-demand analysis signal
        async with AsyncSessionLocal() as session:
            sig_row = SignalDB(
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
            await session.flush()
            sig.id = sig_row.id
            for rep in sig.agent_reports:
                session.add(
                    AgentEvaluationDB(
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
            await session.commit()

        return sig
    except BinanceDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
