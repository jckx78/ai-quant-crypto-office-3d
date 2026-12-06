"""Paper trading endpoints and trading journal summary."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException, Query, Request

from app.engine.paper_trader import PaperTradingEngine
from app.engine.scanner_runner import AutomatedMarketScanner
from app.models.trading import JournalSummary, PaperTradeRecord

router = APIRouter(prefix="/api/paper-trades", tags=["paper-trading"])


@router.get("", response_model=List[PaperTradeRecord])
async def list_paper_trades(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
) -> List[PaperTradeRecord]:
    trader: PaperTradingEngine = request.app.state.paper_trader
    return await trader.list_trades(limit=limit)


@router.get("/journal", response_model=JournalSummary)
async def get_trading_journal(request: Request) -> JournalSummary:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    settings = await scanner.settings_service.get_settings()
    return await scanner.paper_trader.get_journal_summary(settings)


@router.post("/open/{signal_id}", response_model=PaperTradeRecord)
async def open_paper_trade(request: Request, signal_id: int) -> PaperTradeRecord:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    settings = await scanner.settings_service.get_settings()
    trade = await scanner.paper_trader.open_trade_from_signal(signal_id, settings)
    if trade is None:
        raise HTTPException(
            status_code=400,
            detail="Signal cannot be paper traded (not APPROVED, duplicate trade, or max simultaneous trades reached).",
        )
    return trade


@router.post("/close/{trade_id}", response_model=PaperTradeRecord)
async def close_paper_trade(request: Request, trade_id: int) -> PaperTradeRecord:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    settings = await scanner.settings_service.get_settings()
    trades = await scanner.paper_trader.list_trades(limit=200)
    target = next((t for t in trades if t.id == trade_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Paper trade not found")

    ws_item = scanner.market_service.ws.live_prices.get(target.symbol)
    exit_price = ws_item.last_price if ws_item else target.last_price
    closed = await scanner.paper_trader.close_trade_manually(
        trade_id=trade_id,
        exit_price=exit_price,
        settings=settings,
    )
    if closed is None:
        raise HTTPException(status_code=400, detail="Paper trade already closed")
    return closed
