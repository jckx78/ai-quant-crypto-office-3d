"""Tests for eligible USDT pair filtering and top-100 liquidity ranking."""

from app.core.universe import build_top_universe, is_eligible_symbol
from app.models.market import Ticker24h


def _sym(symbol: str, base: str, quote: str = "USDT", status: str = "TRADING", spot: bool = True) -> dict:
    return {
        "symbol": symbol,
        "baseAsset": base,
        "quoteAsset": quote,
        "status": status,
        "isSpotTradingAllowed": spot,
        "filters": [
            {"filterType": "PRICE_FILTER", "tickSize": "0.01"},
            {"filterType": "LOT_SIZE", "stepSize": "0.001"},
        ],
    }


def _ticker(symbol: str, price: float, quote_vol: float, bid: float | None = None, ask: float | None = None) -> Ticker24h:
    return Ticker24h(
        symbol=symbol,
        last_price=price,
        price_change_pct=2.5,
        volume=quote_vol / price,
        quote_volume=quote_vol,
        high_price=price * 1.03,
        low_price=price * 0.97,
        bid_price=bid,
        ask_price=ask,
    )


def test_is_eligible_symbol_excludes_stables_leveraged_and_inactive() -> None:
    assert is_eligible_symbol(_sym("BTCUSDT", "BTC")) is True
    assert is_eligible_symbol(_sym("USDCUSDT", "USDC")) is False
    assert is_eligible_symbol(_sym("FDUSDUSDT", "FDUSD")) is False
    assert is_eligible_symbol(_sym("EURUSDT", "EUR")) is False
    assert is_eligible_symbol(_sym("BTCUPUSDT", "BTCUP")) is False
    assert is_eligible_symbol(_sym("ETHBTC", "ETH", quote="BTC")) is False
    assert is_eligible_symbol(_sym("DEADUSDT", "DEAD", status="BREAK")) is False
    assert is_eligible_symbol(_sym("NOSPOTUSDT", "NOSPOT", spot=False)) is False


def test_build_top_universe_ranks_by_quote_volume_and_filters_liquidity() -> None:
    exchange_info = {
        "symbols": [
            _sym("BTCUSDT", "BTC"),
            _sym("ETHUSDT", "ETH"),
            _sym("USDCUSDT", "USDC"),
            _sym("LOWVOLUSDT", "LOWVOL"),
            _sym("WIDESPREADUSDT", "WIDESPREAD"),
        ]
    }
    tickers = [
        _ticker("ETHUSDT", 3200.0, 800_000_000.0, bid=3199.5, ask=3200.5),
        _ticker("BTCUSDT", 95000.0, 2_500_000_000.0, bid=94999.0, ask=95001.0),
        _ticker("USDCUSDT", 1.0, 1_500_000_000.0),
        _ticker("LOWVOLUSDT", 0.5, 100_000.0),
        _ticker("WIDESPREADUSDT", 10.0, 20_000_000.0, bid=9.5, ask=10.0),
    ]

    universe = build_top_universe(
        exchange_info=exchange_info,
        tickers_24h=tickers,
        top_n=100,
        min_quote_volume_usdt=5_000_000.0,
    )

    assert universe.selected_count == 2
    assert [p.symbol for p in universe.pairs] == ["BTCUSDT", "ETHUSDT"]
    assert universe.pairs[0].rank == 1
    assert universe.pairs[1].rank == 2
    assert universe.excluded_count == 3
