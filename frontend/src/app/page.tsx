"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Cpu,
  Pause,
  Play,
  Radar,
  RefreshCw,
  RotateCw,
  Settings,
  Square,
  Zap,
} from "lucide-react";
import { AgentMonitorPanel } from "@/components/AgentMonitorPanel";
import { CandlestickViewer } from "@/components/CandlestickViewer";
import { ConnectionBadge } from "@/components/ConnectionBadge";
import { JournalPanel } from "@/components/JournalPanel";
import { OfficeCommandCenter } from "@/components/OfficeCommandCenter";
import { ScannerPanel } from "@/components/ScannerPanel";
import { SettingsPanel } from "@/components/SettingsPanel";
import { SignalsPanel } from "@/components/SignalsPanel";
import {
  analyzeSymbol,
  closePaperTrade,
  getAgentHistory,
  getConnectionStatus,
  getIndicators,
  getJournalSummary,
  getKlines,
  getLiveAgents,
  getScannerResults,
  getScannerStatus,
  getSystemSettings,
  getTopUniverse,
  listPaperTrades,
  listSignals,
  openPaperTrade,
  pauseScanner,
  resumeScanner,
  startScanner,
  stopScanner,
  triggerScanNow,
  updateSystemSettings,
  WS_BASE_URL,
} from "@/lib/api";
import type {
  ConnectionStatus,
  KlineResponse,
  MarketTickUpdate,
  Timeframe,
  UniverseResponse,
} from "@/types/market";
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

type TabId =
  | "office"
  | "scanner"
  | "signals"
  | "chart"
  | "agents"
  | "journal"
  | "settings";

const TIMEFRAMES: Timeframe[] = ["5m", "15m", "1h", "4h", "1d"];

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<TabId>("office");

  const [connStatus, setConnStatus] = useState<ConnectionStatus | null>(null);
  const [universe, setUniverse] = useState<UniverseResponse | null>(null);
  const [scannerStatus, setScannerStatus] = useState<ScannerStatusResponse | null>(null);
  const [scannerRows, setScannerRows] = useState<ScannerRow[]>([]);
  const [signals, setSignals] = useState<SignalRecord[]>([]);
  const [agents, setAgents] = useState<AgentLiveState[]>([]);
  const [agentHistory, setAgentHistory] = useState<AgentResult[]>([]);
  const [paperTrades, setPaperTrades] = useState<PaperTradeRecord[]>([]);
  const [journal, setJournal] = useState<JournalSummary | null>(null);
  const [settings, setSettings] = useState<SystemSettingsModel | null>(null);

  const [selectedSymbol, setSelectedSymbol] = useState<string>("BTCUSDT");
  const [timeframe, setTimeframe] = useState<Timeframe>("1h");
  const [klines, setKlines] = useState<KlineResponse | null>(null);
  const [indicators, setIndicators] = useState<IndicatorSnapshot | null>(null);
  const [chartSignal, setChartSignal] = useState<SignalRecord | null>(null);
  const [showEmas, setShowEmas] = useState<boolean>(true);

  const [loadingChart, setLoadingChart] = useState<boolean>(true);
  const [chartError, setChartError] = useState<string | null>(null);
  const [pinging, setPinging] = useState<boolean>(false);
  const [analyzingSymbol, setAnalyzingSymbol] = useState<string | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);

  const loadAllPlatformData = useCallback(async () => {
    const results = await Promise.allSettled([
      getConnectionStatus(false),
      getTopUniverse(false),
      getScannerStatus(),
      getScannerResults(),
      listSignals(120),
      getLiveAgents(),
      getAgentHistory(100),
      listPaperTrades(100),
      getJournalSummary(),
      getSystemSettings(),
    ]);

    const [
      conn,
      univ,
      scanSt,
      scanRes,
      sigs,
      liveAg,
      agHist,
      trades,
      jrn,
      cfg,
    ] = results;

    if (conn.status === "fulfilled") setConnStatus(conn.value);
    if (univ.status === "fulfilled") setUniverse(univ.value);
    if (scanSt.status === "fulfilled") setScannerStatus(scanSt.value);
    if (scanRes.status === "fulfilled") setScannerRows(scanRes.value);
    if (sigs.status === "fulfilled") setSignals(sigs.value);
    if (liveAg.status === "fulfilled") setAgents(liveAg.value);
    if (agHist.status === "fulfilled") setAgentHistory(agHist.value);
    if (trades.status === "fulfilled") setPaperTrades(trades.value);
    if (jrn.status === "fulfilled") setJournal(jrn.value);
    if (cfg.status === "fulfilled") setSettings(cfg.value);

    const firstErr = results.find((r) => r.status === "rejected");
    if (firstErr && firstErr.status === "rejected") {
      setBannerError(
        firstErr.reason instanceof Error
          ? firstErr.reason.message
          : "Failed to sync with backend API"
      );
    } else {
      setBannerError(null);
    }
  }, []);

  const loadChartData = useCallback(async (symbol: string, tf: Timeframe) => {
    setLoadingChart(true);
    setChartError(null);
    try {
      const [kl, ind] = await Promise.all([
        getKlines(symbol, tf, 250),
        getIndicators(symbol, tf, 250),
      ]);
      setKlines(kl);
      setIndicators(ind);
    } catch (err) {
      setChartError(err instanceof Error ? err.message : "Failed to load chart data");
    } finally {
      setLoadingChart(false);
    }
  }, []);

  useEffect(() => {
    void loadAllPlatformData();
  }, [loadAllPlatformData]);

  // Auto-retry while cloud backend wakes up from sleep (every 6 seconds until connected)
  useEffect(() => {
    if (scannerStatus !== null) return;
    const timer = setInterval(() => {
      void loadAllPlatformData();
    }, 6000);
    return () => clearInterval(timer);
  }, [scannerStatus, loadAllPlatformData]);

  useEffect(() => {
    void loadChartData(selectedSymbol, timeframe);
  }, [selectedSymbol, timeframe, loadChartData]);

  // Real-time WebSocket synchronization
  useEffect(() => {
    let ws: WebSocket | null = null;
    let cancelled = false;

    const connect = () => {
      if (cancelled) return;
      ws = new WebSocket(`${WS_BASE_URL}/ws/stream`);
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "connection_status" && msg.status) {
            setConnStatus(msg.status as ConnectionStatus);
          } else if (msg.type === "scanner_status" && msg.data) {
            setScannerStatus(msg.data as ScannerStatusResponse);
          } else if (msg.type === "agents_snapshot" && Array.isArray(msg.data)) {
            setAgents(msg.data as AgentLiveState[]);
          } else if (msg.type === "agent_update" && msg.data) {
            const updated = msg.data as AgentLiveState;
            setAgents((prev) =>
              prev.map((a) => (a.agent_id === updated.agent_id ? updated : a))
            );
          } else if (msg.type === "scan_completed") {
            void loadAllPlatformData();
          } else if (msg.type === "paper_trades_updated") {
            void listPaperTrades(100).then(setPaperTrades);
            void getJournalSummary().then(setJournal);
          } else if (msg.type === "market_ticks" && Array.isArray(msg.updates)) {
            const updateMap = new Map<string, MarketTickUpdate>();
            for (const u of msg.updates as MarketTickUpdate[]) {
              updateMap.set(u.symbol, u);
            }
            setUniverse((prev) => {
              if (!prev) return prev;
              return {
                ...prev,
                pairs: prev.pairs.map((p) => {
                  const tick = updateMap.get(p.symbol);
                  if (!tick) return p;
                  return {
                    ...p,
                    last_price: tick.last_price,
                    price_change_pct_24h: tick.price_change_pct_24h,
                    quote_volume_24h: tick.quote_volume_24h,
                    updated_at: tick.updated_at,
                  };
                }),
              };
            });
          }
        } catch {
          // Ignore malformed WS frames
        }
      };
      ws.onclose = () => {
        if (!cancelled) setTimeout(connect, 3000);
      };
    };

    connect();
    return () => {
      cancelled = true;
      ws?.close();
    };
  }, [loadAllPlatformData]);

  const handleScannerControl = async (action: () => Promise<ScannerStatusResponse>) => {
    setBannerError(null);
    try {
      const updated = await action();
      setScannerStatus(updated);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Scanner command failed");
    }
  };

  const handleScanNow = async () => {
    setBannerError(null);
    try {
      const res = await triggerScanNow();
      setScannerStatus(await getScannerStatus());
      if (res.status === "already_scanning") {
        setBannerError("Scan is already running — watch the progress bar below.");
      }
    } catch (err) {
      setBannerError(
        err instanceof Error ? err.message : "Unable to start scan (backend may be waking up)"
      );
    }
  };

  const handleAnalyzeSymbol = async (symbol: string) => {
    setAnalyzingSymbol(symbol);
    setBannerError(null);
    try {
      const sig = await analyzeSymbol(symbol, timeframe);
      setSignals((prev) => [sig, ...prev]);
      setChartSignal(sig);
      setSelectedSymbol(symbol);
      const [liveAg, agHist] = await Promise.all([getLiveAgents(), getAgentHistory(100)]);
      setAgents(liveAg);
      setAgentHistory(agHist);
      setActiveTab("chart");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : `Analysis failed for ${symbol}`);
    } finally {
      setAnalyzingSymbol(null);
    }
  };

  const handleOpenPaperTrade = async (signalId: number) => {
    try {
      await openPaperTrade(signalId);
      const [trades, jrn] = await Promise.all([listPaperTrades(100), getJournalSummary()]);
      setPaperTrades(trades);
      setJournal(jrn);
      setActiveTab("journal");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Unable to open paper trade");
    }
  };

  const handleClosePaperTrade = async (tradeId: number) => {
    try {
      await closePaperTrade(tradeId);
      const [trades, jrn] = await Promise.all([listPaperTrades(100), getJournalSummary()]);
      setPaperTrades(trades);
      setJournal(jrn);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Unable to close paper trade");
    }
  };

  const matchedSignalForChart = useMemo(() => {
    if (chartSignal && chartSignal.symbol === selectedSymbol) return chartSignal;
    return (
      signals.find(
        (s) => s.symbol === selectedSymbol && s.direction !== "WAIT"
      ) ?? null
    );
  }, [chartSignal, signals, selectedSymbol]);

  const activeSignalsCount = useMemo(
    () => signals.filter((s) => s.status === "APPROVED").length,
    [signals]
  );

  return (
    <main className="min-h-screen bg-obsidian px-3 py-4 text-slate-100 md:px-6">
      <div className="mx-auto max-w-[1440px] space-y-4">
        {/* Top Command Center Header */}
        <header className="flex flex-col gap-4 rounded-2xl border border-cyan-500/25 bg-navyPanel/85 p-4 shadow-lg shadow-cyan-950/20 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-cyberCyan shadow-[0_0_12px_#00f0ff]" />
              <h1 className="text-lg font-extrabold tracking-wider text-white md:text-2xl">
                AI QUANT CRYPTO OFFICE <span className="text-cyberCyan">3D</span>
              </h1>
              <span
                className={`rounded-md border px-2 py-0.5 text-[10px] font-bold tracking-wider ${
                  scannerStatus?.state === "SCANNING"
                    ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-300"
                    : scannerStatus?.state === "RUNNING"
                    ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-300"
                    : scannerStatus?.state === "PAUSED"
                    ? "border-amber-400/40 bg-amber-500/15 text-amber-300"
                    : "border-slate-600 bg-slate-800 text-slate-300"
                }`}
              >
                SCANNER: {scannerStatus?.state ?? "LOADING"}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Live Binance Top-100 Quantitative Intelligence • 10 Deterministic Agents • Risk-Controlled Paper Trading
            </p>
          </div>

          <div className="flex flex-col items-start gap-2.5 xl:items-end">
            <ConnectionBadge
              status={connStatus}
              loading={pinging}
              onRefreshPing={async () => {
                setPinging(true);
                try {
                  setConnStatus(await getConnectionStatus(true));
                } finally {
                  setPinging(false);
                }
              }}
            />

            {/* Automation Manual Controls */}
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <button
                type="button"
                onClick={() => void handleScannerControl(startScanner)}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1.5 font-semibold text-emerald-300 hover:bg-emerald-500/25"
              >
                <Play className="h-3.5 w-3.5" /> START
              </button>
              <button
                type="button"
                onClick={() => void handleScannerControl(stopScanner)}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/15 px-2.5 py-1.5 font-semibold text-rose-300 hover:bg-rose-500/25"
              >
                <Square className="h-3.5 w-3.5" /> STOP
              </button>
              <button
                type="button"
                onClick={() => void handleScannerControl(pauseScanner)}
                className="inline-flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/15 px-2.5 py-1.5 font-semibold text-amber-300 hover:bg-amber-500/25"
              >
                <Pause className="h-3.5 w-3.5" /> PAUSE
              </button>
              <button
                type="button"
                onClick={() => void handleScannerControl(resumeScanner)}
                className="inline-flex items-center gap-1 rounded-lg border border-blue-500/40 bg-blue-500/15 px-2.5 py-1.5 font-semibold text-blue-300 hover:bg-blue-500/25"
              >
                <RotateCw className="h-3.5 w-3.5" /> RESUME
              </button>
              <button
                type="button"
                disabled={scannerStatus?.state === "SCANNING"}
                onClick={() => void handleScanNow()}
                className="inline-flex items-center gap-1 rounded-lg bg-cyberCyan px-3 py-1.5 font-bold text-obsidian hover:brightness-110 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${
                    scannerStatus?.state === "SCANNING" ? "animate-spin" : ""
                  }`}
                />
                SCAN AGAIN
              </button>
            </div>
          </div>
        </header>

        {/* Live Scan Progress Bar */}
        {scannerStatus?.state === "SCANNING" && (
          <div className="rounded-xl border border-cyan-500/30 bg-navyPanel/80 px-4 py-2.5 text-xs">
            <div className="mb-1 flex items-center justify-between text-cyan-300">
              <span>
                Scanning Top 100 Binance Universe: {scannerStatus.current_symbol ?? "Initializing..."}
              </span>
              <span className="font-mono">
                {scannerStatus.progress_completed} / {scannerStatus.progress_total}
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-cyberCyan transition-all duration-300"
                style={{
                  width: `${
                    scannerStatus.progress_total > 0
                      ? (scannerStatus.progress_completed / scannerStatus.progress_total) * 100
                      : 10
                  }%`,
                }}
              />
            </div>
          </div>
        )}

        {(bannerError || connStatus?.data_delayed) && (
          <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            {bannerError ||
              connStatus?.error_message ||
              "Binance data stream is delayed or reconnecting."}
          </div>
        )}

        {/* Section A: Market Overview KPI Strip */}
        <section className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-4 lg:grid-cols-7">
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">Coins Scanned</div>
            <div className="mt-1 font-mono text-lg font-bold text-white">
              {scannerStatus?.total_coins_scanned ?? universe?.selected_count ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">Active Approved</div>
            <div className="mt-1 font-mono text-lg font-bold text-cyberCyan">
              {activeSignalsCount}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">LONG Signals</div>
            <div className="mt-1 font-mono text-lg font-bold text-emerald-400">
              {scannerStatus?.long_signals ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">SHORT Signals</div>
            <div className="mt-1 font-mono text-lg font-bold text-rose-400">
              {scannerStatus?.short_signals ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">WAIT Outcomes</div>
            <div className="mt-1 font-mono text-lg font-bold text-slate-300">
              {scannerStatus?.wait_signals ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">Rejected Signals</div>
            <div className="mt-1 font-mono text-lg font-bold text-amber-300">
              {scannerStatus?.rejected_signals ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navyPanel/70 p-3">
            <div className="text-slate-400">Paper P&amp;L</div>
            <div
              className={`mt-1 font-mono text-lg font-bold ${
                (journal?.total_simulated_pnl_usdt ?? 0) >= 0
                  ? "text-emerald-400"
                  : "text-rose-400"
              }`}
            >
              {(journal?.total_simulated_pnl_usdt ?? 0) >= 0 ? "+" : ""}$
              {(journal?.total_simulated_pnl_usdt ?? 0).toFixed(2)}
            </div>
          </div>
        </section>

        {/* Navigation Tabs */}
        <nav className="flex flex-wrap gap-1.5 rounded-xl border border-slate-800 bg-navyPanel/70 p-1.5 text-xs">
          {(
            [
              ["office", "3D AI Office", Cpu],
              ["scanner", "Market Scanner", Radar],
              ["signals", "Active Signals", Zap],
              ["chart", "Candlestick Analysis", BarChart3],
              ["agents", "AI Agent Monitor", Activity],
              ["journal", "Trading Journal", BookOpen],
              ["settings", "System Settings", Settings],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 font-semibold transition ${
                activeTab === id
                  ? "bg-cyberCyan text-obsidian shadow-[0_0_15px_rgba(0,240,255,0.3)]"
                  : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </nav>

        {/* Active Tab Content */}
        {activeTab === "office" && (
          <div className="space-y-5">
            <OfficeCommandCenter
              agents={agents}
              agentHistory={agentHistory}
              scannerStatus={scannerStatus}
              topPairs={universe?.pairs ?? []}
            />
            <SignalsPanel
              signals={signals}
              onViewChart={(sig) => {
                setSelectedSymbol(sig.symbol);
                setTimeframe(sig.timeframe);
                setChartSignal(sig);
                setActiveTab("chart");
              }}
              onOpenPaperTrade={(id) => void handleOpenPaperTrade(id)}
            />
          </div>
        )}

        {activeTab === "scanner" && (
          <ScannerPanel
            pairs={universe?.pairs ?? []}
            scannerRows={scannerRows}
            selectedSymbol={selectedSymbol}
            analyzingSymbol={analyzingSymbol}
            onSelectChart={(sym) => {
              setSelectedSymbol(sym);
              setActiveTab("chart");
            }}
            onAnalyzeSymbol={(sym) => void handleAnalyzeSymbol(sym)}
          />
        )}

        {activeTab === "signals" && (
          <SignalsPanel
            signals={signals}
            onViewChart={(sig) => {
              setSelectedSymbol(sig.symbol);
              setTimeframe(sig.timeframe);
              setChartSignal(sig);
              setActiveTab("chart");
            }}
            onOpenPaperTrade={(id) => void handleOpenPaperTrade(id)}
          />
        )}

        {activeTab === "chart" && (
          <section className="space-y-4 rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={selectedSymbol}
                  onChange={(e) => setSelectedSymbol(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-obsidian px-3 py-1.5 text-sm font-bold text-white"
                >
                  {(universe?.pairs ?? []).map((p) => (
                    <option key={p.symbol} value={p.symbol}>
                      #{p.rank} {p.symbol}
                    </option>
                  ))}
                  {!universe?.pairs.length && <option value="BTCUSDT">BTCUSDT</option>}
                </select>

                <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-obsidian p-1">
                  {TIMEFRAMES.map((tf) => (
                    <button
                      key={tf}
                      type="button"
                      onClick={() => setTimeframe(tf)}
                      className={`rounded px-2.5 py-1 text-xs font-semibold ${
                        timeframe === tf
                          ? "bg-cyberCyan text-obsidian"
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      {tf}
                    </button>
                  ))}
                </div>

                <label className="flex items-center gap-1.5 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={showEmas}
                    onChange={(e) => setShowEmas(e.target.checked)}
                    className="accent-cyan-400"
                  />
                  EMA 20 / 50 / 200
                </label>
              </div>

              <button
                type="button"
                disabled={analyzingSymbol === selectedSymbol}
                onClick={() => void handleAnalyzeSymbol(selectedSymbol)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-purple-500 disabled:opacity-50"
              >
                <Cpu className="h-3.5 w-3.5" />
                {analyzingSymbol === selectedSymbol
                  ? "Running 10 AI Agents..."
                  : `Run 10-Agent Analysis on ${selectedSymbol}`}
              </button>
            </div>

            <CandlestickViewer
              symbol={selectedSymbol}
              candles={klines?.candles ?? []}
              indicators={indicators}
              activeSignal={matchedSignalForChart}
              showEmas={showEmas}
              loading={loadingChart}
              error={chartError}
            />

            {indicators && (
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">EMA 20 / 50 / 200</div>
                  <div className="mt-1 font-mono text-[11px] text-cyan-300">
                    {indicators.ema20.toFixed(2)} / {indicators.ema50.toFixed(2)} /{" "}
                    {indicators.ema200.toFixed(2)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">RSI (14)</div>
                  <div className="mt-1 font-mono text-sm font-bold text-white">
                    {indicators.rsi.toFixed(2)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">ADX (14)</div>
                  <div className="mt-1 font-mono text-sm font-bold text-white">
                    {indicators.adx.toFixed(2)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">MACD Hist</div>
                  <div
                    className={`mt-1 font-mono text-sm font-bold ${
                      indicators.macd_hist >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {indicators.macd_hist.toFixed(6)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">Market Structure</div>
                  <div className="mt-1 font-mono text-xs font-bold text-purple-300">
                    {indicators.structure_label}
                    {indicators.bos_detected ? ` • ${indicators.bos_detected}` : ""}
                    {indicators.choch_detected ? ` • ${indicators.choch_detected}` : ""}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/70 p-3">
                  <div className="text-slate-400">Vol Ratio / ATR%</div>
                  <div className="mt-1 font-mono text-xs text-slate-200">
                    {indicators.volume_ratio.toFixed(2)}x • {indicators.atr_pct.toFixed(2)}%
                  </div>
                </div>
              </div>
            )}
          </section>
        )}

        {activeTab === "agents" && (
          <AgentMonitorPanel agents={agents} history={agentHistory} />
        )}

        {activeTab === "journal" && (
          <JournalPanel
            journal={journal}
            trades={paperTrades}
            onCloseTrade={(id) => void handleClosePaperTrade(id)}
          />
        )}

        {activeTab === "settings" && (
          <SettingsPanel
            settings={settings}
            connectionStatus={connStatus}
            onSave={async (updated) => {
              const saved = await updateSystemSettings(updated);
              setSettings(saved);
              setScannerStatus(await getScannerStatus());
            }}
          />
        )}
      </div>
    </main>
  );
}
