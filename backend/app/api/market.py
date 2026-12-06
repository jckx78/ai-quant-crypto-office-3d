"""Public market data & quantitative indicator endpoints backed directly by Binance."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.binance_client import BinanceDataUnavailableError
from app.engine.indicators import compute_indicators
from app.models.market import KlineResponse, OrderBookSnapshot, Timeframe, UniverseResponse
from app.models.trading import IndicatorSnapshot
from app.services.market_service import MarketDataService

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/universe", response_model=UniverseResponse)
async def get_universe(
    request: Request,
    refresh: bool = Query(default=False, description="Force fresh fetch from Binance REST"),
) -> UniverseResponse:
    service: MarketDataService = request.app.state.market_service
    try:
        return await service.get_top_universe(force_refresh=refresh)
    except BinanceDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/klines/{symbol}", response_model=KlineResponse)
async def get_klines(
    request: Request,
    symbol: str,
    timeframe: Timeframe = Query(default=Timeframe.H1),
    limit: int = Query(default=250, ge=10, le=1000),
) -> KlineResponse:
    service: MarketDataService = request.app.state.market_service
    try:
        return await service.get_klines(symbol=symbol, timeframe=timeframe, limit=limit)
    except BinanceDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/indicators/{symbol}", response_model=IndicatorSnapshot)
async def get_symbol_indicators(
    request: Request,
    symbol: str,
    timeframe: Timeframe = Query(default=Timeframe.H1),
    limit: int = Query(default=250, ge=60, le=1000),
) -> IndicatorSnapshot:
    service: MarketDataService = request.app.state.market_service
    try:
        klines = await service.get_klines(symbol=symbol, timeframe=timeframe, limit=limit)
        return compute_indicators(
            symbol=symbol,
            timeframe=timeframe,
            candles=klines.candles,
            include_series=True,
        )
    except BinanceDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/orderbook/{symbol}", response_model=OrderBookSnapshot)
async def get_orderbook(
    request: Request,
    symbol: str,
    limit: int = Query(default=20, ge=5, le=100),
) -> OrderBookSnapshot:
    service: MarketDataService = request.app.state.market_service
    try:
        return await service.get_order_book(symbol=symbol, limit=limit)
    except BinanceDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
