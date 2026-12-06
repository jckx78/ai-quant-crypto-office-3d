"use client";

import { useMemo, useState } from "react";
import { BarChart2, Cpu, Search } from "lucide-react";
import type { EligiblePair } from "@/types/market";
import type { ScannerRow } from "@/types/trading";

interface ScannerPanelProps {
  pairs: EligiblePair[];
  scannerRows: ScannerRow[];
  selectedSymbol: string;
  analyzingSymbol: string | null;
  onSelectChart: (symbol: string) => void;
  onAnalyzeSymbol: (symbol: string) => void;
}

export function ScannerPanel({
  pairs,
  scannerRows,
  selectedSymbol,
  analyzingSymbol,
  onSelectChart,
  onAnalyzeSymbol,
}: ScannerPanelProps) {
  const [search, setSearch] = useState("");
  const [trendFilter, setTrendFilter] = useState<string>("ALL");
  const [dirFilter, setDirFilter] = useState<string>("ALL");

  const rowMap = useMemo(() => {
    const m = new Map<string, ScannerRow>();
    for (const r of scannerRows) m.set(r.symbol, r);
    return m;
  }, [scannerRows]);

  const merged = useMemo(() => {
    const q = search.trim().toUpperCase();
    return pairs
      .map((p) => ({
        pair: p,
        scan: rowMap.get(p.symbol) ?? null,
      }))
      .filter(({ pair, scan }) => {
        if (q && !pair.symbol.includes(q) && !pair.base_asset.toUpperCase().includes(q)) {
          return false;
        }
        if (trendFilter !== "ALL" && scan?.trend !== trendFilter) return false;
        if (dirFilter !== "ALL" && scan?.signal_direction !== dirFilter) return false;
        return true;
      });
  }, [pairs, rowMap, search, trendFilter, dirFilter]);

  return (
    <section className="rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
            Market Scanner (Top 100 Eligible Binance Pairs)
          </h2>
          <p className="text-xs text-slate-400">
            Live Binance prices overlaid with EMA/ADX trend, RSI, and 10-agent signal status
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search pair..."
              className="w-40 rounded-lg border border-slate-700 bg-obsidian py-1.5 pl-8 pr-2.5 text-xs text-white focus:border-cyberCyan focus:outline-none"
            />
          </div>

          <select
            value={trendFilter}
            onChange={(e) => setTrendFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-slate-200 focus:border-cyberCyan focus:outline-none"
          >
            <option value="ALL">All Trends</option>
            <option value="BULLISH">BULLISH</option>
            <option value="BEARISH">BEARISH</option>
            <option value="SIDEWAYS">SIDEWAYS</option>
          </select>

          <select
            value={dirFilter}
            onChange={(e) => setDirFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-slate-200 focus:border-cyberCyan focus:outline-none"
          >
            <option value="ALL">All Signals</option>
            <option value="LONG">LONG</option>
            <option value="SHORT">SHORT</option>
            <option value="WAIT">WAIT</option>
          </select>
        </div>
      </div>

      <div className="max-h-[520px] overflow-auto rounded-xl border border-slate-800">
        <table className="w-full min-w-[760px] text-left text-xs">
          <thead className="sticky top-0 bg-[#080d1f] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="px-3 py-2.5">#</th>
              <th className="px-3 py-2.5">Pair</th>
              <th className="px-3 py-2.5 text-right">Price</th>
              <th className="px-3 py-2.5 text-right">24h %</th>
              <th className="px-3 py-2.5 text-right">24h Vol</th>
              <th className="px-3 py-2.5">Trend</th>
              <th className="px-3 py-2.5 text-right">RSI</th>
              <th className="px-3 py-2.5 text-right">ADX</th>
              <th className="px-3 py-2.5">Signal</th>
              <th className="px-3 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {merged.map(({ pair, scan }) => {
              const pos = pair.price_change_pct_24h >= 0;
              const isSelected = pair.symbol === selectedSymbol;
              return (
                <tr
                  key={pair.symbol}
                  className={`transition ${
                    isSelected ? "bg-cyan-500/10" : "hover:bg-slate-800/40"
                  }`}
                >
                  <td className="px-3 py-2 text-slate-500">{pair.rank}</td>
                  <td className="px-3 py-2 font-bold text-white">{pair.symbol}</td>
                  <td className="px-3 py-2 text-right font-mono text-slate-200">
                    ${pair.last_price.toLocaleString(undefined, { maximumFractionDigits: 6 })}
                  </td>
                  <td
                    className={`px-3 py-2 text-right font-mono ${
                      pos ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {pos ? "+" : ""}
                    {pair.price_change_pct_24h.toFixed(2)}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-400">
                    ${(pair.quote_volume_24h / 1_000_000).toFixed(1)}M
                  </td>
                  <td className="px-3 py-2">
                    {scan ? (
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                          scan.trend === "BULLISH"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : scan.trend === "BEARISH"
                            ? "bg-rose-500/15 text-rose-300"
                            : "bg-slate-700/60 text-slate-300"
                        }`}
                      >
                        {scan.trend}
                      </span>
                    ) : (
                      <span className="text-slate-500">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-300">
                    {scan ? scan.rsi.toFixed(1) : "—"}
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-300">
                    {scan ? scan.adx.toFixed(1) : "—"}
                  </td>
                  <td className="px-3 py-2">
                    {scan ? (
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                          scan.signal_direction === "LONG" && scan.signal_status === "APPROVED"
                            ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                            : scan.signal_direction === "SHORT" && scan.signal_status === "APPROVED"
                            ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                            : scan.signal_status === "REJECTED"
                            ? "bg-amber-500/15 text-amber-300 border border-amber-500/40"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {scan.signal_direction} ({scan.signal_status})
                      </span>
                    ) : (
                      <span className="text-slate-500">Pending scan</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        type="button"
                        onClick={() => onSelectChart(pair.symbol)}
                        className="inline-flex items-center gap-1 rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-1 text-[11px] text-cyan-300 hover:bg-cyan-500/20"
                      >
                        <BarChart2 className="h-3 w-3" />
                        Chart
                      </button>
                      <button
                        type="button"
                        disabled={analyzingSymbol === pair.symbol}
                        onClick={() => onAnalyzeSymbol(pair.symbol)}
                        className="inline-flex items-center gap-1 rounded border border-purple-500/30 bg-purple-500/10 px-2 py-1 text-[11px] text-purple-300 hover:bg-purple-500/20 disabled:opacity-50"
                      >
                        <Cpu className="h-3 w-3" />
                        {analyzingSymbol === pair.symbol ? "..." : "Analyze"}
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
