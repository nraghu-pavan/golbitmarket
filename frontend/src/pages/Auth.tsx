import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useData } from '../lib/data'
import { api } from '../lib/api'

type Mode = 'login' | 'register' | 'forgot'

export default function AuthPage({ mode }: { mode: Mode }) {
  const { login } = useData()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showResend, setShowResend] = useState(false)
  const title = mode === 'login' ? 'Sign in' : mode === 'register' ? 'Create your account' : 'Reset your password'

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    setError('')
    try {
      if (mode === 'login') {
        await login(email, password)
        navigate('/', { replace: true })
      } else if (mode === 'register') {
        const result = await api<{ message: string; approval_required: boolean }>('/api/auth/register', {
          method: 'POST',
          body: JSON.stringify({ email, password }),
        })
        setMessage(result.message)
        setShowResend(!result.approval_required)
      } else {
        const result = await api<{ message: string }>('/api/auth/forgot-password', {
          method: 'POST',
          body: JSON.stringify({ email }),
        })
        setMessage(result.message)
      }
    } catch (reason) {
      const text = reason instanceof Error ? reason.message : 'Request failed.'
      setError(text)
      setShowResend(text.toLowerCase().includes('verify your email'))
    } finally {
      setBusy(false)
    }
  }

  const resendVerification = async () => {
    setError('')
    setMessage('')
    try {
      const result = await api<{ message: string }>('/api/auth/resend-verification', {
        method: 'POST',
        body: JSON.stringify({ email }),
      })
      setMessage(result.message)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not resend verification link.')
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <section className="card w-full max-w-md p-6">
        <div className="mb-5 flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="h-10 w-10" />
          <div>
            <h1 className="text-xl font-semibold">GB-Pips Journal</h1>
            <p className="text-sm text-ink-3">Your trading, clearly journaled.</p>
          </div>
        </div>
        <h2 className="mb-4 text-lg font-semibold">{title}</h2>
        <form className="space-y-3" onSubmit={submit}>
          <label className="block">
            <span className="label">Email</span>
            <input className="input" type="email" autoComplete="email" required value={email}
              onChange={(event) => setEmail(event.target.value)} />
          </label>
          {mode !== 'forgot' && (
            <label className="block">
              <span className="label">Password</span>
              <input className="input" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                minLength={mode === 'login' ? undefined : 12} required value={password}
                onChange={(event) => setPassword(event.target.value)} />
              {mode === 'register' && <span className="mt-1 block text-xs text-ink-3">Use at least 12 characters.</span>}
            </label>
          )}
          {error && <p role="alert" className="text-sm text-neg">{error}</p>}
          {message && <p role="status" className="text-sm text-pos">{message}</p>}
          {showResend && email && (
            <button type="button" className="text-sm text-accent underline" onClick={resendVerification}>
              Resend verification email
            </button>
          )}
          <button className="btn btn-primary w-full justify-center" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : mode === 'register' ? 'Create account' : 'Send reset link'}
          </button>
        </form>
        <div className="mt-5 flex flex-wrap justify-between gap-2 text-sm text-ink-2">
          {mode !== 'login' ? <Link className="hover:text-ink" to="/login">Sign in</Link> : <Link className="hover:text-ink" to="/forgot-password">Forgot password?</Link>}
          {mode !== 'register' && <Link className="hover:text-ink" to="/register">Create account</Link>}
        </div>
      </section>
    </main>
  )
}
