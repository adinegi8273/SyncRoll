import { useLiveQuery } from 'dexie-react-hooks'
import { Link } from 'react-router-dom'
import { ScheduleClass } from '../components/ScheduleClass'
import { Reveal } from '../components/ui'
import { useAuth } from '../lib/auth'
import { db, type LocalSession } from '../lib/db'
import { day, isToday, time } from '../lib/format'
import { useSync } from '../lib/useSync'

export function Classes() {
  const { user } = useAuth()
  const { phase, syncNow, lastSyncedAt } = useSync()

  const data = useLiveQuery(async () => {
    const [sessions, marks, queue] = await Promise.all([
      db.sessions.where({ userId: user.id }).toArray(),
      db.marks.where({ userId: user.id }).toArray(),
      db.queue.where({ userId: user.id }).toArray(),
    ])
    const queued = new Set(queue.map((item) => item.markKey))
    const counts = new Map<string, { total: number; done: number; unsynced: number }>()

    for (const mark of marks) {
      const count = counts.get(mark.sessionKey) ?? { total: 0, done: 0, unsynced: 0 }
      count.total += 1
      if (mark.status || queued.has(mark.key)) count.done += 1
      if (queued.has(mark.key)) count.unsynced += 1
      counts.set(mark.sessionKey, count)
    }
    return { sessions, counts }
  }, [user.id])

  if (!data) return null

  const now = Date.now()
  const byTime = (a: LocalSession, b: LocalSession) => a.starts_at.localeCompare(b.starts_at)
  const today = data.sessions.filter((item) => isToday(item.starts_at)).sort(byTime)
  const others = data.sessions.filter((item) => !isToday(item.starts_at))
  const earlier = others.filter((item) => Date.parse(item.starts_at) < now).sort(byTime).reverse()
  const upcoming = others.filter((item) => Date.parse(item.starts_at) >= now).sort(byTime)

  const list = (sessions: LocalSession[], showDay: boolean) => (
    <ul className="ruled border-t border-rule">
      {sessions.map((session) => {
        const count = data.counts.get(session.key) ?? { total: 0, done: 0, unsynced: 0 }
        return (
          <li key={session.key}>
            <Link to={`/class/${session.id}`} className="flex flex-wrap items-baseline gap-x-4 py-3 hover:bg-white">
              <span className="w-20 font-medium text-margin tabular-nums">{time(session.starts_at)}</span>
              <span className="min-w-0 flex-1">
                <span className="block text-lg font-medium text-ink">{session.subject_name}</span>
                <span className="block">
                  {session.section_name}{showDay && `, ${day(session.starts_at)}`}
                </span>
              </span>
              <span className="text-right">
                {session.status === 'cancelled' ? 'Cancelled' : `${count.done} of ${count.total} marked`}
                {count.unsynced > 0 && <span className="block text-pencil">{count.unsynced} not synced</span>}
              </span>
            </Link>
          </li>
        )
      })}
    </ul>
  )

  return (
    <>
      <section className="space-y-3">
        <h1>Today's classes</h1>
        {today.length > 0 ? list(today, false) : (
          <p>{lastSyncedAt || data.sessions.length ? 'No classes today.' : 'Your classes appear here after the first sync.'}</p>
        )}
      </section>
      {upcoming.length > 0 && <section className="space-y-3"><h2>Coming up</h2>{list(upcoming, true)}</section>}
      {earlier.length > 0 && <section className="space-y-3"><h2>Earlier</h2>{list(earlier, true)}</section>}
      {phase === 'idle' && (
        <Reveal title="Schedule a class"><ScheduleClass onDone={() => void syncNow()} /></Reveal>
      )}
    </>
  )
}
