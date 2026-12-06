"use client";

import { Activity, AlertTriangle, Wifi, WifiOff } from "lucide-react";
import type { ConnectionStatus, MarketDataStatus } from "@/types/market";

interface ConnectionBadgeProps {
  status: ConnectionStatus | null;
  loading?: boolean;
  onRefreshPing?: () => void;
}

function badgeColor(state: MarketDataStatus | undefined): string {
  switch (state) {
    case "CONNECTED":
      return "border-emerald-500/40 bg-emerald-500/10 text-emerald-300";
    case "DELAYED":
    case "CONNECTING":
      return "border-amber-500/40 bg-amber-500/10 text-amber-300";
    default:
      return "border-rose-500/40 bg-rose-500/10 text-rose-300";
  }
}

export function ConnectionBadge({ status, loading, onRefreshPing }: ConnectionBadgeProps) {
  const restState = status?.rest_status;
  const wsState = status?.ws_status;
  const isHealthy = restState === "CONNECTED" && wsState === "CONNECTED" && !status?.data_delayed;

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <div
        className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 ${badgeColor(
          isHealthy ? "CONNECTED" : restState === "UNAVAILABLE" ? "UNAVAILABLE" : "DELAYED"
        )}`}
      >
        {isHealthy ? (
          <Wifi className="h-3.5 w-3.5 text-emerald-400" />
        ) : restState === "UNAVAILABLE" ? (
          <WifiOff className="h-3.5 w-3.5 text-rose-400" />
        ) : (
          <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
        )}
        <span className="font-semibold tracking-wide">
          BINANCE REST: {restState ?? "OFFLINE"} | WS: {wsState ?? "OFFLINE"}
        </span>
        {status?.latency_ms != null && (
          <span className="text-slate-300">({status.latency_ms} ms)</span>
        )}
      </div>

      {status && (
        <div className="flex items-center gap-2 rounded-lg border border-cyan-500/20 bg-navyPanel/80 px-3 py-1.5 text-slate-300">
          <Activity className="h-3.5 w-3.5 text-cyberCyan" />
          <span>
            Weight: {status.used_weight_1m}/{status.rate_limit_1m}
          </span>
          <span className="text-slate-500">|</span>
          <span>Live WS Tickers: {status.live_ticker_count}</span>
        </div>
      )}

      {onRefreshPing && (
        <button
          type="button"
          onClick={onRefreshPing}
          disabled={loading}
          className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1.5 font-medium text-cyan-300 transition hover:bg-cyan-500/20 disabled:opacity-50"
        >
          {loading ? "Checking..." : "Ping Binance"}
        </button>
      )}
    </div>
  );
}
