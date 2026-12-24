import { useState } from 'react'
import { api } from '../lib/api'
import { useData } from '../lib/data'
import type { Journal, Trade } from '../lib/types'
import { JournalForm } from './TradeDrawer'
import { Field, Modal } from './ui'

const now = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16)

export function TradeForm({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { upsertLocal, meta } = useData()
  const [f, setF] = useState({
    symbol: '', side: 'buy', volume: '0.10', open_time: now(), close_time: now(), open_price: '', close_price: '',
    sl: '', tp: '', profit: '', commission: '0', swap: '0', account: '',
  })
  const [j, setJ] = useState<Journal>({ justification: '', setup: '', tags: [], mistakes: [], rating: null, emotion: '', followed_plan: null, notes: '', screenshot_url: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value })
  const n = (v: string) => (v.trim() === '' ? null : Number(v))
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      const t = await api<Trade>('/api/trades', {
        method: 'POST',
        body: JSON.stringify({
          symbol: f.symbol, side: f.side, volume: n(f.volume) ?? 0, open_time: f.open_time, close_time: f.close_time || null,
          open_price: n(f.open_price), close_price: n(f.close_price), sl: n(f.sl), tp: n(f.tp), profit: n(f.profit) ?? 0,
          commission: n(f.commission) ?? 0, swap: n(f.swap) ?? 0, account: f.account || meta?.accounts[0] || 'default', journal: j,
        }),
      })
      upsertLocal(t)
      onClose()
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed')
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Add trade manually" wide>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Symbol *"><input required className="input" value={f.symbol} onChange={set('symbol')} placeholder="XAUUSDm" /></Field>
          <Field label="Side"><select className="input" value={f.side} onChange={set('side')}><option value="buy">Buy</option><option value="sell">Sell</option></select></Field>
          <Field label="Lots"><input className="input" type="number" step="0.01" value={f.volume} onChange={set('volume')} /></Field>
          <Field label="Account">
            <input className="input" list="accts" value={f.account} onChange={set('account')} placeholder={meta?.accounts[0] || 'default'} />
            <datalist id="accts">{meta?.accounts.map((a) => <option key={a} value={a} />)}</datalist>
          </Field>
          <Field label="Open time *" className="col-span-2"><input required className="input" type="datetime-local" value={f.open_time} onChange={set('open_time')} /></Field>
          <Field label="Close time" className="col-span-2"><input className="input" type="datetime-local" value={f.close_time} onChange={set('close_time')} /></Field>
          <Field label="Entry price"><input className="input" type="number" step="any" value={f.open_price} onChange={set('open_price')} /></Field>
          <Field label="Exit price"><input className="input" type="number" step="any" value={f.close_price} onChange={set('close_price')} /></Field>
          <Field label="Stop loss"><input className="input" type="number" step="any" value={f.sl} onChange={set('sl')} /></Field>
          <Field label="Take profit"><input className="input" type="number" step="any" value={f.tp} onChange={set('tp')} /></Field>
          <Field label="Profit *"><input required className="input" type="number" step="any" value={f.profit} onChange={set('profit')} /></Field>
          <Field label="Commission"><input className="input" type="number" step="any" value={f.commission} onChange={set('commission')} /></Field>
          <Field label="Swap"><input className="input" type="number" step="any" value={f.swap} onChange={set('swap')} /></Field>
        </div>
        <JournalForm value={j} onChange={setJ} />
        {err && <p className="text-sm text-neg">{err}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Add trade'}</button>
        </div>
      </form>
    </Modal>
  )
}
