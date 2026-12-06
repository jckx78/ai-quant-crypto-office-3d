"use client";

import { useMemo, useState } from "react";
import { BarChart2, PlayCircle, ShieldAlert, ShieldCheck } from "lucide-react";
import type { SignalRecord } from "@/types/trading";

interface SignalsPanelProps {
  signals: SignalRecord[];
  onViewChart: (signal: SignalRecord) => void;
  onOpenPaperTrade: (signalId: number) => void;
}

export function SignalsPanel({ signals, onViewChart, onOpenPaperTrade }: SignalsPanelProps) {
  const [filter, setFilter] = useState<"ALL" | "APPROVED" | "DIRECTIONAL" | "REJECTED" | "WAIT">(
    "DIRECTIONAL"
  );

  const filtered = useMemo(() => {
    return signals.filter((s) => {
      if (filter === "APPROVED") return s.status === "APPROVED";
      if (filter === "DIRECTIONAL") return s.direction === "LONG" || s.direction === "SHORT";
      if (filter === "REJECTED") return s.status === "REJECTED";
      if (filter === "WAIT") return s.direction === "WAIT";
      return true;
    });
  }, [signals, filter]);

  return (
    <section className="space-y-4 rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
            Trading Signals &amp; Risk Assessments
          </h2>
          <p className="text-xs text-slate-400">
            Every signal is audited by Risk Manager (1% max risk, min 1:1.8 R:R), Internal Auditor &amp; Committee
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-lg border border-slate-800 bg-obsidian p-1 text-xs">
          {(
            [
              ["DIRECTIONAL", "LONG / SHORT"],
              ["APPROVED", "Approved"],
              ["REJECTED", "Rejected"],
              ["WAIT", "WAIT"],
              ["ALL", "All"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`rounded px-2.5 py-1 transition ${
                filter === key
                  ? "bg-cyberCyan font-semibold text-obsidian"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-8 text-center text-xs text-slate-400">
          No signals match this filter yet. Run a scan or click &quot;Analyze&quot; on any coin in the scanner.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {filtered.slice(0, 30).map((sig, idx) => {
            const isApproved = sig.status === "APPROVED";
            const isRejected = sig.status === "REJECTED";
            return (
              <div
                key={`${sig.id ?? sig.symbol}-${idx}`}
                className={`flex flex-col justify-between rounded-xl border p-4 ${
                  isApproved
                    ? "border-emerald-500/40 bg-emerald-950/10"
                    : isRejected
                    ? "border-amber-500/35 bg-amber-950/10"
                    : "border-slate-800 bg-obsidian/70"
                }`}
              >
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-base font-bold text-white">{sig.symbol}</span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-mono text-slate-300">
                        {sig.timeframe}
                      </span>
                      <span
                        className={`rounded px-2 py-0.5 text-[11px] font-bold ${
                          sig.direction === "LONG"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : sig.direction === "SHORT"
                            ? "bg-rose-500/20 text-rose-300"
                            : "bg-slate-700 text-slate-300"
                        }`}
                      >
                        {sig.direction}
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5 text-xs">
                      {isApproved ? (
                        <span className="inline-flex items-center gap-1 font-semibold text-emerald-300">
                          <ShieldCheck className="h-4 w-4" /> APPROVED
                        </span>
                      ) : isRejected ? (
                        <span className="inline-flex items-center gap-1 font-semibold text-amber-300">
                          <ShieldAlert className="h-4 w-4" /> REJECTED
                        </span>
                      ) : (
                        <span className="font-semibold text-slate-400">WAIT</span>
                      )}
                    </div>
                  </div>

                  {sig.entry_price && sig.stop_loss && (
                    <div className="grid grid-cols-3 gap-2 rounded-lg border border-slate-800 bg-obsidian/80 p-2.5 font-mono text-[11px] sm:grid-cols-6">
                      <div>
                        <div className="text-[10px] text-slate-500">ENTRY</div>
                        <div className="text-cyan-300">${sig.entry_price.toLocaleString()}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">STOP LOSS</div>
                        <div className="text-rose-400">${sig.stop_loss.toLocaleString()}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">TP1</div>
                        <div className="text-emerald-400">${sig.tp1?.toLocaleString() ?? "—"}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">TP2</div>
                        <div className="text-emerald-300">${sig.tp2?.toLocaleString() ?? "—"}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">TP3</div>
                        <div className="text-emerald-200">${sig.tp3?.toLocaleString() ?? "—"}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">R:R / CONF</div>
                        <div className="text-white">
                          1:{sig.risk_reward_ratio ?? "—"} / {sig.confidence_score.toFixed(0)}%
                        </div>
                      </div>
                    </div>
                  )}

                  <p className="text-xs leading-relaxed text-slate-300">
                    {sig.technical_explanation}
                  </p>
                  <p className="text-[11px] text-slate-400">{sig.risk_assessment}</p>

                  {sig.rejection_reason && (
                    <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-300">
                      Rejection Reason: {sig.rejection_reason}
                    </div>
                  )}
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-2.5 text-[11px]">
                  <span className="text-slate-500">
                    {new Date(sig.created_at).toLocaleString()}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onViewChart(sig)}
                      className="inline-flex items-center gap-1 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-cyan-300 hover:bg-cyan-500/20"
                    >
                      <BarChart2 className="h-3.5 w-3.5" />
                      Show on Chart
                    </button>
                    {isApproved && sig.id && (
                      <button
                        type="button"
                        onClick={() => onOpenPaperTrade(sig.id!)}
                        className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 font-semibold text-emerald-300 hover:bg-emerald-500/25"
                      >
                        <PlayCircle className="h-3.5 w-3.5" />
                        Paper Trade
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
