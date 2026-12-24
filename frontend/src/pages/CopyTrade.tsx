import { ArrowLeftRight } from 'lucide-react'

export default function CopyTradePage() {
  return (
    <div className="flex min-h-[55vh] flex-col items-center justify-center text-center">
      <div className="mb-4 rounded-2xl border border-line bg-panel p-4 text-accent">
        <ArrowLeftRight size={28} />
      </div>
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent">Coming soon</p>
      <h1 className="mt-2 text-2xl font-semibold">Copy Trade</h1>
      <p className="mt-2 max-w-md text-sm text-ink-3">
        We’re building a safer way to follow trading strategies. Copy Trade will be available in a future release.
      </p>
    </div>
  )
}
