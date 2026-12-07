"""Async Binance public market data REST client with validation, retries, and rate limiting."""

from __future__ import annotations

import asyncio
import logging
import math
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import Settings, get_settings
from app.core.rate_limiter import BinanceRateLimiter
from app.models.market import (
    TIMEFRAME_MILLISECONDS,
    Candle,
    KlineResponse,
    MarketDataStatus,
    OrderBookLevel,
    OrderBookSnapshot,
    Ticker24h,
    Timeframe,
)

logger = logging.getLogger(__name__)


class BinanceDataUnavailableError(RuntimeError):
    """Raised when Binance public endpoints cannot be reached or return invalid data."""


class BinanceRestClient:
    """Async REST client for Binance public market data endpoints."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.rate_limiter = BinanceRateLimiter(
            max_weight_per_min=self.settings.binance_rate_limit_per_min
        )
        raw_endpoints = [
            self.settings.binance_rest_base_url.rstrip("/"),
            self.settings.binance_rest_fallback_url.rstrip("/"),
            "https://api4.binance.com",
            "https://api1.binance.com",
            "https://api2.binance.com",
            "https://api3.binance.com",
            "https://api-gcp.binance.com",
        ]
        self._endpoints = list(dict.fromkeys(ep for ep in raw_endpoints if ep))
        self._active_endpoint = self._endpoints[0]
        self._client: Optional[httpx.AsyncClient] = None

        # Connection telemetry
        self.status: MarketDataStatus = MarketDataStatus.CONNECTING
        self.last_rest_sync: Optional[datetime] = None
        self.last_latency_ms: Optional[float] = None
        self.last_error: Optional[str] = None

    async def start(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.binance_request_timeout_sec),
                headers={"User-Agent": "AI-Quant-Crypto-Office-3D/0.1"},
            )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def active_endpoint(self) -> str:
        return self._active_endpoint

    async def _request(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        weight: int = 1,
    ) -> Any:
        await self.start()
        assert self._client is not None

        last_exc: Optional[Exception] = None
        ordered_endpoints = [self._active_endpoint] + [
            ep for ep in self._endpoints if ep != self._active_endpoint
        ]
        for endpoint in ordered_endpoints:
            for attempt in range(1, self.settings.binance_max_retries + 1):
                await self.rate_limiter.acquire(weight=weight)
                started = time.perf_counter()
                try:
                    url = f"{endpoint}{path}"
                    resp = await self._client.get(url, params=params)
                    elapsed_ms = (time.perf_counter() - started) * 1000.0

                    if resp.status_code in (418, 451):
                        self.status = MarketDataStatus.DELAYED
                        self.last_error = (
                            f"HTTP {resp.status_code} on {endpoint} (IP rate-limited/restricted)"
                        )
                        logger.warning(
                            "Binance %s returned HTTP %s on %s; switching to next mirror",
                            endpoint,
                            resp.status_code,
                            path,
                        )
                        break

                    if resp.status_code == 429:
                        await self.rate_limiter.update_from_headers(
                            resp.headers.get("X-MBX-USED-WEIGHT-1M"),
                            resp.headers.get("Retry-After"),
                        )
                        backoff = min(float(resp.headers.get("Retry-After", 2**attempt)), 10.0)
                        logger.warning(
                            "Binance rate limit hit (429) on %s; cooling down %.1fs",
                            path,
                            backoff,
                        )
                        self.status = MarketDataStatus.DELAYED
                        self.last_error = "Rate limited (429)"
                        await self.rate_limiter.trigger_cooldown(backoff)
                        await asyncio.sleep(backoff)
                        continue

                    await self.rate_limiter.update_from_headers(
                        resp.headers.get("X-MBX-USED-WEIGHT-1M"),
                        None,
                    )

                    if resp.status_code >= 500:
                        self.status = MarketDataStatus.DELAYED
                        self.last_error = f"Binance server error {resp.status_code}"
                        await asyncio.sleep(0.5 * (2 ** (attempt - 1)))
                        continue

                    resp.raise_for_status()
                    payload = resp.json()

                    self._active_endpoint = endpoint
                    self.status = MarketDataStatus.CONNECTED
                    self.last_rest_sync = datetime.now(timezone.utc)
                    self.last_latency_ms = round(elapsed_ms, 2)
                    self.last_error = None
                    return payload

                except (httpx.TimeoutException, httpx.TransportError, ValueError) as exc:
                    last_exc = exc
                    self.last_error = str(exc)
                    logger.warning(
                        "Binance request error on %s%s (attempt %d/%d): %s",
                        endpoint,
                        path,
                        attempt,
                        self.settings.binance_max_retries,
                        exc,
                    )
                    await asyncio.sleep(0.5 * (2 ** (attempt - 1)))
                except httpx.HTTPStatusError as exc:
                    # 4xx client error other than 418/429 should not blindly retry
                    self.last_error = f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
                    raise BinanceDataUnavailableError(self.last_error) from exc
                finally:
                    self.rate_limiter.release()

        self.status = MarketDataStatus.UNAVAILABLE
        raise BinanceDataUnavailableError(
            f"Unable to fetch {path} from Binance endpoints: {self.last_error or last_exc}"
        )

    async def ping(self) -> Tuple[bool, Optional[float]]:
        """Check Binance API reachability and return (ok, latency_ms)."""
        try:
            await self._request("/api/v3/ping", weight=1)
            return True, self.last_latency_ms
        except Exception as exc:
            logger.error("Binance ping failed: %s", exc)
            return False, None

    async def get_server_time(self) -> int:
        data = await self._request("/api/v3/time", weight=1)
        return int(data["serverTime"])

    async def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange trading rules and symbol metadata (weight=20)."""
        data = await self._request("/api/v3/exchangeInfo", weight=20)
        if not isinstance(data, dict) or "symbols" not in data:
            raise BinanceDataUnavailableError("Malformed exchangeInfo payload from Binance")
        return data

    async def get_24hr_tickers(self) -> List[Ticker24h]:
        """Fetch 24h rolling window statistics for all symbols (weight=80)."""
        raw_list = await self._request("/api/v3/ticker/24hr", weight=80)
        if not isinstance(raw_list, list):
            raise BinanceDataUnavailableError("Malformed 24hr ticker payload from Binance")

        tickers: List[Ticker24h] = []
        now = datetime.now(timezone.utc)
        for item in raw_list:
            try:
                last_price = float(item["lastPrice"])
                high_price = float(item["highPrice"])
                low_price = float(item["lowPrice"])
                volume = float(item["volume"])
                quote_volume = float(item["quoteVolume"])
                pct = float(item["priceChangePercent"])
                if not all(
                    math.isfinite(v)
                    for v in (last_price, high_price, low_price, volume, quote_volume, pct)
                ):
                    continue
                if last_price <= 0 or high_price <= 0 or low_price <= 0:
                    continue
                bid = float(item["bidPrice"]) if float(item.get("bidPrice", 0)) > 0 else None
                ask = float(item["askPrice"]) if float(item.get("askPrice", 0)) > 0 else None
                tickers.append(
                    Ticker24h(
                        symbol=item["symbol"],
                        last_price=last_price,
                        price_change_pct=pct,
                        volume=volume,
                        quote_volume=quote_volume,
                        high_price=high_price,
                        low_price=low_price,
                        bid_price=bid,
                        ask_price=ask,
                        updated_at=now,
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return tickers

    async def get_klines(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 250,
    ) -> KlineResponse:
        """Fetch and validate OHLCV candlestick data for a symbol and timeframe."""
        safe_limit = max(1, min(limit, 1000))
        raw = await self._request(
            "/api/v3/klines",
            params={"symbol": symbol.upper(), "interval": timeframe.value, "limit": safe_limit},
            weight=2,
        )
        if not isinstance(raw, list):
            raise BinanceDataUnavailableError(f"Malformed klines payload for {symbol}")

        candles: List[Candle] = []
        last_open_time = -1
        for row in raw:
            if not isinstance(row, list) or len(row) < 9:
                continue
            try:
                open_time = int(row[0])
                o, h, l, c = float(row[1]), float(row[2]), float(row[3]), float(row[4])
                vol = float(row[5])
                close_time = int(row[6])
                q_vol = float(row[7])
                trades = int(row[8])
            except (TypeError, ValueError):
                continue

            if not all(math.isfinite(v) for v in (o, h, l, c, vol, q_vol)):
                continue
            if min(o, h, l, c) <= 0 or vol < 0 or q_vol < 0:
                continue
            if h < max(o, c) or l > min(o, c) or h < l:
                continue
            if open_time <= last_open_time:
                continue

            last_open_time = open_time
            candles.append(
                Candle(
                    open_time=open_time,
                    open=o,
                    high=h,
                    low=l,
                    close=c,
                    volume=vol,
                    close_time=close_time,
                    quote_volume=q_vol,
                    trades=max(0, trades),
                )
            )

        if not candles:
            raise BinanceDataUnavailableError(
                f"No valid OHLCV candles returned for {symbol} ({timeframe.value})"
            )

        # Detect missing candle gaps in sequence
        step_ms = TIMEFRAME_MILLISECONDS[timeframe]
        missing_count = 0
        for idx in range(1, len(candles)):
            diff = candles[idx].open_time - candles[idx - 1].open_time
            if diff > step_ms * 1.5:
                missing_count += max(0, round(diff / step_ms) - 1)

        return KlineResponse(
            symbol=symbol.upper(),
            timeframe=timeframe,
            candles=candles,
            count=len(candles),
            missing_candles_count=missing_count,
            is_complete=(missing_count == 0),
            data_status=self.status,
        )

    async def get_order_book(self, symbol: str, limit: int = 20) -> OrderBookSnapshot:
        """Fetch top order book bids/asks and compute spread."""
        allowed = (5, 10, 20, 50, 100)
        valid_limit = min(allowed, key=lambda x: abs(x - limit))
        weight = 5 if valid_limit <= 100 else 25
        raw = await self._request(
            "/api/v3/depth",
            params={"symbol": symbol.upper(), "limit": valid_limit},
            weight=weight,
        )

        bids = [
            OrderBookLevel(price=float(p), quantity=float(q))
            for p, q in raw.get("bids", [])
            if float(p) > 0 and float(q) >= 0
        ]
        asks = [
            OrderBookLevel(price=float(p), quantity=float(q))
            for p, q in raw.get("asks", [])
            if float(p) > 0 and float(q) >= 0
        ]

        best_bid = bids[0].price if bids else None
        best_ask = asks[0].price if asks else None
        spread_pct = None
        if best_bid and best_ask and best_bid > 0:
            spread_pct = round(((best_ask - best_bid) / best_bid) * 100.0, 4)

        return OrderBookSnapshot(
            symbol=symbol.upper(),
            last_update_id=int(raw.get("lastUpdateId", 0)),
            bids=bids,
            asks=asks,
            best_bid=best_bid,
            best_ask=best_ask,
            spread_pct=spread_pct,
        )
