import { useLiveQuery } from 'dexie-react-hooks'
import { useAuth } from '../lib/auth'
import { db } from '../lib/db'
import { className, dateTime, markLabel } from '../lib/format'
import { discardRejected, retryRejected } from '../lib/queue'
import { useSync } from '../lib/useSync'
import { ConflictChoice } from './Register'

export function SyncCenter() {
  const { user } = useAuth()
  const { lastSyncedAt, syncSoon } = useSync()

  const items = useLiveQuery(async () => {
    const queue = await db.queue.where({ userId: user.id }).sortBy('seq')
    return Promise.all(queue.map(async (item) => ({
      ...item,
      mark: await db.marks.get(item.markKey),
      session: await db.sessions.get(item.sessionKey),
    })))
  }, [user.id])

  if (!items) return null

  const problems = items.filter((item) => item.state === 'conflict' || item.state === 'rejected')
  const waiting = items.filter((item) => item.state === 'waiting' || item.state === 'sent')

  const describe = (item: (typeof items)[number]) => (
    <span className="block">
      <strong className="font-medium">{item.mark?.fullName ?? 'Student'}</strong> ({item.mark?.rollNumber}),{' '}
      {markLabel(item.status).toLowerCase()}
      <span className="block text-pencil">
        {item.session && `${className(item.session)}, ${dateTime(item.session.starts_at)}`}
      </span>
    </span>
  )

  return (
    <>
      <div>
        <h1>Sync</h1>
        <p>{lastSyncedAt ? `Last synced at ${new Date(lastSyncedAt).toLocaleTimeString('en-IN')}.` : 'Not synced yet since you opened the app.'}</p>
      </div>

      <section className="space-y-3">
        <h2>Needs your decision</h2>
        {problems.length === 0 && <p>Nothing to decide.</p>}
        <ul className="ruled">
          {problems.map((item) => (
            <li key={item.seq} className="space-y-2 py-3">
              {describe(item)}
              {item.state === 'conflict' ? (
                <ConflictChoice seq={item.seq} mine={item.status} server={item.serverStatus} onDone={syncSoon} />
              ) : (
                <span className="flex flex-wrap items-center gap-3 text-margin">
                  {item.message}
                  <button className="button-quiet" onClick={async () => { await retryRejected(item.seq); syncSoon() }}>Try again</button>
                  <button className="button-quiet" onClick={() => discardRejected(item.seq)}>Delete this change</button>
                </span>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="space-y-3">
        <h2>Waiting to sync ({waiting.length})</h2>
        {waiting.length === 0 && <p>All your marks are on the server.</p>}
        <ul className="ruled">{waiting.map((item) => <li key={item.seq} className="py-2">{describe(item)}</li>)}</ul>
      </section>
    </>
  )
}
