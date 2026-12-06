"use client";

import { XCircle } from "lucide-react";
import type { JournalSummary, PaperTradeRecord } from "@/types/trading";

interface JournalPanelProps {
  journal: JournalSummary | null;
  trades: PaperTradeRecord[];
  onCloseTrade: (tradeId: number) => void;
}

export function JournalPanel({ journal, trades, onCloseTrade }: JournalPanelProps) {
  return (
    <section className="space-y-4 rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-4">
      <div>
        <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
          Trading Journal &amp; Paper Trading Engine
        </h2>
        <p className="text-xs text-slate-400">
          Simulated execution with configurable fees, slippage, partial TPs (40%/35%/25%), and breakeven SL move
        </p>
      </div>

      {journal && (
        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 lg:grid-cols-6">
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Simulated Equity</div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              ${journal.account_equity_usdt.toLocaleString()}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Win Rate</div>
            <div className="mt-1 font-mono text-base font-bold text-cyberCyan">
              {journal.win_rate_pct.toFixed(1)}%
            </div>
            <div className="text-[10px] text-slate-500">
              {journal.winning_trades}W / {journal.losing_trades}L
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Profit Factor</div>
            <div className="mt-1 font-mono text-base font-bold text-purple-300">
              {journal.profit_factor.toFixed(2)}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Max Drawdown</div>
            <div className="mt-1 font-mono text-base font-bold text-amber-300">
              {journal.max_drawdown_pct.toFixed(2)}%
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Realized / Unrealized</div>
            <div className="mt-1 font-mono text-xs text-slate-200">
              ${journal.total_realized_pnl_usdt.toFixed(2)} / $
              {journal.total_unrealized_pnl_usdt.toFixed(2)}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
            <div className="text-slate-400">Total Simulated P&amp;L</div>
            <div
              className={`mt-1 font-mono text-base font-bold ${
                journal.total_simulated_pnl_usdt >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {journal.total_simulated_pnl_usdt >= 0 ? "+" : ""}$
              {journal.total_simulated_pnl_usdt.toFixed(2)}
            </div>
          </div>
        </div>
      )}

      <div className="max-h-[440px] overflow-auto rounded-xl border border-slate-800">
        <table className="w-full min-w-[880px] text-left text-xs">
          <thead className="sticky top-0 bg-[#080d1f] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="px-3 py-2.5">Symbol</th>
              <th className="px-3 py-2.5">Side</th>
              <th className="px-3 py-2.5">Status</th>
              <th className="px-3 py-2.5 text-right">Eff. Entry</th>
              <th className="px-3 py-2.5 text-right">Current / Exit</th>
              <th className="px-3 py-2.5 text-right">Active SL</th>
              <th className="px-3 py-2.5 text-center">TP Hits</th>
              <th className="px-3 py-2.5 text-right">Size ($)</th>
              <th className="px-3 py-2.5 text-right">Fees</th>
              <th className="px-3 py-2.5 text-right">Total P&amp;L</th>
              <th className="px-3 py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {trades.length === 0 ? (
              <tr>
                <td colSpan={11} className="px-4 py-10 text-center text-slate-500">
                  No paper trades recorded yet. Approved signals will execute automatically when Auto Paper Trade is enabled.
                </td>
              </tr>
            ) : (
              trades.map((t) => {
                const netPnl = t.realized_pnl_usdt + t.unrealized_pnl_usdt;
                const isClosed = t.status === "CLOSED";
                return (
                  <tr key={t.id} className="hover:bg-slate-800/30">
                    <td className="px-3 py-2 font-bold text-white">
                      {t.symbol}{" "}
                      <span className="text-[10px] font-normal text-slate-400">{t.timeframe}</span>
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                          t.direction === "LONG"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : "bg-rose-500/20 text-rose-300"
                        }`}
                      >
                        {t.direction}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-cyan-300">
                      {t.status}
                      {t.close_reason ? ` (${t.close_reason})` : ""}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      ${t.effective_entry_price.toLocaleString()}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      ${(t.exit_price ?? t.last_price).toLocaleString()}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-rose-300">
                      ${t.current_sl.toLocaleString()}
                    </td>
                    <td className="px-3 py-2 text-center font-mono text-[10px]">
                      <span className={t.tp1_hit ? "text-emerald-400 font-bold" : "text-slate-600"}>
                        1
                      </span>{" "}
                      /{" "}
                      <span className={t.tp2_hit ? "text-emerald-400 font-bold" : "text-slate-600"}>
                        2
                      </span>{" "}
                      /{" "}
                      <span className={t.tp3_hit ? "text-emerald-400 font-bold" : "text-slate-600"}>
                        3
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      ${t.position_size_usdt.toLocaleString()}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-slate-400">
                      ${t.fees_paid_usdt.toFixed(2)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right font-mono font-bold ${
                        netPnl >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {netPnl >= 0 ? "+" : ""}${netPnl.toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right">
                      {!isClosed && t.id && (
                        <button
                          type="button"
                          onClick={() => onCloseTrade(t.id!)}
                          className="inline-flex items-center gap-1 rounded border border-rose-500/40 bg-rose-500/10 px-2 py-1 text-[11px] text-rose-300 hover:bg-rose-500/20"
                        >
                          <XCircle className="h-3 w-3" />
                          Close
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
