import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../lib/api'

export default function ResetPasswordPage() {
  const [params] = useSearchParams()
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await api<{ message: string }>('/api/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({ token: params.get('token'), password }),
      })
      setMessage(result.message)
      setPassword('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Password reset failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <section className="card w-full max-w-md p-6">
        <h1 className="text-xl font-semibold">Choose a new password</h1>
        <form className="mt-4 space-y-3" onSubmit={submit}>
          <label className="block">
            <span className="label">New password</span>
            <input className="input" type="password" minLength={12} autoComplete="new-password" required
              value={password} onChange={(event) => setPassword(event.target.value)} />
          </label>
          {error && <p role="alert" className="text-sm text-neg">{error}</p>}
          {message && <p role="status" className="text-sm text-pos">{message}</p>}
          <button className="btn btn-primary" disabled={busy || !params.get('token')}>
            {busy ? 'Saving…' : 'Reset password'}
          </button>
        </form>
        <Link className="mt-4 inline-block text-sm text-ink-2 hover:text-ink" to="/login">Return to sign in</Link>
      </section>
    </main>
  )
}
