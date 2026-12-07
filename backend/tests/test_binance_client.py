"""Tests for BinanceRestClient validation, retries, fallback, and error handling."""

import pytest
import respx
from httpx import Response

from app.config import Settings
from app.core.binance_client import BinanceDataUnavailableError, BinanceRestClient
from app.models.market import MarketDataStatus, Timeframe


def _test_settings() -> Settings:
    return Settings(
        binance_rest_base_url="https://api.binance.com",
        binance_rest_fallback_url="https://data-api.binance.vision",
        binance_max_retries=2,
        binance_request_timeout_sec=5.0,
    )


@pytest.mark.asyncio
@respx.mock
async def test_get_klines_validates_and_detects_missing_candles() -> None:
    t0 = 1_700_000_000_000
    step = 3_600_000  # 1h
    payload = [
        [t0, "100.0", "105.0", "99.0", "102.0", "1200.0", t0 + step - 1, "122400.0", 50],
        # Invalid candle (negative open) must be filtered out
        [t0 + step, "-1.0", "105.0", "99.0", "102.0", "100.0", t0 + 2 * step - 1, "100.0", 1],
        # Gap of 1 missing candle at t0 + step
        [t0 + 2 * step, "102.0", "106.0", "101.0", "104.0", "1500.0", t0 + 3 * step - 1, "156000.0", 60],
    ]
    respx.get("https://api.binance.com/api/v3/klines").mock(
        return_value=Response(200, json=payload, headers={"X-MBX-USED-WEIGHT-1M": "12"})
    )

    client = BinanceRestClient(_test_settings())
    try:
        res = await client.get_klines("btcusdt", Timeframe.H1, limit=10)
        assert res.symbol == "BTCUSDT"
        assert res.count == 2
        assert res.missing_candles_count == 1
        assert res.is_complete is False
        assert client.rate_limiter.used_weight_1m >= 12
        assert client.status == MarketDataStatus.CONNECTED
    finally:
        await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_fallback_endpoint_on_primary_failure() -> None:
    respx.get("https://api.binance.com/api/v3/ping").mock(return_value=Response(503))
    respx.get("https://data-api.binance.vision/api/v3/ping").mock(return_value=Response(200, json={}))

    client = BinanceRestClient(_test_settings())
    try:
        ok, latency = await client.ping()
        assert ok is True
        assert latency is not None
        assert client.active_endpoint == "https://data-api.binance.vision"
        assert client.status == MarketDataStatus.CONNECTED
    finally:
        await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_raises_unavailable_when_all_endpoints_fail() -> None:
    respx.get("https://api.binance.com/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://data-api.binance.vision/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://api4.binance.com/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://api1.binance.com/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://api2.binance.com/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://api3.binance.com/api/v3/depth").mock(return_value=Response(503))
    respx.get("https://api-gcp.binance.com/api/v3/depth").mock(return_value=Response(503))

    client = BinanceRestClient(_test_settings())
    try:
        with pytest.raises(BinanceDataUnavailableError):
            await client.get_order_book("BTCUSDT", limit=20)
        assert client.status == MarketDataStatus.UNAVAILABLE
    finally:
        await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_418_with_huge_retry_after_switches_mirror_immediately() -> None:
    respx.get("https://api.binance.com/api/v3/ping").mock(
        return_value=Response(418, headers={"Retry-After": "8273"})
    )
    respx.get("https://data-api.binance.vision/api/v3/ping").mock(
        return_value=Response(200, json={})
    )

    client = BinanceRestClient(_test_settings())
    try:
        ok, _ = await client.ping()
        assert ok is True
        assert client.active_endpoint == "https://data-api.binance.vision"
    finally:
        await client.close()
