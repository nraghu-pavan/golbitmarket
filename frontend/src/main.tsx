import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './index.css'
import { DataProvider, useData } from './lib/data'
import { Layout } from './components/Layout'
import AuthPage from './pages/Auth'
import VerifyEmailPage from './pages/VerifyEmail'
import ResetPasswordPage from './pages/ResetPassword'
import Overview from './pages/Overview'
import Progress from './pages/Progress'
import Analysis from './pages/Analysis'
import Journal from './pages/Journal'
import ImportPage from './pages/Import'
import SettingsPage from './pages/Settings'
import ProfilePage from './pages/Profile'
import CopyTradePage from './pages/CopyTrade'
import AdminUsersPage from './pages/AdminUsers'

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })

function AppRoutes() {
  const { isAdmin } = useData()
  return (
    <Routes>
      <Route path="/register" element={isAdmin ? <Navigate to="/" replace /> : <AuthPage mode="register" />} />
      <Route path="/login" element={isAdmin ? <Navigate to="/" replace /> : <AuthPage mode="login" />} />
      <Route path="/forgot-password" element={isAdmin ? <Navigate to="/" replace /> : <AuthPage mode="forgot" />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="*" element={isAdmin ? <AuthenticatedRoutes /> : <AuthPage mode="login" />} />
    </Routes>
  )
}

function AuthenticatedRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="admin/users" element={<AdminUsersRoute />} />
        <Route index element={<Overview />} />
        <Route path="progress" element={<Progress />} />
        <Route path="analysis" element={<Analysis />} />
        <Route path="journal" element={<Journal />} />
        <Route path="import" element={<ImportPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="copy-trade" element={<CopyTradePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

function AdminUsersRoute() {
  const { meta } = useData()
  if (!meta) return <p className="text-sm text-ink-3">Loading account permissions…</p>
  return meta.is_operator && meta.approval_mode ? <AdminUsersPage /> : <Navigate to="/" replace />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <DataProvider>
          <AppRoutes />
        </DataProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
