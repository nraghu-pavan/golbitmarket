export interface Journal {
  justification: string | null
  setup: string | null
  tags: string[]
  mistakes: string[]
  rating: number | null
  emotion: string | null
  followed_plan: boolean | null
  notes: string | null
  screenshot_url: string | null
  updated_at?: string | null
}

export interface Trade {
  id: number
  account: string
  ticket: string
  symbol: string
  side: 'buy' | 'sell'
  volume: number
  open_time: string
  close_time: string | null
  open_price: number | null
  close_price: number | null
  sl: number | null
  tp: number | null
  commission: number
  swap: number
  fee: number
  profit: number
  net: number
  comment: string | null
  close_reason: string | null
  source: string
  duration_min: number | null
  status: 'open' | 'closed'
  updated_at: string
  journal: Journal | null
}

export interface GroupStats {
  key?: string
  trades: number
  wins: number
  losses: number
  breakeven: number
  win_rate: number
  net: number
  gross_profit: number
  gross_loss: number
  profit_factor: number | null
  avg_win: number
  avg_loss: number
  avg_trade: number
  payoff_ratio: number | null
  expectancy: number
  best: number | null
  worst: number | null
  volume: number | null
}

export interface PeriodRow extends GroupStats {
  key: string
  growth_pct: number
  start_balance: number
}

export interface Streak { max_win: number; max_loss: number; current: number }
export interface DayRow { date: string; net: number; trades: number; wins: number; pct: number | null }

export interface Summary extends GroupStats {
  starting_balance: number
  deposits: number
  withdrawals: number
  balance: number
  growth_pct: number
  max_dd_pct: number
  max_dd_money: number
  commission: number
  swap: number
  avg_hold_min: number | null
  first_trade: string | null
  last_trade: string | null
  trading_days: number
  winning_days: number
  best_day: DayRow | null
  worst_day: DayRow | null
  best_month: string | null
  trade_streak: Streak
  day_streak: Streak
  open_trades: number
  open_profit: number
  journaled: number
  recovery_factor: number | null
  symbols: string[]
}

export interface EquityPoint {
  time: string
  ticket: string
  net: number
  cum_pnl: number
  balance: number
  growth_pct: number
  dd_pct: number
  dd_money: number
}

export interface Stats {
  summary: Summary
  equity: EquityPoint[]
  daily: DayRow[]
  weekly: PeriodRow[]
  monthly: PeriodRow[]
  yearly: PeriodRow[]
  analysis: Record<string, (GroupStats & { key: string })[]>
  data_version: string
  currency: string
}

export interface PublicSettings {
  title: string
  subtitle: string
  currency: string
  display_tz: string
  server_utc_offset: number
  starting_balance: number
  setups: string[]
  mistakes: string[]
  tags: string[]
}

export interface Meta {
  data_version: string
  trade_count: number
  accounts: string[]
  account_currencies: Record<string, string>
  symbols: string[]
  last_import: string | null
  public_read: boolean
  is_admin: boolean
  is_operator: boolean
  approval_mode: boolean
  user: UserProfile
  settings: PublicSettings
  server_time: string
}

export interface UserProfile {
  id: number
  email: string
  package: string
  account_limit: number
  verified: boolean
  is_admin: boolean
}

export interface TradingAccount {
  id: number
  account_number: string
  server: string
  broker_name: string
  platform: 'mt4' | 'mt5'
  currency: string | null
  status: 'pending' | 'connecting' | 'connected' | 'disconnected' | 'error'
  status_message: string | null
  created_at: string
}

export interface ImportResult {
  ok: boolean
  format: string
  account: string
  trades_new: number
  trades_updated: number
  trades_unchanged: number
  cash_new: number
  rows_skipped: number
  warnings?: string[]
  message?: string
  journal_rows?: number
}

export interface ImportBatch {
  id: number
  filename: string
  format: string
  account: string
  trades_new: number
  trades_updated: number
  trades_unchanged: number
  cash_new: number
  rows_skipped: number
  message: string | null
  created_at: string
}
