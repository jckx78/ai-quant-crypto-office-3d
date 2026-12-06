"use client";

import { Cpu } from "lucide-react";
import type { AgentLiveState, AgentStatus, ScannerStatusResponse } from "@/types/trading";

interface Office2DFallbackProps {
  agents: AgentLiveState[];
  scannerStatus: ScannerStatusResponse | null;
  selectedAgentId: string | null;
  onSelectAgent: (agent: AgentLiveState) => void;
}

function statusStyles(status: AgentStatus): string {
  switch (status) {
    case "ANALYZING":
      return "border-cyan-400/70 bg-cyan-500/15 text-cyan-200 shadow-[0_0_16px_rgba(0,240,255,0.2)]";
    case "APPROVED":
      return "border-emerald-400/70 bg-emerald-500/15 text-emerald-200";
    case "COMPLETED":
      return "border-blue-400/70 bg-blue-500/15 text-blue-200";
    case "REJECTED":
      return "border-rose-400/70 bg-rose-500/15 text-rose-200";
    case "ERROR":
      return "border-amber-400/70 bg-amber-500/15 text-amber-200";
    default:
      return "border-indigo-500/35 bg-indigo-950/20 text-slate-300";
  }
}

export function Office2DFallback({
  agents,
  scannerStatus,
  selectedAgentId,
  onSelectAgent,
}: Office2DFallbackProps) {
  return (
    <div className="rounded-2xl border border-cyan-500/30 bg-[#050918] p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-500/25 bg-navyPanel/80 px-4 py-3">
        <div className="flex items-center gap-2.5">
          <Cpu className="h-5 w-5 text-cyberCyan" />
          <div>
            <div className="text-xs font-bold tracking-widest text-cyberCyan">
              2D TACTICAL COMMAND FLOOR • {scannerStatus?.state ?? "STANDBY"}
            </div>
            <div className="text-[11px] text-slate-400">
              Click any AI agent station to inspect task execution, metrics, and decisions
            </div>
          </div>
        </div>
        <div className="text-xs font-mono text-slate-300">
          Scanned: {scannerStatus?.total_coins_scanned ?? 0} | Approved:{" "}
          {scannerStatus?.approved_signals ?? 0}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {agents.map((agent) => {
          const selected = agent.agent_id === selectedAgentId;
          return (
            <button
              key={agent.agent_id}
              type="button"
              onClick={() => onSelectAgent(agent)}
              className={`flex flex-col rounded-xl border p-3.5 text-left transition ${statusStyles(
                agent.status
              )} ${selected ? "ring-2 ring-white" : "hover:brightness-110"}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-bold tracking-wider opacity-80">
                  {agent.agent_id.replace("_", " ")}
                </span>
                <span className="rounded bg-black/30 px-1.5 py-0.5 text-[10px] font-bold">
                  {agent.status}
                </span>
              </div>
              <div className="mt-1 text-sm font-bold text-white">{agent.agent_name}</div>
              <div className="text-[11px] text-slate-400">{agent.role}</div>
              <div className="mt-2 truncate text-xs font-medium text-cyan-300">
                {agent.current_symbol ?? "STANDBY"}
              </div>
              <div className="mt-1 line-clamp-2 text-[11px] text-slate-300">
                {agent.current_task}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
