"use client";

import type { AgentLiveState, AgentResult, AgentStatus } from "@/types/trading";

interface AgentMonitorPanelProps {
  agents: AgentLiveState[];
  history: AgentResult[];
}

function statusBadge(status: AgentStatus): string {
  switch (status) {
    case "ANALYZING":
      return "border-cyan-400/50 bg-cyan-500/15 text-cyan-300";
    case "APPROVED":
      return "border-emerald-400/50 bg-emerald-500/15 text-emerald-300";
    case "COMPLETED":
      return "border-blue-400/50 bg-blue-500/15 text-blue-300";
    case "REJECTED":
      return "border-rose-400/50 bg-rose-500/15 text-rose-300";
    case "ERROR":
      return "border-amber-400/50 bg-amber-500/15 text-amber-300";
    default:
      return "border-slate-700 bg-slate-800/70 text-slate-300";
  }
}

export function AgentMonitorPanel({ agents, history }: AgentMonitorPanelProps) {
  return (
    <section className="space-y-5 rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-4">
      <div>
        <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
          AI Agent Monitor (10 Quantitative Modules)
        </h2>
        <p className="text-xs text-slate-400">
          Real-time computational states, current tasks, and audit/rejection logs
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {agents.map((a) => (
          <div
            key={a.agent_id}
            className="flex flex-col justify-between rounded-xl border border-slate-800 bg-obsidian/80 p-3.5"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-bold text-slate-500">{a.agent_id}</span>
                <span
                  className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${statusBadge(
                    a.status
                  )}`}
                >
                  {a.status}
                </span>
              </div>
              <div className="mt-1 text-sm font-bold text-white">{a.agent_name}</div>
              <div className="text-[11px] text-slate-400">{a.role}</div>
              <div className="mt-2 text-xs font-medium text-cyan-300">
                {a.current_symbol ?? "STANDBY"} {a.latest_result ? `• ${a.latest_result}` : ""}
              </div>
              <p className="mt-1 text-[11px] text-slate-300">{a.current_task}</p>
            </div>

            {a.rejection_reason && (
              <div className="mt-2 rounded border border-rose-500/35 bg-rose-500/10 p-1.5 text-[10px] text-rose-300">
                {a.rejection_reason}
              </div>
            )}
          </div>
        ))}
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Analysis History &amp; Rejection Log
        </h3>
        <div className="max-h-72 overflow-auto rounded-xl border border-slate-800">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="sticky top-0 bg-[#080d1f] text-[11px] uppercase text-slate-400">
              <tr>
                <th className="px-3 py-2">Agent</th>
                <th className="px-3 py-2">Symbol</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Decision</th>
                <th className="px-3 py-2">Summary / Rejection</th>
                <th className="px-3 py-2 text-right">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {history.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No agent evaluations recorded yet.
                  </td>
                </tr>
              ) : (
                history.slice(0, 60).map((h, i) => (
                  <tr key={`${h.agent_id}-${h.symbol}-${i}`} className="hover:bg-slate-800/30">
                    <td className="px-3 py-2 font-semibold text-white">{h.agent_name}</td>
                    <td className="px-3 py-2 font-mono text-cyan-300">{h.symbol}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${statusBadge(
                          h.status
                        )}`}
                      >
                        {h.status}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-mono text-slate-200">{h.decision}</td>
                    <td className="px-3 py-2 text-slate-300">
                      {h.rejection_reason ? (
                        <span className="text-rose-300">{h.rejection_reason}</span>
                      ) : (
                        h.task_summary
                      )}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-[11px] text-slate-500">
                      {new Date(h.timestamp).toLocaleTimeString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
