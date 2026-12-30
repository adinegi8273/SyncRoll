import { useEffect, useState } from 'react'
import { Loaded, Notice } from '../../components/ui'
import { dateTime } from '../../lib/format'
import type { OutboxItem } from '../../lib/types'
import { useApi, useSend } from '../../lib/useApi'

const LABELS: Record<OutboxItem['status'], string> = {
  pending: 'Waiting', processing: 'Sending', delivered: 'Delivered', failed: 'Refused by the ERP',
}

export function ErpQueue() {
  const [filter, setFilter] = useState<OutboxItem['status'] | ''>('')
  const summary = useApi<Record<OutboxItem['status'], number>>('/erp/summary')
  const items = useApi<OutboxItem[]>(`/erp/outbox?limit=50${filter && `&status=${filter}`}`)
  const send = useSend()
  const [error, setError] = useState('')

  const reload = () => { summary.reload(); items.reload() }

  useEffect(() => {
    const timer = setInterval(reload, 5000)
    return () => clearInterval(timer)
  })

  const retry = async (path: string) => {
    setError('')
    try {
      await send('POST', path)
      reload()
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  return (
    <>
      <div>
        <h1>ERP delivery</h1>
        <p>Every attendance change waits here until the college ERP confirms it.</p>
      </div>
      <Loaded result={summary}>{(counts) => (
        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter">
          {(['', 'pending', 'processing', 'delivered', 'failed'] as const).map((status) => (
            <button key={status} aria-pressed={filter === status} onClick={() => setFilter(status)}
              className={filter === status ? 'button' : 'button-quiet'}>
              {status ? `${LABELS[status]}: ${counts[status]}` : 'All'}
            </button>
          ))}
          {counts.pending + counts.failed > 0 && (
            <button className="button ml-auto" onClick={() => retry('/erp/retry-all')}>Send all again now</button>
          )}
        </div>
      )}</Loaded>
      {error && <Notice tone="error">{error}</Notice>}
      <Loaded result={items}>{(list) => list.length === 0 ? <p>Nothing here.</p> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Created</th><th>Student</th><th>Subject</th><th>Mark</th><th>State</th><th><span className="sr-only">Action</span></th></tr></thead>
            <tbody>
              {list.map((item) => (
                <tr key={item.id}>
                  <td className="whitespace-nowrap">{dateTime(item.created_at)}</td>
                  <td>{item.payload.roll_number}</td>
                  <td>{item.payload.subject_code}</td>
                  <td>{item.payload.status}</td>
                  <td>
                    <span className={item.status === 'failed' ? 'text-margin' : ''}>{LABELS[item.status]}</span>
                    {item.last_error && <span className="block text-sm text-pencil">{item.last_error}. Tried {item.retry_count + (item.status === 'failed' ? 1 : 0)} times</span>}
                  </td>
                  <td className="text-right">
                    {(item.status === 'failed' || item.status === 'pending') && (
                      <button className="font-medium text-ink underline underline-offset-4" onClick={() => retry(`/erp/outbox/${item.id}/retry`)}>Send again</button>
                    )}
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
