"""Market data service coordinating Binance REST, WebSocket live cache, and universe selection."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional

from app.config import Settings, get_settings
from app.core.binance_client import BinanceDataUnavailableError, BinanceRestClient
from app.core.binance_ws import BinanceWebSocketManager
from app.core.universe import build_top_universe
from app.models.market import (
    ConnectionStatusResponse,
    KlineResponse,
    MarketDataStatus,
    OrderBookSnapshot,
    Timeframe,
    UniverseResponse,
)


class MarketDataService:
    """Centralized market data coordinator for REST queries and live WS updates."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.rest = BinanceRestClient(self.settings)
        self.ws = BinanceWebSocketManager(self.settings)

        self._exchange_info_cache: Optional[Dict] = None
        self._exchange_info_fetched_at: Optional[datetime] = None
        self._universe_cache: Optional[UniverseResponse] = None
        self._universe_lock = asyncio.Lock()

    async def start(self) -> None:
        await self.rest.start()
        await self.ws.start()
        # Non-blocking background ping so server binds port immediately on cloud hosts
        asyncio.create_task(self.rest.ping(), name="binance-initial-ping")

    async def stop(self) -> None:
        await self.ws.stop()
        await self.rest.close()

    async def _get_exchange_info(self, force_refresh: bool = False) -> Dict:
        now = datetime.now(timezone.utc)
        if (
            not force_refresh
            and self._exchange_info_cache is not None
            and self._exchange_info_fetched_at is not None
            and (now - self._exchange_info_fetched_at).total_seconds() < 3600
        ):
            return self._exchange_info_cache

        info = await self.rest.get_exchange_info()
        self._exchange_info_cache = info
        self._exchange_info_fetched_at = now
        return info

    async def get_top_universe(self, force_refresh: bool = False) -> UniverseResponse:
        """Return top 100 eligible USDT pairs, enriched with live WS prices when available."""
        async with self._universe_lock:
            now = datetime.now(timezone.utc)
            cache_valid = (
                not force_refresh
                and self._universe_cache is not None
                and (now - self._universe_cache.generated_at).total_seconds() < 60
            )
            if not cache_valid:
                try:
                    exchange_info = await self._get_exchange_info(force_refresh=force_refresh)
                    tickers = await self.rest.get_24hr_tickers()
                    self._universe_cache = build_top_universe(
                        exchange_info=exchange_info,
                        tickers_24h=tickers,
                        top_n=self.settings.top_pairs_limit,
                        min_quote_volume_usdt=self.settings.min_quote_volume_24h_usdt,
                    )
                except BinanceDataUnavailableError as exc:
                    if self._universe_cache is not None:
                        stale = self._universe_cache.model_copy(deep=True)
                        stale.data_status = MarketDataStatus.DELAYED
                        stale.warning = f"Showing cached data; Binance REST refresh failed: {exc}"
                        return stale
                    raise

            assert self._universe_cache is not None
            # Overlay freshest WS prices onto cached universe pairs without fabricating data
            result = self._universe_cache.model_copy(deep=True)
            for pair in result.pairs:
                ws_tick = self.ws.live_prices.get(pair.symbol)
                if ws_tick is not None and ws_tick.updated_at > pair.updated_at:
                    pair.last_price = ws_tick.last_price
                    pair.quote_volume_24h = ws_tick.quote_volume
                    pair.volume_24h = ws_tick.volume
                    if ws_tick.open_price > 0:
                        pair.price_change_pct_24h = round(
                            ((ws_tick.last_price - ws_tick.open_price) / ws_tick.open_price) * 100.0,
                            4,
                        )
                    pair.updated_at = ws_tick.updated_at

            ws_status = self.ws.get_effective_status()
            if self.rest.status != MarketDataStatus.CONNECTED or ws_status == MarketDataStatus.DELAYED:
                result.data_status = MarketDataStatus.DELAYED
            return result

    async def get_klines(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 250,
    ) -> KlineResponse:
        return await self.rest.get_klines(symbol=symbol, timeframe=timeframe, limit=limit)

    async def get_order_book(self, symbol: str, limit: int = 20) -> OrderBookSnapshot:
        return await self.rest.get_order_book(symbol=symbol, limit=limit)

    def get_connection_status(self) -> ConnectionStatusResponse:
        ws_status = self.ws.get_effective_status()
        data_delayed = (
            self.rest.status != MarketDataStatus.CONNECTED
            or ws_status != MarketDataStatus.CONNECTED
        )
        error_message = self.rest.last_error or self.ws.last_error
        return ConnectionStatusResponse(
            rest_status=self.rest.status,
            ws_status=ws_status,
            active_rest_endpoint=self.rest.active_endpoint,
            ws_endpoint=self.ws.stream_url,
            used_weight_1m=self.rest.rate_limiter.used_weight_1m,
            rate_limit_1m=self.settings.binance_rate_limit_per_min,
            last_rest_sync=self.rest.last_rest_sync,
            last_ws_message=self.ws.last_message_at,
            latency_ms=self.rest.last_latency_ms,
            live_ticker_count=len(self.ws.live_prices),
            data_delayed=data_delayed,
            error_message=error_message,
        )
