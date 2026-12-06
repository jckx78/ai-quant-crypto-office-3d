"use client";

import { useEffect, useRef } from "react";
import {
  ColorType,
  createChart,
  LineStyle,
  type IChartApi,
  type Time,
} from "lightweight-charts";
import type { Candle } from "@/types/market";
import type { IndicatorSnapshot, SignalRecord } from "@/types/trading";

interface CandlestickViewerProps {
  symbol: string;
  candles: Candle[];
  indicators?: IndicatorSnapshot | null;
  activeSignal?: SignalRecord | null;
  showEmas?: boolean;
  loading?: boolean;
  error?: string | null;
}

export function CandlestickViewer({
  symbol,
  candles,
  indicators,
  activeSignal,
  showEmas = true,
  loading,
  error,
}: CandlestickViewerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const chart = createChart(el, {
      layout: {
        background: { type: ColorType.Solid, color: "#070c1c" },
        textColor: "#94a3b8",
      },
      grid: {
        vertLines: { color: "rgba(30, 41, 59, 0.45)" },
        horzLines: { color: "rgba(30, 41, 59, 0.45)" },
      },
      crosshair: { mode: 1 },
      rightPriceScale: { borderColor: "rgba(0, 240, 255, 0.2)" },
      timeScale: {
        borderColor: "rgba(0, 240, 255, 0.2)",
        timeVisible: true,
        secondsVisible: false,
      },
      width: el.clientWidth,
      height: 410,
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });

    if (candles.length > 0) {
      candleSeries.setData(
        candles.map((c) => ({
          time: Math.floor(c.open_time / 1000) as Time,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        }))
      );
      volumeSeries.setData(
        candles.map((c) => ({
          time: Math.floor(c.open_time / 1000) as Time,
          value: c.volume,
          color: c.close >= c.open ? "rgba(16, 185, 129, 0.35)" : "rgba(239, 68, 68, 0.35)",
        }))
      );

      if (showEmas && indicators) {
        if (indicators.ema20_series?.length) {
          const ema20 = chart.addLineSeries({
            color: "#00f0ff",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
          });
          ema20.setData(
            indicators.ema20_series.map((p) => ({ time: p.time as Time, value: p.value }))
          );
        }
        if (indicators.ema50_series?.length) {
          const ema50 = chart.addLineSeries({
            color: "#f59e0b",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
          });
          ema50.setData(
            indicators.ema50_series.map((p) => ({ time: p.time as Time, value: p.value }))
          );
        }
        if (indicators.ema200_series?.length) {
          const ema200 = chart.addLineSeries({
            color: "#a855f7",
            lineWidth: 2,
            priceLineVisible: false,
            lastValueVisible: false,
          });
          ema200.setData(
            indicators.ema200_series.map((p) => ({ time: p.time as Time, value: p.value }))
          );
        }
      }

      // Draw Entry, Stop Loss, TP1, TP2, TP3 lines if an active directional signal exists
      if (activeSignal && activeSignal.direction !== "WAIT" && activeSignal.entry_price) {
        candleSeries.createPriceLine({
          price: activeSignal.entry_price,
          color: "#00f0ff",
          lineWidth: 2,
          lineStyle: LineStyle.Solid,
          axisLabelVisible: true,
          title: `ENTRY (${activeSignal.direction})`,
        });
        if (activeSignal.stop_loss) {
          candleSeries.createPriceLine({
            price: activeSignal.stop_loss,
            color: "#ef4444",
            lineWidth: 2,
            lineStyle: LineStyle.Dashed,
            axisLabelVisible: true,
            title: "STOP LOSS",
          });
        }
        if (activeSignal.tp1) {
          candleSeries.createPriceLine({
            price: activeSignal.tp1,
            color: "#10b981",
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            axisLabelVisible: true,
            title: "TP1",
          });
        }
        if (activeSignal.tp2) {
          candleSeries.createPriceLine({
            price: activeSignal.tp2,
            color: "#34d399",
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            axisLabelVisible: true,
            title: "TP2",
          });
        }
        if (activeSignal.tp3) {
          candleSeries.createPriceLine({
            price: activeSignal.tp3,
            color: "#6ee7b7",
            lineWidth: 1,
            lineStyle: LineStyle.Dotted,
            axisLabelVisible: true,
            title: "TP3",
          });
        }
      }

      chart.timeScale().fitContent();
    }

    chartRef.current = chart;

    const handleResize = () => {
      if (containerRef.current && chartRef.current) {
        chartRef.current.applyOptions({ width: containerRef.current.clientWidth });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
      chartRef.current = null;
    };
  }, [candles, indicators, activeSignal, showEmas]);

  if (error) {
    return (
      <div className="flex h-[410px] items-center justify-center rounded-xl border border-rose-500/30 bg-rose-950/10 p-6 text-sm text-rose-300">
        Unable to load Binance OHLCV for {symbol}: {error}
      </div>
    );
  }

  return (
    <div className="relative w-full overflow-hidden rounded-xl border border-cyan-500/20 bg-[#070c1c]">
      {loading && (
        <div className="absolute inset-0 z-10 flex items-center justify-center bg-obsidian/70 text-xs font-medium text-cyberCyan">
          Fetching live Binance OHLCV &amp; Indicators for {symbol}...
        </div>
      )}
      <div ref={containerRef} className="w-full" />
    </div>
  );
}
