"use client";

import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import type { ConnectionStatus, Timeframe } from "@/types/market";
import type { SystemSettingsModel } from "@/types/trading";

interface SettingsPanelProps {
  settings: SystemSettingsModel | null;
  connectionStatus: ConnectionStatus | null;
  onSave: (updated: SystemSettingsModel) => Promise<void>;
}

const TIMEFRAMES: Timeframe[] = ["5m", "15m", "1h", "4h", "1d"];

export function SettingsPanel({ settings, connectionStatus, onSave }: SettingsPanelProps) {
  const [form, setForm] = useState<SystemSettingsModel | null>(settings);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    setForm(settings);
  }, [settings]);

  if (!form) {
    return (
      <div className="rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-6 text-xs text-slate-400">
        Loading persistent settings...
      </div>
    );
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    try {
      await onSave(form);
      setSavedMsg("Settings saved to database.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="space-y-5 rounded-2xl border border-cyan-500/20 bg-navyPanel/80 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-widest text-cyberCyan">
            System &amp; Risk Management Settings
          </h2>
          <p className="text-xs text-slate-400">
            Persisted in SQLite/PostgreSQL across restarts • Public Binance endpoints only (no real-money execution)
          </p>
        </div>
        {savedMsg && <span className="text-xs font-semibold text-emerald-400">{savedMsg}</span>}
      </div>

      {/* Binance Connection Telemetry */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-obsidian/80 p-4 text-xs md:grid-cols-4">
        <div>
          <div className="text-slate-400">REST Endpoint</div>
          <div className="mt-1 truncate font-mono text-cyan-300">
            {connectionStatus?.active_rest_endpoint ?? "—"}
          </div>
        </div>
        <div>
          <div className="text-slate-400">WebSocket Stream</div>
          <div className="mt-1 truncate font-mono text-cyan-300">
            {connectionStatus?.ws_endpoint ?? "—"}
          </div>
        </div>
        <div>
          <div className="text-slate-400">API Weight (1m)</div>
          <div className="mt-1 font-mono text-white">
            {connectionStatus
              ? `${connectionStatus.used_weight_1m} / ${connectionStatus.rate_limit_1m}`
              : "—"}
          </div>
        </div>
        <div>
          <div className="text-slate-400">Live Latency / Tickers</div>
          <div className="mt-1 font-mono text-emerald-300">
            {connectionStatus
              ? `${connectionStatus.latency_ms ?? "—"} ms • ${connectionStatus.live_ticker_count} tickers`
              : "—"}
          </div>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <label className="space-y-1">
            <span className="text-slate-300">Primary Timeframe</span>
            <select
              value={form.primary_timeframe}
              onChange={(e) =>
                setForm({ ...form, primary_timeframe: e.target.value as Timeframe })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            >
              {TIMEFRAMES.map((tf) => (
                <option key={tf} value={tf}>
                  {tf}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">HTF Confirmation Timeframe</span>
            <select
              value={form.confirmation_timeframe}
              onChange={(e) =>
                setForm({ ...form, confirmation_timeframe: e.target.value as Timeframe })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            >
              {TIMEFRAMES.map((tf) => (
                <option key={tf} value={tf}>
                  {tf}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Scanner Interval (sec)</span>
            <input
              type="number"
              min={30}
              max={86400}
              value={form.scanner_interval_seconds}
              onChange={(e) =>
                setForm({ ...form, scanner_interval_seconds: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Top Pairs Limit</span>
            <input
              type="number"
              min={5}
              max={200}
              value={form.top_pairs_limit}
              onChange={(e) => setForm({ ...form, top_pairs_limit: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Account Equity (USDT)</span>
            <input
              type="number"
              min={100}
              step="100"
              value={form.account_equity_usdt}
              onChange={(e) => setForm({ ...form, account_equity_usdt: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Max Risk / Trade (%)</span>
            <input
              type="number"
              min={0.1}
              max={5}
              step="0.1"
              value={form.max_risk_per_trade_pct}
              onChange={(e) =>
                setForm({ ...form, max_risk_per_trade_pct: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Max Allocation / Trade (%)</span>
            <input
              type="number"
              min={1}
              max={100}
              step="1"
              value={form.max_capital_allocation_pct}
              onChange={(e) =>
                setForm({ ...form, max_capital_allocation_pct: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Min Risk:Reward Ratio</span>
            <input
              type="number"
              min={1}
              max={10}
              step="0.1"
              value={form.min_risk_reward_ratio}
              onChange={(e) =>
                setForm({ ...form, min_risk_reward_ratio: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Max Simultaneous Trades</span>
            <input
              type="number"
              min={1}
              max={50}
              value={form.max_simultaneous_trades}
              onChange={(e) =>
                setForm({ ...form, max_simultaneous_trades: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Paper Fee (%)</span>
            <input
              type="number"
              min={0}
              max={2}
              step="0.01"
              value={form.paper_fee_pct}
              onChange={(e) => setForm({ ...form, paper_fee_pct: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Paper Slippage (%)</span>
            <input
              type="number"
              min={0}
              max={2}
              step="0.01"
              value={form.paper_slippage_pct}
              onChange={(e) => setForm({ ...form, paper_slippage_pct: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>

          <label className="space-y-1">
            <span className="text-slate-300">Min 24h Volume (USDT)</span>
            <input
              type="number"
              min={0}
              step="100000"
              value={form.min_quote_volume_24h_usdt}
              onChange={(e) =>
                setForm({ ...form, min_quote_volume_24h_usdt: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-white"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-6 pt-1 text-xs">
          <label className="flex items-center gap-2 text-slate-200">
            <input
              type="checkbox"
              checked={form.auto_scan_enabled}
              onChange={(e) => setForm({ ...form, auto_scan_enabled: e.target.checked })}
              className="h-4 w-4 accent-cyan-400"
            />
            Automatic Market Scanning Enabled
          </label>
          <label className="flex items-center gap-2 text-slate-200">
            <input
              type="checkbox"
              checked={form.auto_paper_trade}
              onChange={(e) => setForm({ ...form, auto_paper_trade: e.target.checked })}
              className="h-4 w-4 accent-emerald-400"
            />
            Auto-Execute Approved Signals in Paper Trading
          </label>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-cyberCyan px-4 py-2 text-xs font-bold text-obsidian transition hover:brightness-110 disabled:opacity-50"
        >
          <Save className="h-4 w-4" />
          {saving ? "Saving..." : "Save System Configuration"}
        </button>
      </form>
    </section>
  );
}
