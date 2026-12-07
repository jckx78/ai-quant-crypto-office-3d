import type { ConnectionStatus, KlineResponse, Timeframe, UniverseResponse } from "@/types/market";
import type {
  AgentLiveState,
  AgentResult,
  IndicatorSnapshot,
  JournalSummary,
  PaperTradeRecord,
  ScannerRow,
  ScannerStatusResponse,
  SignalRecord,
  SystemSettingsModel,
} from "@/types/trading";

function resolveApiBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL.replace(/\/$/, "");
  }
  if (typeof window !== "undefined") {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
}

function resolveWsBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_WS_BASE_URL) {
    return process.env.NEXT_PUBLIC_WS_BASE_URL.replace(/\/$/, "");
  }
  const api = resolveApiBaseUrl();
  return api.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
}

export const API_BASE_URL = resolveApiBaseUrl();

export const WS_BASE_URL = resolveWsBaseUrl();

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      cache: "no-store",
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Network error";
    throw new Error(`Cannot reach backend (${API_BASE_URL}): ${msg}`);
  }
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  return (await res.json()) as T;
}

// Market & Health
export const getConnectionStatus = (verifyPing = false) =>
  fetchJson<ConnectionStatus>(`/api/connection-status?verify_ping=${verifyPing}`);

export const getTopUniverse = (refresh = false) =>
  fetchJson<UniverseResponse>(`/api/market/universe?refresh=${refresh}`);

export const getKlines = (symbol: string, timeframe: Timeframe = "1h", limit = 250) =>
  fetchJson<KlineResponse>(
    `/api/market/klines/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=${limit}`
  );

export const getIndicators = (symbol: string, timeframe: Timeframe = "1h", limit = 250) =>
  fetchJson<IndicatorSnapshot>(
    `/api/market/indicators/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=${limit}`
  );

// Scanner & Automation Controls
export const getScannerStatus = () => fetchJson<ScannerStatusResponse>("/api/scanner/status");
export const getScannerResults = () => fetchJson<ScannerRow[]>("/api/scanner/results");
export const startScanner = () =>
  fetchJson<ScannerStatusResponse>("/api/scanner/start", { method: "POST" });
export const stopScanner = () =>
  fetchJson<ScannerStatusResponse>("/api/scanner/stop", { method: "POST" });
export const pauseScanner = () =>
  fetchJson<ScannerStatusResponse>("/api/scanner/pause", { method: "POST" });
export const resumeScanner = () =>
  fetchJson<ScannerStatusResponse>("/api/scanner/resume", { method: "POST" });
export const triggerScanNow = (limit?: number) =>
  fetchJson<{ status: string }>(
    `/api/scanner/scan-now${limit ? `?limit=${limit}` : ""}`,
    { method: "POST" }
  );

// Signals & On-Demand 10-Agent Pipeline
export const listSignals = (limit = 120) =>
  fetchJson<SignalRecord[]>(`/api/signals?limit=${limit}`);
export const analyzeSymbol = (symbol: string, timeframe?: Timeframe) =>
  fetchJson<SignalRecord>(
    `/api/signals/analyze/${encodeURIComponent(symbol)}${timeframe ? `?timeframe=${timeframe}` : ""}`,
    { method: "POST" }
  );

// AI Agents
export const getLiveAgents = () => fetchJson<AgentLiveState[]>("/api/agents/live");
export const getAgentHistory = (limit = 100) =>
  fetchJson<AgentResult[]>(`/api/agents/history?limit=${limit}`);

// Paper Trading & Journal
export const listPaperTrades = (limit = 100) =>
  fetchJson<PaperTradeRecord[]>(`/api/paper-trades?limit=${limit}`);
export const getJournalSummary = () =>
  fetchJson<JournalSummary>("/api/paper-trades/journal");
export const openPaperTrade = (signalId: number) =>
  fetchJson<PaperTradeRecord>(`/api/paper-trades/open/${signalId}`, { method: "POST" });
export const closePaperTrade = (tradeId: number) =>
  fetchJson<PaperTradeRecord>(`/api/paper-trades/close/${tradeId}`, { method: "POST" });

// System Settings
export const getSystemSettings = () => fetchJson<SystemSettingsModel>("/api/settings");
export const updateSystemSettings = (settings: SystemSettingsModel) =>
  fetchJson<SystemSettingsModel>("/api/settings", {
    method: "PUT",
    body: JSON.stringify(settings),
  });
