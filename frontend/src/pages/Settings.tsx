import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { PageHeader } from '../components/Layout'
import { Card, Field } from '../components/ui'
import { api } from '../lib/api'
import { useData } from '../lib/data'
import type { PublicSettings } from '../lib/types'

const list = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean)

export default function SettingsPage() {
  const { refresh } = useData()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['settings'], queryFn: () => api<PublicSettings>('/api/settings') })
  const [f, setF] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  useEffect(() => {
    if (q.data) {
      const d = q.data
      setF({
        title: d.title, subtitle: d.subtitle, currency: d.currency, starting_balance: String(d.starting_balance ?? 0),
        server_utc_offset: String(d.server_utc_offset ?? 0), display_tz: d.display_tz,
        setups: d.setups.join(', '), mistakes: d.mistakes.join(', '), tags: d.tags.join(', '),
      })
    }
  }, [q.data])
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value })

  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    setMsg('')
    try {
      await api('/api/settings', {
        method: 'PUT',
        body: JSON.stringify({
          title: f.title, subtitle: f.subtitle, currency: f.currency.toUpperCase(), starting_balance: Number(f.starting_balance || 0),
          server_utc_offset: Number(f.server_utc_offset || 0), display_tz: f.display_tz || 'UTC',
          setups: list(f.setups), mistakes: list(f.mistakes), tags: list(f.tags),
        }),
      })
      setMsg('Saved')
      qc.invalidateQueries()
      refresh()
    } catch (e) {
      setMsg(e instanceof Error ? e.message : 'Failed')
    }
  }
  const wipe = async (scope: 'sample' | 'all') => {
    const text = scope === 'all' ? 'Delete ALL trades, journal notes and import history? This cannot be undone.' : 'Remove the demo account 10012345 and its trades?'
    if (!confirm(text)) return
    await api(`/api/data?confirm=DELETE&scope=${scope}`, { method: 'DELETE' })
    qc.invalidateQueries()
    await refresh({ full: true })
  }
  const browserTz = Intl.DateTimeFormat().resolvedOptions().timeZone

  return (
    <div className="space-y-4">
      <PageHeader title="Settings"><span /></PageHeader>
      <form onSubmit={save} className="grid gap-4 lg:grid-cols-2">
        <Card title="Dashboard">
          <div className="grid gap-3">
            <Field label="Title"><input className="input" value={f.title || ''} onChange={set('title')} /></Field>
            <Field label="Subtitle"><input className="input" value={f.subtitle || ''} onChange={set('subtitle')} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Account currency"><input className="input" value={f.currency || ''} onChange={set('currency')} maxLength={3} /></Field>
              <Field label="Starting balance (if the file has no deposits)"><input className="input" type="number" step="any" value={f.starting_balance || ''} onChange={set('starting_balance')} /></Field>
            </div>
          </div>
        </Card>
        <Card title="Time">
          <div className="grid gap-3">
            <Field label="Broker server time offset from UTC (hours). Exness = 0">
              <input className="input" type="number" step="0.5" value={f.server_utc_offset || '0'} onChange={set('server_utc_offset')} />
            </Field>
            <Field label="Display time zone (for days, calendar and hour analysis)">
              <input className="input" value={f.display_tz || ''} onChange={set('display_tz')} placeholder="e.g. Asia/Kolkata" />
            </Field>
            <button type="button" className="btn w-fit" onClick={() => setF({ ...f, display_tz: browserTz })}>Use my time zone ({browserTz})</button>
          </div>
        </Card>
        <Card title="Journal presets" className="lg:col-span-2">
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Setups (comma separated)"><input className="input" value={f.setups || ''} onChange={set('setups')} /></Field>
            <Field label="Mistakes"><input className="input" value={f.mistakes || ''} onChange={set('mistakes')} /></Field>
            <Field label="Tags"><input className="input" value={f.tags || ''} onChange={set('tags')} /></Field>
          </div>
        </Card>
        <div className="flex items-center gap-3 lg:col-span-2">
          <button className="btn btn-primary">Save settings</button>
          {msg && <span className={msg === 'Saved' ? 'text-sm text-pos' : 'text-sm text-neg'}>{msg}</span>}
        </div>
      </form>
      <Card title="Data">
        <div className="flex flex-wrap gap-2">
          <button className="btn" onClick={() => wipe('sample')}>Remove demo data</button>
          <button className="btn btn-danger" onClick={() => wipe('all')}>Delete all data</button>
        </div>
      </Card>
    </div>
  )
}
