import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../lib/api'

export default function VerifyEmailPage() {
  const [params] = useSearchParams()
  const [message, setMessage] = useState('Verifying your email…')
  const [error, setError] = useState('')
  useEffect(() => {
    const token = params.get('token')
    if (!token) {
      setError('This verification link is missing its token.')
      return
    }
    api<{ message: string }>('/api/auth/verify', { method: 'POST', body: JSON.stringify({ token }) })
      .then((result) => setMessage(result.message))
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Verification failed.'))
  }, [params])
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <section className="card w-full max-w-md p-6">
        <h1 className="text-xl font-semibold">Email verification</h1>
        <p className={error ? 'mt-3 text-sm text-neg' : 'mt-3 text-sm text-ink-2'}>{error || message}</p>
        <Link className="btn btn-primary mt-5" to="/login">Continue to sign in</Link>
      </section>
    </main>
  )
}
