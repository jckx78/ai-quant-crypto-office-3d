"""Market data, OHLCV, order book, and Binance connection status models."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class Timeframe(str, Enum):
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"


TIMEFRAME_MILLISECONDS = {
    Timeframe.M5: 5 * 60 * 1000,
    Timeframe.M15: 15 * 60 * 1000,
    Timeframe.H1: 60 * 60 * 1000,
    Timeframe.H4: 4 * 60 * 60 * 1000,
    Timeframe.D1: 24 * 60 * 60 * 1000,
}


class MarketDataStatus(str, Enum):
    CONNECTED = "CONNECTED"
    CONNECTING = "CONNECTING"
    DELAYED = "DELAYED"
    UNAVAILABLE = "UNAVAILABLE"


class Candle(BaseModel):
    open_time: int = Field(..., description="Candle open time in UTC milliseconds")
    open: float = Field(..., gt=0)
    high: float = Field(..., gt=0)
    low: float = Field(..., gt=0)
    close: float = Field(..., gt=0)
    volume: float = Field(..., ge=0)
    close_time: int = Field(..., description="Candle close time in UTC milliseconds")
    quote_volume: float = Field(..., ge=0)
    trades: int = Field(default=0, ge=0)


class KlineResponse(BaseModel):
    symbol: str
    timeframe: Timeframe
    candles: List[Candle]
    count: int
    missing_candles_count: int = 0
    is_complete: bool = True
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data_status: MarketDataStatus = MarketDataStatus.CONNECTED


class Ticker24h(BaseModel):
    symbol: str
    last_price: float = Field(..., gt=0)
    price_change_pct: float
    volume: float = Field(..., ge=0)
    quote_volume: float = Field(..., ge=0)
    high_price: float = Field(..., gt=0)
    low_price: float = Field(..., gt=0)
    bid_price: Optional[float] = None
    ask_price: Optional[float] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_stale: bool = False


class EligiblePair(BaseModel):
    rank: int = Field(..., ge=1)
    symbol: str
    base_asset: str
    quote_asset: str
    last_price: float = Field(..., gt=0)
    price_change_pct_24h: float
    volume_24h: float = Field(..., ge=0)
    quote_volume_24h: float = Field(..., ge=0)
    high_24h: float = Field(..., gt=0)
    low_24h: float = Field(..., gt=0)
    spread_pct: Optional[float] = None
    tick_size: Optional[float] = None
    step_size: Optional[float] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class UniverseResponse(BaseModel):
    pairs: List[EligiblePair]
    total_eligible: int
    selected_count: int
    excluded_count: int
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data_status: MarketDataStatus = MarketDataStatus.CONNECTED
    warning: Optional[str] = None


class OrderBookLevel(BaseModel):
    price: float = Field(..., gt=0)
    quantity: float = Field(..., ge=0)


class OrderBookSnapshot(BaseModel):
    symbol: str
    last_update_id: int
    bids: List[OrderBookLevel]
    asks: List[OrderBookLevel]
    best_bid: Optional[float] = None
    best_ask: Optional[float] = None
    spread_pct: Optional[float] = None
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ConnectionStatusResponse(BaseModel):
    rest_status: MarketDataStatus
    ws_status: MarketDataStatus
    active_rest_endpoint: str
    ws_endpoint: str
    used_weight_1m: int
    rate_limit_1m: int
    last_rest_sync: Optional[datetime] = None
    last_ws_message: Optional[datetime] = None
    latency_ms: Optional[float] = None
    live_ticker_count: int = 0
    data_delayed: bool = False
    error_message: Optional[str] = None
