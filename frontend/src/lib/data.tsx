/* App-wide data: meta, filters, auth, and the trade cache.
 *
 * Trades are fetched in full once, kept in the browser, and afterwards only the
 * trades changed since the last fetch are requested (?since=). The Refresh button
 * first checks /api/meta's data_version so an unchanged dataset costs one tiny call.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, auth, qs } from './api'
import { setCurrency } from './format'
import type { Meta, Stats, Trade, UserProfile } from './types'

const CACHE_KEY = 'tj.trades.v2'
const FILTER_KEY = 'tj.filters.v1'

export type RangePreset = 'all' | 'ytd' | '90d' | '30d' | 'custom'
export interface Filters {
  account: string
  symbol: string
  preset: RangePreset
  from: string
  to: string
}

interface TradeCache {
  version: string
  serverTime: string
  items: Record<number, Trade>
}

interface SyncInfo {
  state: 'idle' | 'syncing' | 'error'
  mode?: 'full' | 'incremental' | 'unchanged'
  changed?: number
  at?: number
  error?: string
}

interface Ctx {
  meta: Meta | undefined
  metaError: unknown
  filters: Filters
  setFilters: (f: Partial<Filters>) => void
  range: { from?: string; to?: string }
  trades: Trade[]
  sync: SyncInfo
  refresh: (opts?: { full?: boolean }) => Promise<void>
  isAdmin: boolean
  profile: UserProfile | null
  login: (email: string, pw: string) => Promise<void>
  logout: () => void
  upsertLocal: (t: Trade) => void
  removeLocal: (id: number) => void
}

const DataCtx = createContext<Ctx | null>(null)

function cacheKey() {
  return auth.userId ? `${CACHE_KEY}.${auth.userId}` : null
}

function loadCache(key: string | null): TradeCache | null {
  if (!key) return null
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as TradeCache) : null
  } catch {
    return null
  }
}
function saveCache(c: TradeCache, key: string | null) {
  if (!key) return
  try {
    localStorage.setItem(key, JSON.stringify(c))
  } catch {
    /* quota exceeded: keep in memory only */
  }
}

const iso = (d: Date) => d.toISOString().slice(0, 10)
function presetRange(f: Filters): { from?: string; to?: string } {
  const now = new Date()
  switch (f.preset) {
    case 'ytd':
      return { from: `${now.getFullYear()}-01-01` }
    case '90d':
      return { from: iso(new Date(now.getTime() - 90 * 864e5)) }
    case '30d':
      return { from: iso(new Date(now.getTime() - 30 * 864e5)) }
    case 'custom':
      return { from: f.from || undefined, to: f.to || undefined }
    default:
      return {}
  }
}

export function DataProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [isAdmin, setIsAdmin] = useState<boolean>(!!auth.token)
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [filters, setF] = useState<Filters>(() => {
    try {
      return { account: '', symbol: '', preset: 'all', from: '', to: '', ...JSON.parse(localStorage.getItem(FILTER_KEY) || '{}') }
    } catch {
      return { account: '', symbol: '', preset: 'all', from: '', to: '' }
    }
  })
  const setFilters = useCallback((f: Partial<Filters>) => {
    setF((old) => {
      const n = { ...old, ...f }
      localStorage.setItem(FILTER_KEY, JSON.stringify(n))
      return n
    })
  }, [])

  const metaQ = useQuery({
    queryKey: ['meta', auth.userId],
    queryFn: () => api<Meta>('/api/meta'),
    staleTime: Infinity,
    enabled: isAdmin,
  })
  const meta = metaQ.data
  useEffect(() => {
    if (meta) {
      setProfile(meta.user)
      const selectedAccount = filters.account || (meta.accounts.length === 1 ? meta.accounts[0] : '')
      setCurrency(selectedAccount ? meta.account_currencies[selectedAccount] || meta.settings.currency : meta.settings.currency)
      document.title = meta.settings.title || 'Trading Journal'
      if (isAdmin !== meta.is_admin) setIsAdmin(meta.is_admin)
    }
  }, [meta, isAdmin, filters.account])

  const [cache, setCache] = useState<TradeCache | null>(() => loadCache(cacheKey()))
  const cacheRef = useRef(cache)
  cacheRef.current = cache
  const [sync, setSync] = useState<SyncInfo>({ state: 'idle' })
  const busy = useRef(false)

  const refresh = useCallback(
    async (opts: { full?: boolean } = {}) => {
      if (busy.current) return
      busy.current = true
      setSync((s) => ({ ...s, state: 'syncing' }))
      try {
        const m = await qc.fetchQuery({
          queryKey: ['meta', auth.userId],
          queryFn: () => api<Meta>('/api/meta'),
          staleTime: 0,
        })
        const cur = cacheRef.current
        if (!opts.full && cur && cur.version === m.data_version) {
          setSync({ state: 'idle', mode: 'unchanged', changed: 0, at: Date.now() })
          return
        }
        type Resp = { items: Trade[]; server_time: string; data_version: string; total: number }
        let mode: SyncInfo['mode'] = 'incremental'
        let next: TradeCache
        let changed = 0
        if (!opts.full && cur && cur.serverTime) {
          const r = await api<Resp>(`/api/trades${qs({ since: cur.serverTime })}`)
          const items = { ...cur.items }
          r.items.forEach((t) => (items[t.id] = t))
          changed = r.items.length
          next = { version: r.data_version, serverTime: r.server_time, items }
          if (Object.keys(items).length !== r.total) next = null as unknown as TradeCache // deletions: reload
        } else next = null as unknown as TradeCache
        if (!next) {
          mode = 'full'
          const r = await api<Resp>('/api/trades')
          const items: Record<number, Trade> = {}
          r.items.forEach((t) => (items[t.id] = t))
          changed = r.items.length
          next = { version: r.data_version, serverTime: r.server_time, items }
        }
        saveCache(next, cacheKey())
        setCache(next)
        qc.invalidateQueries({ queryKey: ['stats'] })
        setSync({ state: 'idle', mode, changed, at: Date.now() })
      } catch (e) {
        setSync({ state: 'error', error: e instanceof Error ? e.message : String(e), at: Date.now() })
      } finally {
        busy.current = false
      }
    },
    [qc, isAdmin],
  )

  // Load each customer's cache only after their token is active.
  useEffect(() => {
    if (isAdmin) {
      setCache(loadCache(cacheKey()))
      refresh({ full: true })
    }
  }, [isAdmin, refresh])

  useEffect(() => {
    const onLogout = () => {
      setIsAdmin(false)
      setProfile(null)
      setCache(null)
      qc.clear()
    }
    window.addEventListener('tj-logout', onLogout)
    return () => window.removeEventListener('tj-logout', onLogout)
  }, [qc])

  const login = useCallback(
    async (email: string, pw: string) => {
      const r = await api<{ token: string; user: UserProfile }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password: pw }),
      })
      auth.set(r.token)
      setIsAdmin(true)
      setProfile(r.user)
      setCache(null)
      qc.invalidateQueries()
    },
    [qc],
  )
  const logout = useCallback(() => {
    auth.set(null)
    setIsAdmin(false)
    setProfile(null)
    setCache(null)
    qc.clear()
  }, [qc])

  const upsertLocal = useCallback((t: Trade) => {
    setCache((c) => {
      const n = { ...(c || { version: '', serverTime: '', items: {} }) }
      n.items = { ...n.items, [t.id]: t }
      n.version = '' // force refresh on next check
      saveCache(n, cacheKey())
      return n
    })
    qc.invalidateQueries({ queryKey: ['stats'] })
    qc.invalidateQueries({ queryKey: ['meta'] })
  }, [qc])
  const removeLocal = useCallback((id: number) => {
    setCache((c) => {
      if (!c) return c
      const items = { ...c.items }
      delete items[id]
      const n = { ...c, items, version: '' }
      saveCache(n, cacheKey())
      return n
    })
    qc.invalidateQueries({ queryKey: ['stats'] })
    qc.invalidateQueries({ queryKey: ['meta'] })
  }, [qc])

  const trades = useMemo(
    () => Object.values(cache?.items || {}).sort((a, b) => (b.close_time || b.open_time).localeCompare(a.close_time || a.open_time)),
    [cache],
  )
  const range = useMemo(() => presetRange(filters), [filters])

  const value: Ctx = {
    meta, metaError: metaQ.error, filters, setFilters, range, trades, sync, refresh,
    isAdmin, profile, login, logout, upsertLocal, removeLocal,
  }
  return <DataCtx.Provider value={value}>{children}</DataCtx.Provider>
}

export function useData() {
  const c = useContext(DataCtx)
  if (!c) throw new Error('useData outside provider')
  return c
}

/** Server-computed statistics for the current filters. */
export function useStats() {
  const { filters, range, meta } = useData()
  return useQuery({
    queryKey: ['stats', filters.account, filters.symbol, range.from, range.to, meta?.data_version],
    queryFn: () =>
      api<Stats>(`/api/stats${qs({ account: filters.account, symbol: filters.symbol, from: range.from, to: range.to })}`),
    enabled: !!meta,
    staleTime: Infinity,
    placeholderData: (prev) => prev,
  })
}

/** Cached trades filtered like the dashboards. */
export function useFilteredTrades() {
  const { trades, filters, range } = useData()
  return useMemo(
    () =>
      trades.filter((t) => {
        if (filters.account && t.account !== filters.account) return false
        if (filters.symbol && t.symbol !== filters.symbol) return false
        const d = (t.close_time || t.open_time).slice(0, 10)
        if (range.from && d < range.from) return false
        if (range.to && d > range.to) return false
        return true
      }),
    [trades, filters, range],
  )
}
