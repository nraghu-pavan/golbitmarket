import clsx from 'clsx'
import { ArrowLeftRight, BarChart3, BookOpen, CalendarDays, LayoutDashboard, LogOut, RefreshCw, Settings, ShieldCheck, Upload, UserRound } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useData, type RangePreset } from '../lib/data'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/progress', label: 'Progress', icon: CalendarDays },
  { to: '/analysis', label: 'Analysis', icon: BarChart3 },
  { to: '/journal', label: 'Journal', icon: BookOpen },
  { to: '/import', label: 'Import', icon: Upload },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/copy-trade', label: 'Copy Trade', icon: ArrowLeftRight },
]

function SyncBadge() {
  const { sync, refresh } = useData()
  const [, force] = useState(0)
  const label =
    sync.state === 'syncing' ? 'Refreshing…'
      : sync.state === 'error' ? 'Refresh failed'
        : sync.mode === 'unchanged' ? 'Up to date'
          : sync.mode === 'full' ? `Loaded ${sync.changed} trades`
            : sync.mode === 'incremental' ? `${sync.changed} updated` : 'Refresh'
  return (
    <button
      className="btn"
      onClick={() => { refresh(); force((x) => x + 1) }}
      onDoubleClick={() => refresh({ full: true })}
      title={sync.error || 'Fetch only what changed since the last refresh. Double-click to reload the full history.'}
      disabled={sync.state === 'syncing'}
    >
      <RefreshCw size={15} className={clsx(sync.state === 'syncing' && 'animate-spin')} />
      <span className={clsx('hidden sm:inline', sync.state === 'error' && 'text-neg')}>{label}</span>
    </button>
  )
}

function FilterBar() {
  const { meta, filters, setFilters } = useData()
  const presets: { v: RangePreset; l: string }[] = [
    { v: 'all', l: 'All' }, { v: 'ytd', l: 'YTD' }, { v: '90d', l: '90D' }, { v: '30d', l: '30D' }, { v: 'custom', l: 'Custom' },
  ]
  return (
    <div className="flex flex-wrap items-center gap-2">
      {meta && meta.accounts.length > 1 && (
        <select className="input !w-auto" value={filters.account} onChange={(e) => setFilters({ account: e.target.value })} aria-label="Account">
          <option value="">All accounts</option>
          {meta.accounts.map((a) => <option key={a} value={a}>Account {a}</option>)}
        </select>
      )}
      <select className="input !w-auto" value={filters.symbol} onChange={(e) => setFilters({ symbol: e.target.value })} aria-label="Symbol">
        <option value="">All symbols</option>
        {meta?.symbols.map((s) => <option key={s} value={s}>{s}</option>)}
      </select>
      <div className="inline-flex rounded-lg border border-line bg-panel-2 p-0.5 text-xs">
        {presets.map((p) => (
          <button key={p.v} onClick={() => setFilters({ preset: p.v })}
            className={clsx('rounded-md px-2.5 py-1 font-medium', filters.preset === p.v ? 'bg-line text-ink' : 'text-ink-2 hover:text-ink')}>
            {p.l}
          </button>
        ))}
      </div>
      {filters.preset === 'custom' && (
        <>
          <input type="date" className="input !w-auto" value={filters.from} onChange={(e) => setFilters({ from: e.target.value })} aria-label="From" />
          <input type="date" className="input !w-auto" value={filters.to} onChange={(e) => setFilters({ to: e.target.value })} aria-label="To" />
        </>
      )}
    </div>
  )
}

export function Layout() {
  const { meta, profile, logout } = useData()
  const nav = profile?.is_admin && meta?.approval_mode
    ? [...NAV, { to: '/admin/users', label: 'Approvals', icon: ShieldCheck }]
    : NAV
  return (
    <div className="min-h-full">
      <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] items-center gap-4 px-4 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <img src="/favicon.svg" alt="" className="h-8 w-8" />
            <div className="min-w-0">
              <div className="truncate font-semibold leading-tight">{meta?.settings.title || 'Trading Journal'}</div>
              <div className="truncate text-xs text-ink-3">{meta?.settings.subtitle}</div>
            </div>
          </div>
          <nav className="ml-4 hidden gap-1 lg:flex">
            {nav.map((n) => <NavItem key={n.to} {...n} />)}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <SyncBadge />
            <Link className="btn" to="/profile" title="User profile">
              <UserRound size={15} /><span className="hidden sm:inline">{profile?.email || 'Profile'}</span>
            </Link>
            <button className="btn" onClick={logout} title="Sign out"><LogOut size={15} /><span className="hidden sm:inline">Sign out</span></button>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-2 lg:hidden">
          {nav.map((n) => <NavItem key={n.to} {...n} />)}
        </nav>
      </header>
      <main className="mx-auto max-w-[1400px] px-4 py-5">
        <Outlet />
      </main>
    </div>
  )
}

function NavItem({ to, label, icon: Icon, end }: { to: string; label: string; icon: LucideIcon; end?: boolean }) {
  return (
    <NavLink to={to} end={end}
      className={({ isActive }) => clsx('flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium',
        isActive ? 'bg-panel-2 text-ink' : 'text-ink-2 hover:text-ink')}>
      <Icon size={15} />{label}
    </NavLink>
  )
}

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-lg font-semibold">{title}</h1>
      <div className="flex flex-wrap items-center gap-2">{children ?? <FilterBar />}</div>
    </div>
  )
}
export { FilterBar }
