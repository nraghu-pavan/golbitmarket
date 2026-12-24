import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, Field } from '../components/ui'
import { api, auth } from '../lib/api'
import { useData } from '../lib/data'
import type { TradingAccount, UserProfile } from '../lib/types'

interface AccountList {
  items: TradingAccount[]
  account_limit: number
  remaining: number
}

export default function ProfilePage() {
  const { profile } = useData()
  const qc = useQueryClient()
  const accounts = useQuery({ queryKey: ['accounts'], queryFn: () => api<AccountList>('/api/accounts') })
  const [form, setForm] = useState({
    account_number: '',
    investor_password: '',
    server: '',
    broker_name: '',
    platform: 'mt5',
  })
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const connect = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    setError('')
    try {
      await api<TradingAccount>('/api/accounts', { method: 'POST', body: JSON.stringify(form) })
      setForm({ account_number: '', investor_password: '', server: '', broker_name: '', platform: 'mt5' })
      setMessage('Account submitted to MetaApi. Refresh its status while the broker connection is established.')
      await Promise.all([qc.invalidateQueries({ queryKey: ['accounts'] }), qc.invalidateQueries({ queryKey: ['meta'] })])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not connect account.')
    } finally {
      setBusy(false)
    }
  }

  const refreshAccount = async (accountId: number) => {
    setError('')
    try {
      await api(`/api/accounts/${accountId}/refresh`, { method: 'POST' })
      await Promise.all([qc.invalidateQueries({ queryKey: ['accounts'] }), qc.invalidateQueries({ queryKey: ['meta'] })])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not refresh account.')
    }
  }

  const removeAccount = async (account: TradingAccount) => {
    if (!confirm(`Disconnect account ${account.account_number} from MetaApi?`)) return
    setError('')
    try {
      await api(`/api/accounts/${account.id}`, { method: 'DELETE' })
      await Promise.all([qc.invalidateQueries({ queryKey: ['accounts'] }), qc.invalidateQueries({ queryKey: ['meta'] })])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not disconnect account.')
    }
  }

  const changePassword = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    setError('')
    try {
      const result = await api<{ token: string; user: UserProfile }>('/api/auth/password', {
        method: 'PUT',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      })
      auth.set(result.token)
      setCurrentPassword('')
      setNewPassword('')
      setMessage('Password changed. Other active sessions have been signed out.')
      await qc.invalidateQueries()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not change password.')
    } finally {
      setBusy(false)
    }
  }

  const sendResetLink = async () => {
    setError('')
    setMessage('')
    try {
      const result = await api<{ message: string }>('/api/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email: profile?.email }),
      })
      setMessage(result.message)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not send reset link.')
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">User profile</h1>
        <p className="text-sm text-ink-3">Manage your sign-in and connected trading accounts.</p>
      </div>
      {(message || error) && <p role={error ? 'alert' : 'status'} className={error ? 'text-sm text-neg' : 'text-sm text-pos'}>{error || message}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Profile">
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between gap-3"><dt className="text-ink-3">Email</dt><dd>{profile?.email}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-ink-3">Package</dt><dd>{profile?.package}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-ink-3">Account limit</dt><dd>{profile?.account_limit} connections</dd></div>
          </dl>
          <button type="button" className="btn mt-4" onClick={sendResetLink}>Email me a password reset link</button>
        </Card>
        <Card title="Change password">
          <form className="space-y-3" onSubmit={changePassword}>
            <Field label="Current password">
              <input className="input" type="password" autoComplete="current-password" required
                value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} />
            </Field>
            <Field label="New password (at least 12 characters)">
              <input className="input" type="password" minLength={12} autoComplete="new-password" required
                value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />
            </Field>
            <button className="btn btn-primary" disabled={busy}>Change password</button>
          </form>
        </Card>
      </div>

      <Card title="Connected trading accounts" right={
        <span className="text-xs text-ink-3">
          {accounts.data ? `${accounts.data.items.length} / ${accounts.data.account_limit} used` : 'Loading…'}
        </span>
      }>
        <p className="mb-4 text-sm text-ink-3">
          Connect MT4 or MT5 using an investor (read-only) password. MetaApi receives the credentials to establish the connection.
        </p>
        {accounts.data?.items.length ? (
          <div className="mb-5 divide-y divide-line">
            {accounts.data.items.map((account) => (
              <div key={account.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <div className="font-medium">{account.broker_name} · {account.account_number}</div>
                  <div className="text-xs text-ink-3">{account.platform.toUpperCase()} · {account.server} · {account.currency || 'Currency pending'} · {account.status}</div>
                  {account.status_message && <div className="mt-1 text-xs text-warn">{account.status_message}</div>}
                </div>
                <div className="flex gap-2">
                  {account.status !== 'connected' && <button className="btn" onClick={() => refreshAccount(account.id)}>Refresh status</button>}
                  <button className="btn btn-danger" onClick={() => removeAccount(account)}>Disconnect</button>
                </div>
              </div>
            ))}
          </div>
        ) : <p className="mb-4 text-sm text-ink-3">No trading accounts connected yet.</p>}

        <form className="grid gap-3 border-t border-line pt-4 md:grid-cols-2" onSubmit={connect}>
          <Field label="Account number">
            <input className="input" required maxLength={64} value={form.account_number}
              onChange={(event) => setForm({ ...form, account_number: event.target.value })} />
          </Field>
          <Field label="Investor password (read-only)">
            <input className="input" type="password" required maxLength={128} value={form.investor_password}
              onChange={(event) => setForm({ ...form, investor_password: event.target.value })} />
          </Field>
          <Field label="Broker server">
            <input className="input" required maxLength={128} placeholder="e.g. Broker-Live"
              value={form.server} onChange={(event) => setForm({ ...form, server: event.target.value })} />
          </Field>
          <Field label="Broker name">
            <input className="input" required maxLength={128} placeholder="e.g. Example Broker"
              value={form.broker_name} onChange={(event) => setForm({ ...form, broker_name: event.target.value })} />
          </Field>
          <Field label="Platform">
            <select className="input" value={form.platform}
              onChange={(event) => setForm({ ...form, platform: event.target.value })}>
              <option value="mt5">MetaTrader 5</option>
              <option value="mt4">MetaTrader 4</option>
            </select>
          </Field>
          <div className="flex items-end">
            <button className="btn btn-primary" disabled={busy || (accounts.data?.remaining ?? 0) <= 0}>
              {busy ? 'Connecting…' : 'Connect account'}
            </button>
          </div>
          {accounts.data && accounts.data.remaining <= 0 && (
            <p className="text-sm text-warn md:col-span-2">Your current package limit has been reached.</p>
          )}
        </form>
      </Card>
      <p className="text-xs text-ink-3">
        MetaApi must be configured by the service operator. Review the <Link className="underline" to="/copy-trade">Copy Trade</Link> page for product updates.
      </p>
    </div>
  )
}
