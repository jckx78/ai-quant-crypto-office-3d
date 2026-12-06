export type Timeframe = "5m" | "15m" | "1h" | "4h" | "1d";

export type MarketDataStatus = "CONNECTED" | "CONNECTING" | "DELAYED" | "UNAVAILABLE";

export interface Candle {
  open_time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  close_time: number;
  quote_volume: number;
  trades: number;
}

export interface KlineResponse {
  symbol: string;
  timeframe: Timeframe;
  candles: Candle[];
  count: number;
  missing_candles_count: number;
  is_complete: boolean;
  fetched_at: string;
  data_status: MarketDataStatus;
}

export interface EligiblePair {
  rank: number;
  symbol: string;
  base_asset: string;
  quote_asset: string;
  last_price: number;
  price_change_pct_24h: number;
  volume_24h: number;
  quote_volume_24h: number;
  high_24h: number;
  low_24h: number;
  spread_pct: number | null;
  tick_size: number | null;
  step_size: number | null;
  updated_at: string;
}

export interface UniverseResponse {
  pairs: EligiblePair[];
  total_eligible: number;
  selected_count: number;
  excluded_count: number;
  generated_at: string;
  data_status: MarketDataStatus;
  warning: string | null;
}

export interface ConnectionStatus {
  rest_status: MarketDataStatus;
  ws_status: MarketDataStatus;
  active_rest_endpoint: string;
  ws_endpoint: string;
  used_weight_1m: number;
  rate_limit_1m: number;
  last_rest_sync: string | null;
  last_ws_message: string | null;
  latency_ms: number | null;
  live_ticker_count: number;
  data_delayed: boolean;
  error_message: string | null;
}

export interface MarketTickUpdate {
  symbol: string;
  last_price: number;
  price_change_pct_24h: number;
  quote_volume_24h: number;
  updated_at: string;
}
