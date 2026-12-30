import { useState } from 'react'
import { ScheduleClass } from '../../components/ScheduleClass'
import { Loaded, Notice, Reveal } from '../../components/ui'
import { dateTime } from '../../lib/format'
import type { ClassSession, Faculty, SessionStatus } from '../../lib/types'
import { useApi, useSend } from '../../lib/useApi'

const ACTIONS: Record<SessionStatus, { status: SessionStatus; label: string }[]> = {
  scheduled: [{ status: 'closed', label: 'Close' }, { status: 'cancelled', label: 'Cancel class' }],
  open: [{ status: 'closed', label: 'Close' }, { status: 'cancelled', label: 'Cancel class' }],
  closed: [{ status: 'open', label: 'Reopen' }],
  cancelled: [{ status: 'scheduled', label: 'Restore' }],
}

export function Schedule() {
  const classes = useApi<ClassSession[]>('/class-sessions')
  const faculty = useApi<Faculty[]>('/faculty')
  const send = useSend()
  const [error, setError] = useState('')

  const change = async (id: string, status: SessionStatus) => {
    setError('')
    try {
      await send('PATCH', `/class-sessions/${id}/status`, { status })
      classes.reload()
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  return (
    <>
      <div>
        <h1>Classes</h1>
        <p>Closing a class stops teachers from changing its attendance.</p>
      </div>
      <Reveal title="Schedule a class">
        <Loaded result={faculty}>{(list) => <ScheduleClass faculty={list} onDone={classes.reload} />}</Loaded>
      </Reveal>
      {error && <Notice tone="error">{error}</Notice>}
      <Loaded result={classes}>{(list) => list.length === 0 ? <p>No classes yet.</p> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Starts</th><th>Subject</th><th>Section</th><th>Teacher</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>
              {list.map((item) => (
                <tr key={item.id}>
                  <td className="whitespace-nowrap">{dateTime(item.starts_at)}</td>
                  <td>{item.subject_name}</td>
                  <td>{item.section_name}</td>
                  <td>{item.faculty_name}</td>
                  <td>{item.status}</td>
                  <td className="text-right whitespace-nowrap">
                    {ACTIONS[item.status].map((action) => (
                      <button key={action.status} className="ml-4 font-medium text-ink underline underline-offset-4" onClick={() => change(item.id, action.status)}>
                        {action.label}
                      </button>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}</Loaded>
    </>
  )
}
