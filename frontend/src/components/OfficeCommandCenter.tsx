"use client";

import { useEffect, useState } from "react";
import { Box, Grid2X2, RotateCcw, X } from "lucide-react";
import { Office2DFallback } from "@/components/Office2DFallback";
import { Office3D } from "@/components/Office3D";
import type { EligiblePair } from "@/types/market";
import type { AgentLiveState, AgentResult, ScannerStatusResponse } from "@/types/trading";

interface OfficeCommandCenterProps {
  agents: AgentLiveState[];
  agentHistory: AgentResult[];
  scannerStatus: ScannerStatusResponse | null;
  topPairs: EligiblePair[];
}

function detectWebGL(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl"))
    );
  } catch {
    return false;
  }
}

export function OfficeCommandCenter({
  agents,
  agentHistory,
  scannerStatus,
  topPairs,
}: OfficeCommandCenterProps) {
  const [webglSupported, setWebglSupported] = useState<boolean>(true);
  const [viewMode, setViewMode] = useState<"3d" | "2d">("3d");
  const [cameraPreset, setCameraPreset] = useState<"overview" | "core" | "front">("overview");
  const [selectedAgent, setSelectedAgent] = useState<AgentLiveState | null>(null);

  useEffect(() => {
    const ok = detectWebGL();
    setWebglSupported(ok);
    if (!ok) setViewMode("2d");
  }, []);

  // Keep selectedAgent synchronized with live updates
  const activeAgent = selectedAgent
    ? agents.find((a) => a.agent_id === selectedAgent.agent_id) ?? selectedAgent
    : null;

  const activeHistory = activeAgent
    ? agentHistory.filter((h) => h.agent_id === activeAgent.agent_id).slice(0, 8)
    : [];

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
            Interactive 3D AI Quant Command Office
          </h2>
          <p className="text-xs text-slate-400">
            10 Autonomous Deterministic Agents • Click any station to inspect live computations
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {viewMode === "3d" && (
            <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-obsidian p-1">
              {(["overview", "core", "front"] as const).map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setCameraPreset(preset)}
                  className={`rounded px-2.5 py-1 capitalize transition ${
                    cameraPreset === preset
                      ? "bg-cyan-500/20 text-cyan-300"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  {preset}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setCameraPreset((p) => (p === "overview" ? "front" : "overview"))}
                title="Reset Camera"
                className="rounded px-2 py-1 text-slate-400 hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-obsidian p-1">
            <button
              type="button"
              disabled={!webglSupported}
              onClick={() => setViewMode("3d")}
              className={`flex items-center gap-1.5 rounded px-2.5 py-1 transition ${
                viewMode === "3d"
                  ? "bg-cyberCyan text-obsidian font-semibold"
                  : "text-slate-400 hover:text-white disabled:opacity-40"
              }`}
            >
              <Box className="h-3.5 w-3.5" />
              3D Office
            </button>
            <button
              type="button"
              onClick={() => setViewMode("2d")}
              className={`flex items-center gap-1.5 rounded px-2.5 py-1 transition ${
                viewMode === "2d"
                  ? "bg-cyberCyan text-obsidian font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <Grid2X2 className="h-3.5 w-3.5" />
              2D Fallback
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className={activeAgent ? "lg:col-span-8" : "lg:col-span-12"}>
          {viewMode === "3d" && webglSupported ? (
            <Office3D
              agents={agents}
              scannerStatus={scannerStatus}
              topPairs={topPairs}
              selectedAgentId={activeAgent?.agent_id ?? null}
              onSelectAgent={(a) => setSelectedAgent(a)}
              cameraPreset={cameraPreset}
            />
          ) : (
            <Office2DFallback
              agents={agents}
              scannerStatus={scannerStatus}
              selectedAgentId={activeAgent?.agent_id ?? null}
              onSelectAgent={(a) => setSelectedAgent(a)}
            />
          )}
        </div>

        {activeAgent && (
          <aside className="flex flex-col justify-between rounded-2xl border border-cyan-500/35 bg-navyPanel/90 p-4 lg:col-span-4">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <div className="text-[11px] font-bold tracking-wider text-cyberCyan">
                    {activeAgent.agent_id} • {activeAgent.status}
                  </div>
                  <h3 className="text-base font-bold text-white">{activeAgent.agent_name}</h3>
                  <p className="text-xs text-slate-400">{activeAgent.role}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedAgent(null)}
                  className="rounded-lg border border-slate-700 p-1 text-slate-400 hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3 text-xs">
                <div className="text-slate-400">Current Target / Task</div>
                <div className="mt-1 font-semibold text-white">
                  {activeAgent.current_symbol ?? "STANDBY"} — {activeAgent.latest_result ?? "IDLE"}
                </div>
                <div className="mt-1 text-slate-300">{activeAgent.current_task}</div>
                {activeAgent.rejection_reason && (
                  <div className="mt-2 rounded border border-rose-500/40 bg-rose-500/10 p-2 text-rose-300">
                    Rejection: {activeAgent.rejection_reason}
                  </div>
                )}
              </div>

              {Object.keys(activeAgent.latest_metrics || {}).length > 0 && (
                <div className="rounded-xl border border-slate-800 bg-obsidian/80 p-3">
                  <div className="mb-2 text-[11px] font-semibold uppercase text-slate-400">
                    Latest Quantitative Metrics
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    {Object.entries(activeAgent.latest_metrics).map(([k, v]) => (
                      <div key={k} className="rounded bg-slate-900/80 px-2 py-1">
                        <div className="text-[10px] text-slate-400">{k}</div>
                        <div className="truncate font-mono text-cyan-300">
                          {v === null || v === undefined ? "—" : String(v)}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <div className="mb-1.5 text-[11px] font-semibold uppercase text-slate-400">
                  Recent Agent History
                </div>
                <div className="max-h-40 space-y-1.5 overflow-y-auto pr-1 text-xs">
                  {activeHistory.length === 0 ? (
                    <div className="text-slate-500">No completed evaluations yet.</div>
                  ) : (
                    activeHistory.map((item, idx) => (
                      <div
                        key={`${item.symbol}-${item.timestamp}-${idx}`}
                        className="rounded-lg border border-slate-800/80 bg-obsidian/70 px-2.5 py-1.5"
                      >
                        <div className="flex items-center justify-between font-semibold">
                          <span className="text-white">{item.symbol}</span>
                          <span className="text-cyan-300">{item.decision}</span>
                        </div>
                        <div className="truncate text-[11px] text-slate-400">
                          {item.task_summary}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </aside>
        )}
      </div>
    </section>
  );
}
