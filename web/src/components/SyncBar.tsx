import { Link } from 'react-router-dom'
import { useQueue, useSync } from '../lib/useSync'
import { useAuth } from '../lib/auth'
import { ActionForm, Field } from './ui'

/** Always answers one question: is my work safe on the server? */
export function SyncBar() {
  const { phase, syncNow } = useSync()
  const queue = useQueue() ?? []

  const problems = queue.filter((item) => item.state === 'conflict' || item.state === 'rejected').length
  const waiting = queue.length - problems
  const saved = `${waiting} ${waiting === 1 ? 'mark is' : 'marks are'} saved on this device`

  const text = {
    offline: waiting ? `You are offline. ${saved}` : 'You are offline. You can still mark attendance',
    'server-down': waiting ? `The server is not reachable. ${saved}` : 'The server is not reachable. You can still mark attendance',
    'login-needed': waiting ? `Log in again to sync. ${saved}` : 'Log in again to get new data',
    syncing: waiting ? `Syncing ${waiting}` : 'Checking for changes',
    idle: waiting ? `${saved}. Syncing soon` : 'Everything is synced',
  }[phase]

  return (
    <div className="border-b border-rule bg-white">
      <div className="mx-auto flex min-h-12 max-w-5xl flex-wrap items-center gap-x-4 px-4 py-1">
        <span
          aria-hidden
          className={`size-4 rounded-xs border-2 ${
            waiting || phase !== 'idle' ? 'border-dashed border-pencil' : 'border-ink bg-ink'
          }`}
        />
        <span role="status">{text}</span>
        {problems > 0 && (
          <Link to="/sync" className="font-medium text-margin underline underline-offset-4">
            {problems} {problems === 1 ? 'needs' : 'need'} your decision
          </Link>
        )}
        {phase !== 'login-needed' && phase !== 'syncing' && (
          <button className="ml-auto min-h-10 font-medium text-ink underline underline-offset-4" onClick={syncNow}>
            Sync now
          </button>
        )}
      </div>
      {phase === 'login-needed' && <LoginAgain />}
    </div>
  )
}

function LoginAgain() {
  const { user, login } = useAuth()
  return (
    <div className="mx-auto max-w-5xl px-4 pb-4">
      <ActionForm button="Log in" onSubmit={({ password }) => login(user.email, password)}>
        <Field label={`Password for ${user.email}`}>
          <input name="password" type="password" autoComplete="current-password" required className="field" />
        </Field>
      </ActionForm>
    </div>
  )
}
