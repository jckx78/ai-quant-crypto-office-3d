"""Deterministic technical indicator & market structure calculation using Pandas and NumPy."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.models.market import Candle, Timeframe
from app.models.trading import IndicatorSnapshot


def candles_to_dataframe(candles: List[Candle]) -> pd.DataFrame:
    """Convert validated Candle models into a clean OHLCV DataFrame."""
    df = pd.DataFrame(
        [
            {
                "open_time": c.open_time,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
                "quote_volume": c.quote_volume,
            }
            for c in candles
        ]
    )
    df = df.sort_values("open_time").reset_index(drop=True)
    return df


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean().bfill()


def compute_adx(df: pd.DataFrame, period: int = 14) -> Tuple[pd.Series, pd.Series, pd.Series]:
    high = df["high"]
    low = df["low"]
    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    atr = compute_atr(df, period=period).replace(0.0, np.nan)
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(
        alpha=1.0 / period, min_periods=period, adjust=False
    ).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(
        alpha=1.0 / period, min_periods=period, adjust=False
    ).mean() / atr

    dx_denom = (plus_di + minus_di).replace(0.0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / dx_denom
    adx = dx.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    return adx.fillna(0.0), plus_di.fillna(0.0), minus_di.fillna(0.0)


def detect_market_structure(
    df: pd.DataFrame,
    pivot_window: int = 3,
) -> Tuple[float, float, str, Optional[str], Optional[str]]:
    """
    Identify recent swing highs/lows, HH/HL/LH/LL classification, BOS, and CHoCH.
    """
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    n = len(df)

    swing_highs: List[Tuple[int, float]] = []
    swing_lows: List[Tuple[int, float]] = []

    for i in range(pivot_window, n - pivot_window):
        window_h = highs[i - pivot_window : i + pivot_window + 1]
        window_l = lows[i - pivot_window : i + pivot_window + 1]
        if highs[i] == window_h.max():
            swing_highs.append((i, float(highs[i])))
        if lows[i] == window_l.min():
            swing_lows.append((i, float(lows[i])))

    last_swing_high = swing_highs[-1][1] if swing_highs else float(df["high"].tail(20).max())
    last_swing_low = swing_lows[-1][1] if swing_lows else float(df["low"].tail(20).min())

    structure_label = "RANGE"
    bos_detected: Optional[str] = None
    choch_detected: Optional[str] = None

    if len(swing_highs) >= 2 and len(swing_lows) >= 2:
        prev_sh, curr_sh = swing_highs[-2][1], swing_highs[-1][1]
        prev_sl, curr_sl = swing_lows[-2][1], swing_lows[-1][1]
        latest_close = float(closes[-1])

        hh = curr_sh > prev_sh
        hl = curr_sl > prev_sl
        lh = curr_sh < prev_sh
        ll = curr_sl < prev_sl

        if hh and hl:
            structure_label = "HH/HL"
        elif lh and ll:
            structure_label = "LH/LL"
        elif hh and ll:
            structure_label = "EXPANSION"
        else:
            structure_label = "CONSOLIDATION"

        # Break of Structure (BOS) in direction of existing structure
        if structure_label == "HH/HL" and latest_close > curr_sh:
            bos_detected = "BULLISH_BOS"
        elif structure_label == "LH/LL" and latest_close < curr_sl:
            bos_detected = "BEARISH_BOS"

        # Change of Character (CHoCH) against prior structure
        if structure_label == "LH/LL" and latest_close > curr_sh:
            choch_detected = "BULLISH_CHOCH"
        elif structure_label == "HH/HL" and latest_close < curr_sl:
            choch_detected = "BEARISH_CHOCH"
        elif structure_label in ("RANGE", "CONSOLIDATION"):
            if latest_close > curr_sh:
                bos_detected = "BULLISH_BOS"
            elif latest_close < curr_sl:
                bos_detected = "BEARISH_BOS"

    return last_swing_high, last_swing_low, structure_label, bos_detected, choch_detected


def compute_indicators(
    symbol: str,
    timeframe: Timeframe,
    candles: List[Candle],
    include_series: bool = False,
) -> IndicatorSnapshot:
    """Compute all quantitative technical indicators and structure metrics from OHLCV."""
    if len(candles) < 30:
        raise ValueError(f"Insufficient candles ({len(candles)}) for {symbol} {timeframe.value}")

    df = candles_to_dataframe(candles)

    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()

    df["rsi"] = compute_rsi(df["close"], period=14)
    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd_line"] = ema12 - ema26
    df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd_line"] - df["macd_signal"]

    df["atr"] = compute_atr(df, period=14)
    adx, plus_di, minus_di = compute_adx(df, period=14)
    df["adx"] = adx
    df["plus_di"] = plus_di
    df["minus_di"] = minus_di

    df["vol_sma20"] = df["volume"].rolling(window=20, min_periods=1).mean()

    last = df.iloc[-1]
    close_val = float(last["close"])
    atr_val = float(last["atr"])
    vol_sma = float(last["vol_sma20"])
    vol_val = float(last["volume"])
    vol_ratio = (vol_val / vol_sma) if vol_sma > 0 else 1.0

    swing_high, swing_low, structure_label, bos, choch = detect_market_structure(df)

    ema20_series: List[Dict[str, float | int]] = []
    ema50_series: List[Dict[str, float | int]] = []
    ema200_series: List[Dict[str, float | int]] = []

    if include_series:
        for row in df.itertuples(index=False):
            ts = int(row.open_time // 1000)
            ema20_series.append({"time": ts, "value": round(float(row.ema20), 8)})
            ema50_series.append({"time": ts, "value": round(float(row.ema50), 8)})
            ema200_series.append({"time": ts, "value": round(float(row.ema200), 8)})

    return IndicatorSnapshot(
        symbol=symbol.upper(),
        timeframe=timeframe,
        close=close_val,
        ema20=float(last["ema20"]),
        ema50=float(last["ema50"]),
        ema200=float(last["ema200"]),
        adx=round(float(last["adx"]), 2),
        plus_di=round(float(last["plus_di"]), 2),
        minus_di=round(float(last["minus_di"]), 2),
        rsi=round(float(last["rsi"]), 2),
        macd_line=float(last["macd_line"]),
        macd_signal=float(last["macd_signal"]),
        macd_hist=float(last["macd_hist"]),
        atr=atr_val,
        atr_pct=round((atr_val / close_val) * 100.0, 4) if close_val > 0 else 0.0,
        volume=vol_val,
        volume_sma20=vol_sma,
        volume_ratio=round(vol_ratio, 3),
        swing_high=swing_high,
        swing_low=swing_low,
        structure_label=structure_label,
        bos_detected=bos,
        choch_detected=choch,
        ema20_series=ema20_series,
        ema50_series=ema50_series,
        ema200_series=ema200_series,
    )
