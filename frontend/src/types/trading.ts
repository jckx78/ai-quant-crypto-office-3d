import type { Timeframe } from "./market";

export type MarketTrend = "BULLISH" | "BEARISH" | "SIDEWAYS";
export type SignalDirection = "LONG" | "SHORT" | "WAIT";
export type SignalStatus = "APPROVED" | "REJECTED" | "WAIT";
export type AgentStatus =
  | "IDLE"
  | "ANALYZING"
  | "COMPLETED"
  | "APPROVED"
  | "REJECTED"
  | "ERROR";
export type ScannerState = "STOPPED" | "RUNNING" | "SCANNING" | "PAUSED";

export interface IndicatorPoint {
  time: number;
  value: number;
}

export interface IndicatorSnapshot {
  symbol: string;
  timeframe: Timeframe;
  close: number;
  ema20: number;
  ema50: number;
  ema200: number;
  adx: number;
  plus_di: number;
  minus_di: number;
  rsi: number;
  macd_line: number;
  macd_signal: number;
  macd_hist: number;
  atr: number;
  atr_pct: number;
  volume: number;
  volume_sma20: number;
  volume_ratio: number;
  swing_high: number;
  swing_low: number;
  structure_label: string;
  bos_detected: string | null;
  choch_detected: string | null;
  ema20_series: IndicatorPoint[];
  ema50_series: IndicatorPoint[];
  ema200_series: IndicatorPoint[];
}

export interface AgentResult {
  agent_id: string;
  agent_name: string;
  role: string;
  symbol: string;
  status: AgentStatus;
  task_summary: string;
  decision: string;
  metrics: Record<string, unknown>;
  rejection_reason: string | null;
  timestamp: string;
}

export interface AgentLiveState {
  agent_id: string;
  agent_name: string;
  role: string;
  status: AgentStatus;
  current_task: string;
  current_symbol: string | null;
  latest_result: string | null;
  latest_metrics: Record<string, unknown>;
  rejection_reason: string | null;
  updated_at: string;
}

export interface SignalRecord {
  id: number | null;
  scan_run_id: number | null;
  symbol: string;
  timeframe: Timeframe;
  direction: SignalDirection;
  status: SignalStatus;
  entry_price: number | null;
  stop_loss: number | null;
  tp1: number | null;
  tp2: number | null;
  tp3: number | null;
  risk_reward_ratio: number | null;
  confidence_score: number;
  position_size_usdt: number | null;
  position_qty: number | null;
  risk_amount_usdt: number | null;
  technical_explanation: string;
  risk_assessment: string;
  rejection_reason: string | null;
  created_at: string;
  agent_reports: AgentResult[];
}

export interface ScannerRow {
  rank: number;
  symbol: string;
  timeframe: Timeframe;
  last_price: number;
  price_change_pct_24h: number;
  quote_volume_24h: number;
  trend: MarketTrend;
  rsi: number;
  adx: number;
  macd_hist: number;
  signal_direction: SignalDirection;
  signal_status: SignalStatus;
  confidence_score: number;
  scanned_at: string;
}

export interface ScannerStatusResponse {
  state: ScannerState;
  auto_enabled: boolean;
  scan_interval_seconds: number;
  primary_timeframe: Timeframe;
  last_scan_started: string | null;
  last_scan_finished: string | null;
  last_scan_duration_sec: number | null;
  total_coins_scanned: number;
  long_signals: number;
  short_signals: number;
  wait_signals: number;
  approved_signals: number;
  rejected_signals: number;
  progress_completed: number;
  progress_total: number;
  current_symbol: string | null;
  error_message: string | null;
}

export interface PaperTradeRecord {
  id: number | null;
  signal_id: number | null;
  symbol: string;
  timeframe: string;
  direction: SignalDirection;
  status: string;
  entry_price: number;
  effective_entry_price: number;
  stop_loss: number;
  current_sl: number;
  tp1: number;
  tp2: number;
  tp3: number;
  tp1_hit: boolean;
  tp2_hit: boolean;
  tp3_hit: boolean;
  initial_qty: number;
  remaining_qty: number;
  position_size_usdt: number;
  risk_amount_usdt: number;
  fees_paid_usdt: number;
  slippage_cost_usdt: number;
  realized_pnl_usdt: number;
  unrealized_pnl_usdt: number;
  last_price: number;
  exit_price: number | null;
  close_reason: string | null;
  opened_at: string;
  closed_at: string | null;
  updated_at: string;
}

export interface JournalSummary {
  account_equity_usdt: number;
  initial_equity_usdt: number;
  total_trades: number;
  open_trades: number;
  closed_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate_pct: number;
  profit_factor: number;
  max_drawdown_pct: number;
  total_realized_pnl_usdt: number;
  total_unrealized_pnl_usdt: number;
  total_simulated_pnl_usdt: number;
}

export interface SystemSettingsModel {
  scanner_interval_seconds: number;
  primary_timeframe: Timeframe;
  confirmation_timeframe: Timeframe;
  top_pairs_limit: number;
  min_quote_volume_24h_usdt: number;
  account_equity_usdt: number;
  max_risk_per_trade_pct: number;
  max_capital_allocation_pct: number;
  min_risk_reward_ratio: number;
  max_simultaneous_trades: number;
  paper_fee_pct: number;
  paper_slippage_pct: number;
  auto_scan_enabled: boolean;
  auto_paper_trade: boolean;
}
