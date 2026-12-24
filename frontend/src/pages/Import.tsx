import { useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { CheckCircle2, Database, FileSpreadsheet, PlugZap, UploadCloud, XCircle } from 'lucide-react'
import { useRef, useState } from 'react'
import { PageHeader } from '../components/Layout'
import { Card, Field } from '../components/ui'
import { api, apiUrl } from '../lib/api'
import { useData } from '../lib/data'
import type { ImportBatch, ImportResult } from '../lib/types'

export default function ImportPage() {
  const { refresh, meta } = useData()
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const [account, setAccount] = useState('')
  const [drag, setDrag] = useState(false)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<(ImportResult & { file: string; error?: string })[]>([])
  const history = useQuery({ queryKey: ['imports'], queryFn: () => api<ImportBatch[]>('/api/import/history') })

  const upload = async (files: FileList | File[]) => {
    setBusy(true)
    const out: typeof results = []
    for (const f of Array.from(files)) {
      const fd = new FormData()
      fd.append('file', f)
      if (account.trim()) fd.append('account', account.trim())
      try {
        const r = await api<ImportResult>('/api/import', { method: 'POST', body: fd })
        out.push({ ...r, file: f.name })
      } catch (e) {
        out.push({ file: f.name, error: e instanceof Error ? e.message : String(e) } as never)
      }
    }
    setResults(out)
    setBusy(false)
    qc.invalidateQueries({ queryKey: ['imports'] })
    await refresh()
  }

  const loadSample = async () => {
    setBusy(true)
    try {
      const r = await api<ImportResult>('/api/sample/load', { method: 'POST' })
      setResults([{ ...r, file: 'Sample data', format: 'sample' }])
    } finally {
      setBusy(false)
      qc.invalidateQueries({ queryKey: ['imports'] })
      await refresh()
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader title="Import trades"><span /></PageHeader>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Upload trade history" className="lg:col-span-2">
          <div
            onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); if (e.dataTransfer.files.length) upload(e.dataTransfer.files) }}
            onClick={() => input.current?.click()}
            className={clsx('flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors',
              drag ? 'border-accent bg-accent/10' : 'border-line hover:border-ink-3')}
          >
            <UploadCloud size={36} className="mb-3 text-ink-2" />
            <p className="font-medium">{busy ? 'Importing…' : 'Drop files here or click to choose'}</p>
            <p className="mt-1 text-sm text-ink-3">MT5 report (.xlsx or .html), Exness export (.csv / .xlsx), or any sheet with one trade per row</p>
            <input ref={input} type="file" multiple accept=".xlsx,.xlsm,.csv,.txt,.htm,.html,.xls" hidden
              onChange={(e) => { if (e.target.files?.length) upload(e.target.files); e.target.value = '' }} />
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Field label="Account (optional)">
              <input className="input" list="acct-list" placeholder="Auto: taken from the MT5 report, else 'default'" value={account} onChange={(e) => setAccount(e.target.value)} />
              <datalist id="acct-list">{meta?.accounts.map((a) => <option key={a} value={a} />)}</datalist>
            </Field>
            <p className="self-end text-xs text-ink-3">Trades are matched by ticket number, so uploading the same or an overlapping file again never creates duplicates. Journal notes you wrote in the app are never overwritten.</p>
          </div>
          {results.length > 0 && (
            <div className="mt-4 space-y-2">
              {results.map((r, i) => (
                <div key={i} className={clsx('rounded-lg border p-3 text-sm', r.error || !r.ok ? 'border-neg/40 bg-neg/5' : 'border-pos/40 bg-pos/5')}>
                  <div className="flex items-center gap-2 font-medium">
                    {r.error || !r.ok ? <XCircle size={16} className="text-neg" /> : <CheckCircle2 size={16} className="text-pos" />}
                    {r.file}
                    {r.format && <span className="text-xs font-normal text-ink-3">{r.format} · account {r.account}</span>}
                  </div>
                  {r.error ? <p className="mt-1 text-neg">{r.error}</p> : !r.ok ? <p className="mt-1 text-neg">{r.message}</p> : (
                    <p className="num mt-1 text-ink-2">
                      <b className="text-ink">{r.trades_new}</b> new · {r.trades_updated} updated · {r.trades_unchanged} unchanged
                      {r.cash_new ? ` · ${r.cash_new} deposits/withdrawals` : ''}{r.rows_skipped ? ` · ${r.rows_skipped} rows skipped` : ''}
                    </p>
                  )}
                  {r.warnings?.map((w) => <p key={w} className="mt-1 text-xs text-warn">{w}</p>)}
                </div>
              ))}
            </div>
          )}
        </Card>

        <div className="space-y-4">
          <Card title="How to export from MT5">
            <ol className="list-decimal space-y-1.5 pl-4 text-sm text-ink-2">
              <li>Open the <b className="text-ink">History</b> tab in the MT5 terminal (Ctrl+T).</li>
              <li>Right-click, choose <b className="text-ink">Positions</b>, then set the period to <b className="text-ink">All history</b>.</li>
              <li>Right-click again, choose <b className="text-ink">Report</b>, then <b className="text-ink">Open XML (MS Office Excel 2007)</b> or <b className="text-ink">HTML</b>.</li>
              <li>Upload the saved file here.</li>
            </ol>
            <p className="mt-3 text-xs text-ink-3">The report's Deals section is also read, so deposits and withdrawals are counted and growth % stays accurate.</p>
          </Card>
          <Card title="Samples">
            <div className="space-y-2">
              <a className="btn w-full" href={apiUrl('/api/sample/mt5-report.xlsx')}><FileSpreadsheet size={15} />Sample MT5 report (.xlsx)</a>
              <a className="btn w-full" href={apiUrl('/api/sample/template.xlsx')}><FileSpreadsheet size={15} />Simple template with journal columns</a>
              <button className="btn w-full" onClick={loadSample} disabled={busy}><Database size={15} />Load demo data (account 10012345)</button>
            </div>
          </Card>
          <Card title={<span className="flex items-center gap-2"><PlugZap size={15} />Exness live sync</span>}>
            <p className="text-sm text-ink-2">Coming in the next phase. The Sync button will pull the full history once, then only new deals after the saved checkpoint, through a small agent on your VPS or MetaApi.</p>
            <button className="btn mt-3 w-full justify-center" disabled>Sync now</button>
          </Card>
        </div>
      </div>

      <Card title="Import history" pad={false}>
        <div className="overflow-x-auto">
          <table className="num w-full text-sm">
            <thead className="text-xs text-ink-2">
              <tr className="border-b border-line text-left">
                <th className="px-4 py-2 font-medium">When (UTC)</th><th className="font-medium">File</th><th className="font-medium">Format</th>
                <th className="font-medium">Account</th><th className="text-right font-medium">New</th><th className="text-right font-medium">Updated</th>
                <th className="text-right font-medium">Unchanged</th><th className="px-4 text-right font-medium">Cash</th>
              </tr>
            </thead>
            <tbody>
              {(history.data || []).map((b) => (
                <tr key={b.id} className="border-b border-line/60" title={b.message || ''}>
                  <td className="px-4 py-1.5 text-ink-2">{b.created_at.replace('T', ' ')}</td>
                  <td className="max-w-56 truncate">{b.filename}</td><td>{b.format}</td><td>{b.account}</td>
                  <td className="text-right">{b.trades_new}</td><td className="text-right">{b.trades_updated}</td>
                  <td className="text-right">{b.trades_unchanged}</td><td className="px-4 text-right">{b.cash_new}</td>
                </tr>
              ))}
              {!history.data?.length && <tr><td colSpan={8} className="px-4 py-6 text-center text-ink-3">No imports yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
