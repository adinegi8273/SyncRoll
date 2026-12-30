import { useState } from 'react'
import { Loaded } from '../../components/ui'
import { dateTime } from '../../lib/format'
import type { AuditLog } from '../../lib/types'
import { useApi } from '../../lib/useApi'
import { Pager } from './People'

const PAGE = 50

/** "attendance.updated" becomes "Attendance updated" */
const readable = (action: string) => {
  const text = action.replace(/[._]/g, ' ')
  return text[0].toUpperCase() + text.slice(1)
}

const details = (data: Record<string, unknown> | null) =>
  Object.entries(data ?? {})
    .filter(([key]) => !key.endsWith('_id'))
    .map(([key, value]) => `${key.replaceAll('_', ' ')}: ${value}`)
    .join(', ')

export function Activity() {
  const [page, setPage] = useState(0)
  const logs = useApi<AuditLog[]>(`/audit-logs?limit=${PAGE}&offset=${page * PAGE}`)

  return (
    <>
      <h1>Activity</h1>
      <Loaded result={logs}>{(list) => (
        <>
          <div className="table-wrap">
            <table>
              <thead><tr><th>When</th><th>Who</th><th>What</th><th>Before</th><th>After</th></tr></thead>
              <tbody>
                {list.map((log) => (
                  <tr key={log.id}>
                    <td className="whitespace-nowrap">{dateTime(log.created_at)}</td>
                    <td>{log.actor_email}</td>
                    <td>{readable(log.action)}</td>
                    <td>{details(log.old_data)}</td>
                    <td>{details(log.new_data)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager page={page} setPage={setPage} full={list.length === PAGE} />
        </>
      )}</Loaded>
    </>
  )
}
