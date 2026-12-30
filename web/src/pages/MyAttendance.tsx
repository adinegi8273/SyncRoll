import { Loaded, Notice } from '../components/ui'
import { classesNeeded, percent } from '../lib/format'
import type { StudentAttendance, SubjectAttendance } from '../lib/types'
import { useApi } from '../lib/useApi'

export function MyAttendance() {
  const report = useApi<StudentAttendance>('/students/me/attendance')

  return (
    <Loaded result={report}>{(data) => {
      const short = data.subjects.filter((subject) => subject.shortage)
      return (
        <>
          <div>
            <h1>{data.full_name}</h1>
            <p>Roll number {data.roll_number}. Overall attendance: {percent(data.percentage)}</p>
          </div>
          {short.length > 0 && (
            <Notice tone="error">
              You are below {data.minimum_percent}% in {short.map((subject) => subject.subject_name).join(' and ')}.
            </Notice>
          )}
          {data.subjects.length === 0 && <p>Your attendance appears here after your first class is marked.</p>}
          <ul className="ruled border-t border-rule">
            {data.subjects.map((subject) => (
              <SubjectRow key={subject.subject_id} subject={subject} minimum={data.minimum_percent} />
            ))}
          </ul>
          <p className="text-pencil">Late counts as attended. Excused classes are not counted.</p>
        </>
      )
    }}</Loaded>
  )
}

function SubjectRow({ subject, minimum }: { subject: SubjectAttendance; minimum: number }) {
  const attended = subject.present + subject.late
  const total = attended + subject.absent
  const needed = classesNeeded(attended, total, minimum)

  return (
    <li className="space-y-2 py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2>{subject.subject_name}</h2>
        <span className={`text-lg font-bold tabular-nums ${subject.shortage ? 'text-margin' : 'text-ink'}`}>
          {percent(subject.percentage)}
        </span>
      </div>
      <div className="relative h-3 bg-rule/60" aria-hidden>
        <div className={`h-full ${subject.shortage ? 'bg-margin' : 'bg-ink'}`} style={{ width: `${subject.percentage ?? 0}%` }} />
        <div className="absolute -inset-y-1 w-0.5 bg-body" style={{ left: `${minimum}%` }} />
      </div>
      <p>
        {attended} of {total} classes attended{subject.excused > 0 && `, ${subject.excused} excused`}.
        {needed > 0 && ` Attend the next ${needed === 1 ? 'class' : `${needed} classes`} to reach ${minimum}%.`}
      </p>
    </li>
  )
}
