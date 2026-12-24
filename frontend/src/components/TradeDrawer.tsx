import clsx from 'clsx'
import { Star, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { useData } from '../lib/data'
import { dateTime, duration, money, num, tone } from '../lib/format'
import type { Journal, Trade } from '../lib/types'
import { Drawer, Field, Pill } from './ui'

const EMPTY: Journal = {
  justification: '', setup: '', tags: [], mistakes: [], rating: null, emotion: '', followed_plan: null, notes: '', screenshot_url: '',
}

export function ChipPicker({ options, value, onChange, disabled, tone: t = 'accent' }: {
  options: string[]; value: string[]; onChange: (v: string[]) => void; disabled?: boolean; tone?: 'accent' | 'neg'
}) {
  const [extra, setExtra] = useState('')
  const all = Array.from(new Set([...options, ...value]))
  const toggle = (o: string) => onChange(value.includes(o) ? value.filter((x) => x !== o) : [...value, o])
  return (
    <div className="flex flex-wrap gap-1.5">
      {all.map((o) => (
        <button type="button" key={o} disabled={disabled} onClick={() => toggle(o)}
          className={clsx('rounded-full border px-2.5 py-0.5 text-xs',
            value.includes(o)
              ? t === 'neg' ? 'border-neg/60 bg-neg/15 text-ink' : 'border-accent/60 bg-accent/15 text-ink'
              : 'border-line text-ink-2 hover:text-ink', disabled && 'cursor-default')}>
          {o}
        </button>
      ))}
      {!disabled && (
        <input className="input !w-28 !py-0.5 !text-xs" placeholder="+ add" value={extra}
          onChange={(e) => setExtra(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && extra.trim()) {
              e.preventDefault()
              if (!value.includes(extra.trim())) onChange([...value, extra.trim()])
              setExtra('')
            }
          }} />
      )}
    </div>
  )
}

export function JournalForm({ value, onChange, disabled }: { value: Journal; onChange: (j: Journal) => void; disabled?: boolean }) {
  const { meta } = useData()
  const s = meta?.settings
  const set = <K extends keyof Journal>(k: K, v: Journal[K]) => onChange({ ...value, [k]: v })
  return (
    <div className="space-y-4">
      <Field label="Trade justification (why did you take it?)">
        <textarea className="input min-h-24" disabled={disabled} value={value.justification || ''} onChange={(e) => set('justification', e.target.value)}
          placeholder="Setup, confluence, higher timeframe bias, risk…" />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Setup">
          <input className="input" list="setups" disabled={disabled} value={value.setup || ''} onChange={(e) => set('setup', e.target.value)} />
          <datalist id="setups">{s?.setups.map((x) => <option key={x} value={x} />)}</datalist>
        </Field>
        <Field label="Emotion">
          <select className="input" disabled={disabled} value={value.emotion || ''} onChange={(e) => set('emotion', e.target.value)}>
            <option value="">—</option>
            {['Calm', 'Confident', 'Anxious', 'Greedy', 'Fearful', 'Frustrated', 'Bored'].map((x) => <option key={x}>{x}</option>)}
          </select>
        </Field>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Rating">
          <div className="flex gap-1 pt-1">
            {[1, 2, 3, 4, 5].map((n) => (
              <button type="button" key={n} disabled={disabled} aria-label={`${n} stars`}
                onClick={() => set('rating', value.rating === n ? null : n)}>
                <Star size={20} className={n <= (value.rating || 0) ? 'fill-warn text-warn' : 'text-ink-3'} />
              </button>
            ))}
          </div>
        </Field>
        <Field label="Followed the plan?">
          <div className="flex gap-1.5 pt-1">
            {[{ v: true, l: 'Yes' }, { v: false, l: 'No' }].map((o) => (
              <button type="button" key={o.l} disabled={disabled} onClick={() => set('followed_plan', value.followed_plan === o.v ? null : o.v)}
                className={clsx('rounded-lg border px-3 py-1 text-xs', value.followed_plan === o.v ? 'border-accent bg-accent/15' : 'border-line text-ink-2')}>
                {o.l}
              </button>
            ))}
          </div>
        </Field>
      </div>
      <Field label="Tags"><ChipPicker options={s?.tags || []} value={value.tags} onChange={(v) => set('tags', v)} disabled={disabled} /></Field>
      <Field label="Mistakes"><ChipPicker options={s?.mistakes || []} value={value.mistakes} onChange={(v) => set('mistakes', v)} disabled={disabled} tone="neg" /></Field>
      <Field label="Notes / lessons">
        <textarea className="input min-h-20" disabled={disabled} value={value.notes || ''} onChange={(e) => set('notes', e.target.value)} />
      </Field>
      <Field label="Chart screenshot link (TradingView, image URL)">
        <input className="input" disabled={disabled} value={value.screenshot_url || ''} onChange={(e) => set('screenshot_url', e.target.value)} placeholder="https://www.tradingview.com/x/…" />
      </Field>
      {value.screenshot_url && /\.(png|jpe?g|gif|webp)(\?|$)/i.test(value.screenshot_url) && (
        <img src={value.screenshot_url} alt="Trade chart" className="max-h-72 rounded-lg border border-line" />
      )}
    </div>
  )
}

export function TradeDrawer({ trade, onClose }: { trade: Trade | null; onClose: () => void }) {
  const { isAdmin, upsertLocal, removeLocal } = useData()
  const [j, setJ] = useState<Journal>(EMPTY)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState('')
  useEffect(() => {
    setJ(trade?.journal ? { ...EMPTY, ...trade.journal } : EMPTY)
    setMsg('')
    // reset the form only when a different trade is opened
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [trade?.id])
  if (!trade) return null
  const save = async () => {
    setSaving(true)
    setMsg('')
    try {
      const t = await api<Trade>(`/api/trades/${trade.id}/journal`, { method: 'PUT', body: JSON.stringify(j) })
      upsertLocal(t)
      setMsg('Saved')
    } catch (e) {
      setMsg(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }
  const del = async () => {
    if (!confirm(`Delete trade ${trade.ticket}? A re-import of the same file would add it back.`)) return
    await api(`/api/trades/${trade.id}`, { method: 'DELETE' })
    removeLocal(trade.id)
    onClose()
  }
  const d = (k: string, v: React.ReactNode, cls?: string) => (
    <div><dt className="text-xs text-ink-3">{k}</dt><dd className={clsx('num text-sm', cls)}>{v}</dd></div>
  )
  return (
    <Drawer open={!!trade} onClose={onClose} title={
      <span className="flex items-center gap-2">{trade.symbol}
        <Pill className={trade.side === 'buy' ? '!text-pos' : '!text-neg'}>{trade.side}</Pill>
        <span className="num text-sm font-normal text-ink-3">#{trade.ticket}</span>
      </span>
    }>
      <div className={clsx('num mb-4 text-3xl font-semibold', tone(trade.net))}>{money(trade.net, { sign: true })}</div>
      <dl className="mb-6 grid grid-cols-3 gap-x-4 gap-y-3">
        {d('Opened', dateTime(trade.open_time))}
        {d('Closed', dateTime(trade.close_time))}
        {d('Held', duration(trade.duration_min))}
        {d('Volume', `${trade.volume} lots`)}
        {d('Entry', num(trade.open_price, 5))}
        {d('Exit', num(trade.close_price, 5))}
        {d('Stop loss', num(trade.sl, 5))}
        {d('Take profit', num(trade.tp, 5))}
        {d('Gross profit', money(trade.profit), tone(trade.profit))}
        {d('Commission', money(trade.commission + trade.fee))}
        {d('Swap', money(trade.swap))}
        {d('Account', trade.account)}
      </dl>
      <h3 className="mb-3 font-semibold">Journal</h3>
      {!isAdmin && !trade.journal ? (
        <p className="text-sm text-ink-3">No journal entry for this trade.</p>
      ) : (
        <JournalForm value={j} onChange={setJ} disabled={!isAdmin} />
      )}
      {isAdmin && (
        <div className="sticky bottom-0 -mx-5 mt-6 flex items-center gap-3 border-t border-line bg-panel px-5 py-3">
          <button className="btn btn-primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save journal'}</button>
          {msg && <span className={clsx('text-sm', msg === 'Saved' ? 'text-pos' : 'text-neg')}>{msg}</span>}
          <button className="btn btn-danger ml-auto" onClick={del} title="Delete trade"><Trash2 size={15} /></button>
        </div>
      )}
    </Drawer>
  )
}
