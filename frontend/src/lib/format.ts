let currency = 'USD'
export const setCurrency = (c: string) => {
  currency = c || 'USD'
}

export function money(v: number | null | undefined, opts: { sign?: boolean; compact?: boolean } = {}) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const f = new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency,
    maximumFractionDigits: opts.compact && Math.abs(v) >= 100 ? (Math.abs(v) >= 10000 ? 1 : 0) : 2,
    minimumFractionDigits: opts.compact && Math.abs(v) >= 100 ? 0 : 2,
    notation: opts.compact && Math.abs(v) >= 10000 ? 'compact' : 'standard',
  }).format(v)
  return opts.sign && v > 0 ? `+${f}` : f
}

export function pct(v: number | null | undefined, opts: { sign?: boolean; digits?: number } = {}) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const s = `${v.toFixed(opts.digits ?? 2)}%`
  return opts.sign && v > 0 ? `+${s}` : s
}

export function num(v: number | null | undefined, digits = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return v.toLocaleString(undefined, { maximumFractionDigits: digits })
}

export function dateTime(s: string | null | undefined) {
  if (!s) return '—'
  return s.replace('T', ' ').slice(0, 16)
}

export function duration(min: number | null | undefined) {
  if (min === null || min === undefined) return '—'
  if (min < 60) return `${Math.round(min)}m`
  if (min < 1440) return `${Math.floor(min / 60)}h ${Math.round(min % 60)}m`
  return `${Math.floor(min / 1440)}d ${Math.round((min % 1440) / 60)}h`
}

export function ago(iso: string | null | undefined) {
  if (!iso) return 'never'
  const t = new Date(iso.endsWith('Z') ? iso : iso + 'Z').getTime()
  const s = Math.max(0, (Date.now() - t) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

export const tone = (v: number | null | undefined) =>
  v === null || v === undefined || v === 0 ? 'text-ink' : v > 0 ? 'text-pos' : 'text-neg'
