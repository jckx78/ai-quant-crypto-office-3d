"""Top 100 eligible USDT trading pair selection and liquidity/stability filters."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Set

from app.models.market import EligiblePair, MarketDataStatus, Ticker24h, UniverseResponse

# Stablecoins and fiat-pegged base assets excluded when quoted against USDT
EXCLUDED_STABLE_OR_FIAT_BASES: Set[str] = {
    "USDC",
    "FDUSD",
    "TUSD",
    "BUSD",
    "DAI",
    "USDP",
    "USDD",
    "PYUSD",
    "USDE",
    "USD1",
    "BFUSD",
    "XUSD",
    "RLUSD",
    "USDG",
    "SUSD",
    "GUSD",
    "FRAX",
    "LUSD",
    "MIM",
    "UST",
    "USTC",
    "EUR",
    "AEUR",
    "EURI",
    "GBP",
    "AUD",
    "BRL",
    "TRY",
    "ARS",
    "UAH",
    "ZAR",
    "JPY",
    "PLN",
    "RON",
    "IDRT",
    "BIDR",
    "NGN",
    "VAI",
    "USDT",
}

LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def _extract_filter_step(symbol_meta: Dict[str, Any], filter_type: str, key: str) -> float | None:
    for f in symbol_meta.get("filters", []):
        if f.get("filterType") == filter_type and key in f:
            try:
                val = float(f[key])
                return val if val > 0 else None
            except (TypeError, ValueError):
                return None
    return None


def is_eligible_symbol(symbol_meta: Dict[str, Any]) -> bool:
    """Return True if a Binance symbol metadata dict is an eligible spot USDT crypto pair."""
    if symbol_meta.get("quoteAsset") != "USDT":
        return False
    if symbol_meta.get("status") != "TRADING":
        return False
    if not symbol_meta.get("isSpotTradingAllowed", False):
        return False

    base_asset = str(symbol_meta.get("baseAsset", "")).upper()
    if not base_asset or base_asset in EXCLUDED_STABLE_OR_FIAT_BASES:
        return False

    if any(base_asset.endswith(suffix) and len(base_asset) > len(suffix) for suffix in LEVERAGED_SUFFIXES):
        return False

    return True


def build_top_universe(
    exchange_info: Dict[str, Any],
    tickers_24h: List[Ticker24h],
    top_n: int = 100,
    min_quote_volume_usdt: float = 5_000_000.0,
) -> UniverseResponse:
    """Filter eligible USDT pairs and rank top N by 24h quote volume."""
    ticker_map: Dict[str, Ticker24h] = {t.symbol: t for t in tickers_24h}

    candidates: List[Dict[str, Any]] = []
    excluded_count = 0

    for meta in exchange_info.get("symbols", []):
        symbol = meta.get("symbol", "")
        if not is_eligible_symbol(meta):
            if meta.get("quoteAsset") == "USDT":
                excluded_count += 1
            continue

        ticker = ticker_map.get(symbol)
        if ticker is None:
            excluded_count += 1
            continue

        if ticker.quote_volume < min_quote_volume_usdt or ticker.last_price <= 0:
            excluded_count += 1
            continue

        spread_pct = None
        if ticker.bid_price and ticker.ask_price and ticker.bid_price > 0:
            spread_pct = round(((ticker.ask_price - ticker.bid_price) / ticker.bid_price) * 100.0, 4)
            # Exclude illiquid pairs with abnormally wide spread (> 1.5%)
            if spread_pct > 1.5:
                excluded_count += 1
                continue

        candidates.append(
            {
                "symbol": symbol,
                "base_asset": meta["baseAsset"],
                "quote_asset": meta["quoteAsset"],
                "ticker": ticker,
                "spread_pct": spread_pct,
                "tick_size": _extract_filter_step(meta, "PRICE_FILTER", "tickSize"),
                "step_size": _extract_filter_step(meta, "LOT_SIZE", "stepSize"),
            }
        )

    candidates.sort(key=lambda item: item["ticker"].quote_volume, reverse=True)
    selected = candidates[:top_n]

    pairs: List[EligiblePair] = []
    for idx, item in enumerate(selected, start=1):
        t: Ticker24h = item["ticker"]
        pairs.append(
            EligiblePair(
                rank=idx,
                symbol=item["symbol"],
                base_asset=item["base_asset"],
                quote_asset=item["quote_asset"],
                last_price=t.last_price,
                price_change_pct_24h=t.price_change_pct,
                volume_24h=t.volume,
                quote_volume_24h=t.quote_volume,
                high_24h=t.high_price,
                low_24h=t.low_price,
                spread_pct=item["spread_pct"],
                tick_size=item["tick_size"],
                step_size=item["step_size"],
                updated_at=t.updated_at,
            )
        )

    warning = None
    if len(pairs) < top_n:
        warning = (
            f"Only {len(pairs)} eligible pairs met the minimum 24h quote volume filter "
            f"(${min_quote_volume_usdt:,.0f} USDT)."
        )

    return UniverseResponse(
        pairs=pairs,
        total_eligible=len(candidates),
        selected_count=len(pairs),
        excluded_count=excluded_count,
        generated_at=datetime.now(timezone.utc),
        data_status=MarketDataStatus.CONNECTED,
        warning=warning,
    )
