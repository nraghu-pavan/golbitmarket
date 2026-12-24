import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../lib/api'

interface PendingUser {
  id: number
  email: string
  created_at: string
}

export default function AdminUsersPage() {
  const qc = useQueryClient()
  const pending = useQuery({
    queryKey: ['admin', 'pending-users'],
    queryFn: () => api<PendingUser[]>('/api/admin/users/pending'),
  })
  const [busyId, setBusyId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const review = async (id: number, decision: 'approve' | 'reject') => {
    setBusyId(id)
    setError('')
    setMessage('')
    try {
      const result = await api<{ message: string }>(`/api/admin/users/${id}/${decision}`, { method: 'POST' })
      setMessage(result.message)
      await qc.invalidateQueries({ queryKey: ['admin', 'pending-users'] })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not update this account.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Account approvals</h1>
        <p className="text-sm text-ink-3">Review customer requests. Approval allows sign-in without email verification.</p>
      </div>
      {error && <p role="alert" className="text-sm text-neg">{error}</p>}
      {message && <p role="status" className="text-sm text-pos">{message}</p>}
      {pending.isError && <p role="alert" className="text-sm text-neg">{pending.error.message}</p>}
      <section className="card divide-y divide-line">
        {pending.isLoading ? <p className="p-4 text-sm text-ink-3">Loading requests…</p>
          : pending.data?.length ? pending.data.map((item) => (
            <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <p className="font-medium">{item.email}</p>
                <p className="text-xs text-ink-3">Requested {new Date(item.created_at).toLocaleString()}</p>
              </div>
              <div className="flex gap-2">
                <button className="btn btn-primary" disabled={busyId !== null}
                  onClick={() => review(item.id, 'approve')}>{busyId === item.id ? 'Saving…' : 'Approve'}</button>
                <button className="btn btn-danger" disabled={busyId !== null}
                  onClick={() => review(item.id, 'reject')}>Reject</button>
              </div>
            </div>
          )) : <p className="p-4 text-sm text-ink-3">No pending account requests.</p>}
      </section>
    </div>
  )
}
