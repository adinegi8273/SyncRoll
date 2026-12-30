import { useLiveQuery } from 'dexie-react-hooks'
import { Link, useParams } from 'react-router-dom'
import { Notice } from '../components/ui'
import { useAuth } from '../lib/auth'
import { db, sessionKeyOf } from '../lib/db'
import { day, markLabel, MARKS, time } from '../lib/format'
import { resolveConflict, setMarks } from '../lib/queue'
import type { Mark } from '../lib/types'
import { useSync } from '../lib/useSync'

export function Register() {
  const { user } = useAuth()
  const { syncSoon } = useSync()
  const sessionKey = sessionKeyOf(user.id, useParams().sessionId ?? '')

  const data = useLiveQuery(async () => {
    const [session, marks, queue] = await Promise.all([
      db.sessions.get(sessionKey),
      db.marks.where({ sessionKey }).sortBy('rollNumber'),
      db.queue.where({ sessionKey }).sortBy('seq'),
    ])
    // The newest change for a student is the one to show.
    const latest = new Map(queue.map((item) => [item.markKey, item]))
    return {
      session,
      rows: marks.map((mark) => {
        const change = latest.get(mark.key)
        return { mark, change, shown: change?.status ?? mark.status }
      }),
    }
  }, [sessionKey])

  if (!data) return null
  if (!data.session) {
    return <><Notice>This class is not saved on this device.</Notice><Link to="/" className="button-quiet">Back to classes</Link></>
  }

  const { session, rows } = data
  const locked = session.status === 'closed' || session.status === 'cancelled'
  const unmarked = rows.filter((row) => !row.shown)

  const choose = async (keys: string[], status: Mark) => {
    await setMarks(keys, status)
    syncSoon()
  }

  return (
    <>
      <div>
        <Link to="/" className="text-ink underline underline-offset-4">All classes</Link>
        <h1 className="mt-2">{session.subject_name}</h1>
        <p>{session.section_name}, {day(session.starts_at)} at {time(session.starts_at)}</p>
      </div>

      {locked && <Notice>This class is {session.status}, so attendance cannot be changed. Ask an administrator if this is wrong.</Notice>}

      <div className="sticky top-0 z-10 flex flex-wrap items-center gap-x-5 gap-y-2 border-b-2 border-margin bg-paper py-2">
        {MARKS.map((option) => (
          <span key={option.value} className="tabular-nums">
            <strong style={{ color: option.tone }}>{rows.filter((row) => row.shown === option.value).length}</strong>{' '}
            {option.label.toLowerCase()}
          </span>
        ))}
        {!locked && unmarked.length > 0 && (
          <button className="button-quiet ml-auto" onClick={() => choose(unmarked.map((row) => row.mark.key), 'present')}>
            Mark {unmarked.length === rows.length ? `all ${rows.length}` : `other ${unmarked.length}`} present
          </button>
        )}
      </div>

      <p className="flex flex-wrap items-center gap-x-5 gap-y-2 text-pencil">
        <span className="flex items-center gap-2">
          <span aria-hidden className="mark size-6! text-sm!" data-ink="pencil" style={{ '--tone': MARKS[0].tone } as object}>P</span>
          Saved on this device
        </span>
        <span className="flex items-center gap-2">
          <span aria-hidden className="mark size-6! text-sm!" data-ink="saved" style={{ '--tone': MARKS[0].tone } as object}>P</span>
          Synced to the server
        </span>
      </p>

      {rows.length === 0 && <p>No students are enrolled in this section yet.</p>}

      <ol className="ruled -mt-3">
        {rows.map(({ mark, change, shown }) => (
          <li key={mark.key} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2">
            <span className="min-w-40 flex-1 border-l-2 border-margin/60 pl-3">
              <span className="block text-lg leading-tight font-medium">{mark.fullName}</span>
              <span className="text-pencil tabular-nums">{mark.rollNumber}</span>
            </span>
            <span role="group" aria-label={`Attendance for ${mark.fullName}`} className="flex gap-1.5">
              {MARKS.map((option) => (
                <button
                  key={option.value}
                  className="mark"
                  style={{ '--tone': option.tone } as object}
                  data-ink={shown === option.value ? (change ? 'pencil' : 'saved') : undefined}
                  aria-label={option.label}
                  aria-pressed={shown === option.value}
                  title={option.label}
                  disabled={locked || change?.state === 'conflict'}
                  onClick={() => choose([mark.key], option.value)}
                >
                  {option.letter}
                </button>
              ))}
            </span>
            {change?.state === 'conflict' && (
              <ConflictChoice seq={change.seq} mine={change.status} server={change.serverStatus} onDone={syncSoon} />
            )}
            {change?.state === 'rejected' && <span className="w-full text-margin">Not saved: {change.message}</span>}
          </li>
        ))}
      </ol>
    </>
  )
}

export function ConflictChoice({ seq, mine, server, onDone }: {
  seq: number; mine: Mark; server?: Mark | null; onDone: () => void
}) {
  const choose = async (keepMine: boolean) => {
    await resolveConflict(seq, keepMine)
    onDone()
  }
  return (
    <span className="flex w-full flex-wrap items-center gap-3 text-margin">
      Someone else marked this student {markLabel(server).toLowerCase()}. You marked {markLabel(mine).toLowerCase()}.
      <button className="button-quiet" onClick={() => choose(true)}>Keep {markLabel(mine).toLowerCase()}</button>
      <button className="button-quiet" onClick={() => choose(false)}>Use {markLabel(server).toLowerCase()}</button>
    </span>
  )
}
