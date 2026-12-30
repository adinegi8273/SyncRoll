import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { SyncBar } from './components/SyncBar'
import { useAuth } from './lib/auth'
import { SyncProvider } from './lib/useSync'
import { Account } from './pages/Account'
import { Academics } from './pages/admin/Academics'
import { Activity } from './pages/admin/Activity'
import { ErpQueue } from './pages/admin/ErpQueue'
import { People } from './pages/admin/People'
import { Schedule } from './pages/admin/Schedule'
import { Classes } from './pages/Classes'
import { MyAttendance } from './pages/MyAttendance'
import { Register } from './pages/Register'
import { Reports } from './pages/Reports'
import { SyncCenter } from './pages/SyncCenter'

const account = { to: '/account', label: 'Password' }
const toHome = <Route path="*" element={<Navigate to="/" replace />} />

/*
 * Hiding a page here is only for convenience.
 * The real permission check is in the API.
 */
export function App() {
  const { user } = useAuth()

  if (user.role === 'faculty') {
    return (
      <SyncProvider>
        <Layout
          status={<SyncBar />}
          links={[{ to: '/', label: 'Classes' }, { to: '/sync', label: 'Sync' }, { to: '/reports', label: 'Reports' }, account]}
        >
          <Routes>
            <Route index element={<Classes />} />
            <Route path="class/:sessionId" element={<Register />} />
            <Route path="sync" element={<SyncCenter />} />
            <Route path="reports" element={<Reports />} />
            <Route path="account" element={<Account />} />
            {toHome}
          </Routes>
        </Layout>
      </SyncProvider>
    )
  }

  if (user.role === 'student') {
    return (
      <Layout links={[{ to: '/', label: 'My attendance' }, account]}>
        <Routes>
          <Route index element={<MyAttendance />} />
          <Route path="account" element={<Account />} />
          {toHome}
        </Routes>
      </Layout>
    )
  }

  return (
    <Layout
      links={[
        { to: '/', label: 'People' },
        { to: '/academics', label: 'Academics' },
        { to: '/classes', label: 'Classes' },
        { to: '/reports', label: 'Reports' },
        { to: '/erp', label: 'ERP delivery' },
        { to: '/activity', label: 'Activity' },
        account,
      ]}
    >
      <Routes>
        <Route index element={<People />} />
        <Route path="academics" element={<Academics />} />
        <Route path="classes" element={<Schedule />} />
        <Route path="reports" element={<Reports />} />
        <Route path="erp" element={<ErpQueue />} />
        <Route path="activity" element={<Activity />} />
        <Route path="account" element={<Account />} />
        {toHome}
      </Routes>
    </Layout>
  )
}
