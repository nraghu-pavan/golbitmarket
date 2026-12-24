import {
  createColumnHelper, flexRender, getCoreRowModel, getFilteredRowModel, getPaginationRowModel, getSortedRowModel,
  useReactTable, type SortingState,
} from '@tanstack/react-table'
import clsx from 'clsx'
import { ArrowDown, ArrowUp, Download, NotebookPen, Plus, Star } from 'lucide-react'
import { useMemo, useState } from 'react'
import { PageHeader, FilterBar } from '../components/Layout'
import { TradeDrawer } from '../components/TradeDrawer'
import { TradeForm } from '../components/TradeForm'
import { Card, Empty, Segmented } from '../components/ui'
import { apiUrl } from '../lib/api'
import { useData, useFilteredTrades } from '../lib/data'
import { dateTime, duration, money, num, tone } from '../lib/format'
import type { Trade } from '../lib/types'

const col = createColumnHelper<Trade>()
type Outcome = 'all' | 'win' | 'loss' | 'nojournal'

export default function Journal() {
  const { isAdmin, sync } = useData()
  const all = useFilteredTrades()
  const [outcome, setOutcome] = useState<Outcome>('all')
  const [search, setSearch] = useState('')
  const [sorting, setSorting] = useState<SortingState>([{ id: 'close_time', desc: true }])
  const [openId, setOpenId] = useState<number | null>(null)
  const [adding, setAdding] = useState(false)

  const data = useMemo(() => all.filter((t) =>
    outcome === 'win' ? t.net > 0 : outcome === 'loss' ? t.net < 0 : outcome === 'nojournal' ? !t.journal : true), [all, outcome])
  const open = useMemo(() => all.find((t) => t.id === openId) || null, [all, openId])

  const columns = useMemo(() => [
    col.accessor((t) => t.close_time || t.open_time, { id: 'close_time', header: 'Closed', cell: (c) => <span className="text-ink-2">{dateTime(c.getValue())}</span> }),
    col.accessor('symbol', { header: 'Symbol', cell: (c) => <span className="font-medium">{c.getValue()}</span> }),
    col.accessor('side', { header: 'Side', cell: (c) => <span className={c.getValue() === 'buy' ? 'text-pos' : 'text-neg'}>{c.getValue()}</span> }),
    col.accessor('volume', { header: 'Lots', cell: (c) => num(c.getValue()), meta: { right: true } }),
    col.accessor('open_price', { header: 'Entry', cell: (c) => num(c.getValue(), 5), meta: { right: true } }),
    col.accessor('close_price', { header: 'Exit', cell: (c) => num(c.getValue(), 5), meta: { right: true } }),
    col.accessor('duration_min', { header: 'Held', cell: (c) => duration(c.getValue()), meta: { right: true } }),
    col.accessor('net', { header: 'Net', cell: (c) => <span className={clsx('font-medium', tone(c.getValue()))}>{money(c.getValue(), { sign: true })}</span>, meta: { right: true } }),
    col.accessor((t) => t.journal?.setup || '', { id: 'setup', header: 'Setup', cell: (c) => <span className="text-ink-2">{c.getValue() || '—'}</span> }),
    col.accessor((t) => t.journal?.rating || 0, {
      id: 'rating', header: 'Rating',
      cell: (c) => c.getValue() ? <span className="inline-flex items-center gap-0.5 text-warn">{c.getValue()}<Star size={12} className="fill-warn" /></span> : <span className="text-ink-3">—</span>,
    }),
    col.accessor((t) => [t.journal?.justification, t.journal?.notes, ...(t.journal?.tags || []), ...(t.journal?.mistakes || []), t.ticket, t.comment].join(' '), {
      id: 'text', header: 'Journal',
      cell: (c) => {
        const j = c.row.original.journal
        if (!j) return <span className="text-xs text-ink-3">{isAdmin ? 'Add notes' : '—'}</span>
        return (
          <div className="flex max-w-xs items-center gap-1.5 truncate">
            {j.mistakes.length > 0 && <span className="rounded bg-neg/15 px-1.5 text-[11px] text-neg">{j.mistakes.length} mistake{j.mistakes.length > 1 ? 's' : ''}</span>}
            <span className="truncate text-xs text-ink-2">{j.justification || j.notes || j.tags.join(', ')}</span>
          </div>
        )
      },
      enableSorting: false,
    }),
  ], [isAdmin])

  const table = useReactTable({
    data, columns, state: { sorting, globalFilter: search }, onSortingChange: setSorting, onGlobalFilterChange: setSearch,
    getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(), initialState: { pagination: { pageSize: 25 } },
    globalFilterFn: (row, _id, v: string) => {
      const t = row.original
      const hay = `${t.symbol} ${t.ticket} ${t.side} ${t.journal?.setup || ''} ${t.journal?.justification || ''} ${t.journal?.notes || ''} ${(t.journal?.tags || []).join(' ')} ${(t.journal?.mistakes || []).join(' ')}`.toLowerCase()
      return hay.includes(v.toLowerCase())
    },
  })

  return (
    <div className="space-y-4">
      <PageHeader title="Trade journal">
        <FilterBar />
      </PageHeader>
      <Card pad={false}>
        <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
          <input className="input !w-64" placeholder="Search symbol, ticket, setup, notes…" value={search} onChange={(e) => setSearch(e.target.value)} />
          <Segmented<Outcome> value={outcome} onChange={setOutcome}
            options={[{ value: 'all', label: 'All' }, { value: 'win', label: 'Winners' }, { value: 'loss', label: 'Losers' }, { value: 'nojournal', label: 'Not journaled' }]} />
          <span className="text-xs text-ink-3">{table.getFilteredRowModel().rows.length} trades</span>
          <div className="ml-auto flex gap-2">
            <a className="btn" href={apiUrl('/api/trades/export.csv')}><Download size={15} />CSV</a>
            {isAdmin && <button className="btn btn-primary" onClick={() => setAdding(true)}><Plus size={15} />Add trade</button>}
          </div>
        </div>
        {data.length === 0 ? <Empty>{sync.state === 'syncing' ? 'Loading trades…' : 'No trades match.'}</Empty> : (
          <div className="overflow-x-auto">
            <table className="num w-full text-sm">
              <thead className="text-xs text-ink-2">
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id} className="border-b border-line">
                    {hg.headers.map((h) => {
                      const right = (h.column.columnDef.meta as { right?: boolean } | undefined)?.right
                      return (
                        <th key={h.id} className={clsx('whitespace-nowrap px-3 py-2 font-medium', right ? 'text-right' : 'text-left', h.column.getCanSort() && 'cursor-pointer select-none hover:text-ink')}
                          onClick={h.column.getToggleSortingHandler()}>
                          <span className="inline-flex items-center gap-1">
                            {flexRender(h.column.columnDef.header, h.getContext())}
                            {h.column.getIsSorted() === 'asc' ? <ArrowUp size={12} /> : h.column.getIsSorted() === 'desc' ? <ArrowDown size={12} /> : null}
                          </span>
                        </th>
                      )
                    })}
                  </tr>
                ))}
              </thead>
              <tbody>
                {table.getRowModel().rows.map((r) => (
                  <tr key={r.id} onClick={() => setOpenId(r.original.id)} className="cursor-pointer border-b border-line/60 hover:bg-panel-2">
                    {r.getVisibleCells().map((c) => {
                      const right = (c.column.columnDef.meta as { right?: boolean } | undefined)?.right
                      return <td key={c.id} className={clsx('whitespace-nowrap px-3 py-2', right && 'text-right')}>{flexRender(c.column.columnDef.cell, c.getContext())}</td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="flex items-center justify-between gap-2 p-3 text-sm text-ink-2">
          <span>Page {table.getState().pagination.pageIndex + 1} of {Math.max(1, table.getPageCount())}</span>
          <div className="flex items-center gap-2">
            <select className="input !w-auto" value={table.getState().pagination.pageSize} onChange={(e) => table.setPageSize(Number(e.target.value))}>
              {[25, 50, 100, 250].map((n) => <option key={n} value={n}>{n} / page</option>)}
            </select>
            <button className="btn" onClick={() => table.previousPage()} disabled={!table.getCanPreviousPage()}>Prev</button>
            <button className="btn" onClick={() => table.nextPage()} disabled={!table.getCanNextPage()}>Next</button>
          </div>
        </div>
      </Card>
      {isAdmin && (
        <p className="flex items-center gap-1.5 text-xs text-ink-3"><NotebookPen size={13} />Click any trade to add its justification, setup, tags, rating, mistakes and notes.</p>
      )}
      <TradeDrawer trade={open} onClose={() => setOpenId(null)} />
      {adding && <TradeForm open={adding} onClose={() => setAdding(false)} />}
    </div>
  )
}
