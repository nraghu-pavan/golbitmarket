import { useMemo, useState } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import clsx from 'clsx'
import { money, pct } from '../lib/format'
import type { DayRow, EquityPoint, GroupStats } from '../lib/types'
import { Empty, Segmented } from './ui'

export const C = {
  blue: '#338ced',
  pos: '#00a888',
  neg: '#eb6263',
  grid: '#1f2733',
  ink3: '#6b7787',
}

function TipBox({ title, rows }: { title: string; rows: [string, string, string?][] }) {
  return (
    <div className="rounded-lg border border-line bg-panel-2 px-3 py-2 text-xs shadow-xl">
      <div className="mb-1 font-medium text-ink">{title}</div>
      {rows.map(([k, v, cls]) => (
        <div key={k} className="flex justify-between gap-4">
          <span className="text-ink-2">{k}</span>
          <span className={clsx('num font-medium', cls || 'text-ink')}>{v}</span>
        </div>
      ))}
    </div>
  )
}
const toneCls = (v: number) => (v > 0 ? 'text-pos' : v < 0 ? 'text-neg' : 'text-ink')
const shortDate = (s: string) => s.slice(0, 10)

type EqMode = 'growth' | 'balance' | 'pnl'

export function EquityChart({ data, height = 300 }: { data: EquityPoint[]; height?: number }) {
  const [mode, setMode] = useState<EqMode>('growth')
  const key = mode === 'growth' ? 'growth_pct' : mode === 'balance' ? 'balance' : 'cum_pnl'
  const hasBalance = data.some((d) => d.balance > 0)
  if (!data.length) return <Empty>No closed trades in this range.</Empty>
  const fmt = (v: number) => (mode === 'growth' ? pct(v, { digits: 1 }) : money(v, { compact: true }))
  return (
    <div>
      <div className="mb-2 flex justify-end">
        <Segmented<EqMode>
          value={mode}
          onChange={setMode}
          options={[
            { value: 'growth', label: 'Growth %' },
            ...(hasBalance ? [{ value: 'balance' as EqMode, label: 'Balance' }] : []),
            { value: 'pnl', label: 'Net P/L' },
          ]}
        />
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="eqfill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={C.blue} stopOpacity={0.28} />
              <stop offset="100%" stopColor={C.blue} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="time" tickFormatter={shortDate} minTickGap={60} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={fmt} width={68} tickLine={false} axisLine={false} domain={['auto', 'auto']} />
          {mode !== 'balance' && <ReferenceLine y={0} stroke="#3a475a" />}
          <Tooltip
            cursor={{ stroke: '#3a475a' }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload as EquityPoint
              return (
                <TipBox
                  title={p.time.replace('T', ' ')}
                  rows={[
                    ['Growth', pct(p.growth_pct, { sign: true }), toneCls(p.growth_pct)],
                    ['Balance', money(p.balance)],
                    ['Net P/L', money(p.cum_pnl, { sign: true }), toneCls(p.cum_pnl)],
                    ['This trade', money(p.net, { sign: true }), toneCls(p.net)],
                    ['Drawdown', pct(p.dd_pct), p.dd_pct < 0 ? 'text-neg' : undefined],
                  ]}
                />
              )
            }}
          />
          <Area type="monotone" dataKey={key} stroke={C.blue} strokeWidth={2} fill="url(#eqfill)" dot={false}
            activeDot={{ r: 4, stroke: '#151a21', strokeWidth: 2 }} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function DrawdownChart({ data, height = 160 }: { data: EquityPoint[]; height?: number }) {
  if (!data.length) return <Empty>No data.</Empty>
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="time" tickFormatter={shortDate} minTickGap={60} tickLine={false} axisLine={false} />
        <YAxis tickFormatter={(v) => pct(v, { digits: 0 })} width={68} tickLine={false} axisLine={false} />
        <Tooltip
          cursor={{ stroke: '#3a475a' }}
          content={({ active, payload }) => {
            if (!active || !payload?.length) return null
            const p = payload[0].payload as EquityPoint
            return <TipBox title={p.time.replace('T', ' ')} rows={[['Drawdown', pct(p.dd_pct), 'text-neg'], ['From peak', money(p.dd_money), 'text-neg']]} />
          }}
        />
        <Area type="monotone" dataKey="dd_pct" stroke={C.neg} strokeWidth={2} fill={C.neg} fillOpacity={0.15} dot={false} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export type Metric = 'net' | 'win_rate' | 'trades' | 'profit_factor' | 'avg_trade'
export const METRICS: { value: Metric; label: string }[] = [
  { value: 'net', label: 'Net P/L' },
  { value: 'win_rate', label: 'Win %' },
  { value: 'profit_factor', label: 'PF' },
  { value: 'trades', label: 'Trades' },
]
export const fmtMetric = (m: Metric, v: number | null | undefined) =>
  m === 'net' || m === 'avg_trade' ? money(v, { compact: true }) : m === 'win_rate' ? pct(v, { digits: 0 }) : v == null ? '—' : String(v)

/** Bars per category. Signed metrics are colored by sign; counts and rates use one neutral hue. */
export function BreakdownBars({ rows, metric, height = 240, horizontal }: {
  rows: (GroupStats & { key: string })[]; metric: Metric; height?: number; horizontal?: boolean
}) {
  const signed = metric === 'net' || metric === 'avg_trade'
  const data = useMemo(() => rows.map((r) => ({ ...r, value: (r[metric] as number | null) ?? 0 })), [rows, metric])
  if (!rows.some((r) => r.trades > 0)) return <Empty>No trades in this group yet.</Empty>
  const tip = ({ active, payload }: { active?: boolean; payload?: readonly { payload: GroupStats & { key: string } }[] }) => {
    if (!active || !payload?.length) return null
    const r = payload[0].payload
    return (
      <TipBox title={r.key} rows={[
        ['Net P/L', money(r.net, { sign: true }), toneCls(r.net)],
        ['Trades', String(r.trades)],
        ['Win rate', pct(r.win_rate, { digits: 1 })],
        ['Profit factor', r.profit_factor == null ? '—' : String(r.profit_factor)],
        ['Avg trade', money(r.avg_trade), toneCls(r.avg_trade)],
      ]} />
    )
  }
  const color = (v: number) => (signed ? (v >= 0 ? C.pos : C.neg) : C.blue)
  if (horizontal) {
    const h = Math.max(height, data.length * 30 + 20)
    return (
      <ResponsiveContainer width="100%" height={h}>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 12, left: 0, bottom: 0 }} barCategoryGap={6}>
          <CartesianGrid horizontal={false} />
          <XAxis type="number" tickFormatter={(v) => fmtMetric(metric, v)} tickLine={false} axisLine={false} />
          <YAxis type="category" dataKey="key" width={110} tickLine={false} axisLine={false} interval={0} />
          {signed && <ReferenceLine x={0} stroke="#3a475a" />}
          <Tooltip content={tip as never} />
          <Bar dataKey="value" radius={4} isAnimationActive={false} maxBarSize={22}>
            {data.map((d) => <Cell key={d.key} fill={color(d.value)} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    )
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }} barCategoryGap="18%">
        <CartesianGrid vertical={false} />
        <XAxis dataKey="key" tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={4} />
        <YAxis tickFormatter={(v) => fmtMetric(metric, v)} width={64} tickLine={false} axisLine={false} />
        {signed && <ReferenceLine y={0} stroke="#3a475a" />}
        <Tooltip content={tip as never} />
        <Bar dataKey="value" radius={4} isAnimationActive={false} maxBarSize={44}>
          {data.map((d) => <Cell key={d.key} fill={color(d.value)} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Calendar heatmap: one block per month, diverging green/red by daily P/L. */
export function CalendarHeatmap({ days, months = 12 }: { days: DayRow[]; months?: number }) {
  const map = useMemo(() => new Map(days.map((d) => [d.date, d])), [days])
  const maxAbs = useMemo(() => Math.max(1, ...days.map((d) => Math.abs(d.net))), [days])
  const [hover, setHover] = useState<DayRow | null>(null)
  if (!days.length) return <Empty>No trading days in this range.</Empty>
  const last = new Date(days[days.length - 1].date + 'T00:00:00')
  const first = new Date(days[0].date + 'T00:00:00')
  const list: Date[] = []
  const cur = new Date(last.getFullYear(), last.getMonth(), 1)
  for (let i = 0; i < months; i++) {
    list.unshift(new Date(cur))
    cur.setMonth(cur.getMonth() - 1)
    if (cur < new Date(first.getFullYear(), first.getMonth(), 1)) break
  }
  const bg = (d?: DayRow) => {
    if (!d) return undefined
    const a = 0.25 + 0.75 * Math.min(1, Math.abs(d.net) / maxAbs)
    if (d.net === 0) return '#3a475a'
    return d.net > 0 ? `rgba(0,168,136,${a})` : `rgba(235,98,99,${a})`
  }
  return (
    <div>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-4">
        {list.map((m) => {
          const y = m.getFullYear()
          const mo = m.getMonth()
          const n = new Date(y, mo + 1, 0).getDate()
          const lead = (new Date(y, mo, 1).getDay() + 6) % 7 // Monday first
          const cells: (string | null)[] = [...Array(lead).fill(null)]
          for (let d = 1; d <= n; d++) cells.push(`${y}-${String(mo + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`)
          const monthNet = cells.reduce((s, k) => s + (k ? map.get(k)?.net ?? 0 : 0), 0)
          return (
            <div key={`${y}-${mo}`}>
              <div className="mb-1.5 flex items-baseline justify-between text-xs">
                <span className="font-medium text-ink-2">{m.toLocaleString(undefined, { month: 'short', year: 'numeric' })}</span>
                <span className={clsx('num', toneCls(monthNet))}>{money(monthNet, { compact: true, sign: true })}</span>
              </div>
              <div className="grid grid-cols-7 gap-[3px]">
                {['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((d, i) => <div key={i} className="text-center text-[9px] text-ink-3">{d}</div>)}
                {cells.map((k, i) => {
                  const d = k ? map.get(k) : undefined
                  return (
                    <div
                      key={i}
                      onMouseEnter={() => d && setHover(d)}
                      onMouseLeave={() => setHover(null)}
                      className={clsx('aspect-square rounded-[3px]', k ? 'bg-panel-2' : '')}
                      style={{ background: bg(d) }}
                      title={k ? (d ? `${k}: ${money(d.net, { sign: true })} · ${d.trades} trades` : `${k}: no trades`) : undefined}
                    />
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
      <div className="mt-3 flex h-5 items-center gap-4 text-xs text-ink-3">
        <span className="flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: C.pos }} />Profit day</span>
        <span className="flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: C.neg }} />Loss day</span>
        <span>Darker = bigger</span>
        {hover && (
          <span className="num ml-auto text-ink-2">
            {hover.date}: <span className={toneCls(hover.net)}>{money(hover.net, { sign: true })}</span> · {hover.trades} trades · {hover.wins} wins
          </span>
        )}
      </div>
    </div>
  )
}
