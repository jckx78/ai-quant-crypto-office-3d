"""Binance WebSocket stream manager for live market price updates."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Awaitable, Callable, Dict, List, Optional

import websockets
from websockets.exceptions import ConnectionClosed

from app.config import Settings, get_settings
from app.models.market import MarketDataStatus

logger = logging.getLogger(__name__)


class LivePriceCacheItem:
    __slots__ = ("symbol", "last_price", "open_price", "high_price", "low_price", "volume", "quote_volume", "updated_at")

    def __init__(
        self,
        symbol: str,
        last_price: float,
        open_price: float,
        high_price: float,
        low_price: float,
        volume: float,
        quote_volume: float,
        updated_at: datetime,
    ) -> None:
        self.symbol = symbol
        self.last_price = last_price
        self.open_price = open_price
        self.high_price = high_price
        self.low_price = low_price
        self.volume = volume
        self.quote_volume = quote_volume
        self.updated_at = updated_at


TickListener = Callable[[List[Dict[str, object]]], Awaitable[None]]


class BinanceWebSocketManager:
    """Maintains a live Binance !miniTicker@arr WebSocket stream with auto-reconnect."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._stream_urls = [
            f"{self.settings.binance_ws_base_url.rstrip('/')}/ws/!miniTicker@arr",
            f"{self.settings.binance_ws_fallback_url.rstrip('/')}/ws/!miniTicker@arr",
        ]
        self._stream_url = self._stream_urls[0]
        self._task: Optional[asyncio.Task[None]] = None
        self._running = False
        self._listeners: List[TickListener] = []

        self.status: MarketDataStatus = MarketDataStatus.CONNECTING
        self.last_message_at: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.live_prices: Dict[str, LivePriceCacheItem] = {}

    @property
    def stream_url(self) -> str:
        return self._stream_url

    def add_listener(self, listener: TickListener) -> None:
        self._listeners.append(listener)

    def remove_listener(self, listener: TickListener) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def is_data_delayed(self, max_age_seconds: float = 15.0) -> bool:
        if self.last_message_at is None:
            return True
        age = (datetime.now(timezone.utc) - self.last_message_at).total_seconds()
        return age > max_age_seconds

    def get_effective_status(self) -> MarketDataStatus:
        if not self._running:
            return MarketDataStatus.UNAVAILABLE
        if self.status == MarketDataStatus.CONNECTED and self.is_data_delayed():
            return MarketDataStatus.DELAYED
        return self.status

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="binance-ws-miniticker")

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self.status = MarketDataStatus.UNAVAILABLE

    async def _run_loop(self) -> None:
        backoff = 1.0
        url_idx = 0
        while self._running:
            current_url = self._stream_urls[url_idx % len(self._stream_urls)]
            self._stream_url = current_url
            try:
                self.status = MarketDataStatus.CONNECTING
                async with websockets.connect(
                    current_url,
                    ping_interval=20,
                    ping_timeout=20,
                    max_size=4 * 1024 * 1024,
                ) as ws:
                    self.status = MarketDataStatus.CONNECTED
                    self.last_error = None
                    backoff = 1.0
                    logger.info("Connected to Binance WebSocket stream: %s", current_url)

                    async for raw_msg in ws:
                        if not self._running:
                            break
                        await self._handle_message(raw_msg)

            except asyncio.CancelledError:
                break
            except (ConnectionClosed, OSError, TimeoutError, Exception) as exc:
                self.status = MarketDataStatus.DELAYED if self.live_prices else MarketDataStatus.UNAVAILABLE
                self.last_error = str(exc)
                logger.warning("Binance WebSocket disconnected (%s); reconnecting in %.1fs", exc, backoff)
                url_idx += 1
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2.0, 30.0)

    async def _handle_message(self, raw_msg: str | bytes) -> None:
        try:
            payload = json.loads(raw_msg)
        except ValueError:
            return

        if not isinstance(payload, list):
            return

        now = datetime.now(timezone.utc)
        self.last_message_at = now
        self.status = MarketDataStatus.CONNECTED

        updates: List[Dict[str, object]] = []
        for item in payload:
            try:
                symbol = str(item["s"])
                if not symbol.endswith("USDT"):
                    continue
                close_p = float(item["c"])
                open_p = float(item["o"])
                high_p = float(item["h"])
                low_p = float(item["l"])
                vol = float(item["v"])
                q_vol = float(item["q"])
                if close_p <= 0 or open_p <= 0:
                    continue
            except (KeyError, TypeError, ValueError):
                continue

            self.live_prices[symbol] = LivePriceCacheItem(
                symbol=symbol,
                last_price=close_p,
                open_price=open_p,
                high_price=high_p,
                low_price=low_p,
                volume=vol,
                quote_volume=q_vol,
                updated_at=now,
            )
            pct = ((close_p - open_p) / open_p) * 100.0
            updates.append(
                {
                    "symbol": symbol,
                    "last_price": close_p,
                    "price_change_pct_24h": round(pct, 4),
                    "quote_volume_24h": q_vol,
                    "updated_at": now.isoformat(),
                }
            )

        if updates and self._listeners:
            for listener in list(self._listeners):
                try:
                    await listener(updates)
                except Exception as exc:
                    logger.debug("WS listener error: %s", exc)
