import { useState } from 'react'
import { Field, Loaded, Notice, Select } from '../components/ui'
import { request } from '../lib/api'
import { useAuth } from '../lib/auth'
import { percent } from '../lib/format'
import type { ClassSession, Section, SectionReport } from '../lib/types'
import { useApi } from '../lib/useApi'

export function Reports() {
  const { user, token } = useAuth()
  const isAdmin = user.role === 'admin'

  // Teachers choose from the sections they teach, admins from all sections.
  const all = useApi<Section[]>(isAdmin ? '/sections' : null)
  const classes = useApi<ClassSession[]>(isAdmin ? null : '/class-sessions')
  const options = isAdmin
    ? all.data?.map((item) => [item.id, item.name] as const)
    : classes.data?.map((item) => [item.section_id, item.section_name] as const)

  const [sectionId, setSectionId] = useState('')
  const [error, setError] = useState('')
  const report = useApi<SectionReport>(sectionId ? `/reports/sections/${sectionId}` : null)

  const download = async () => {
    setError('')
    try {
      const response = await request(`/reports/sections/${sectionId}/csv`, token)
      const link = document.createElement('a')
      link.href = URL.createObjectURL(await response.blob())
      link.download = `attendance-${report.data?.section_name ?? 'section'}.csv`
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  return (
    <>
      <h1>Attendance reports</h1>
      <Loaded result={{ data: options, error: all.error ?? classes.error, reload: isAdmin ? all.reload : classes.reload }}>
        {(list) => (
          <div className="max-w-md">
            <Field label="Section">
              <Select placeholder="Choose a section" value={sectionId} onChange={setSectionId}
                options={[...new Map(list)].map(([value, label]) => ({ value, label }))} />
            </Field>
          </div>
        )}
      </Loaded>
      {sectionId && (
        <Loaded result={report}>{(data) => {
          const short = data.students.filter((student) => student.shortage).length
          return (
            <section className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p>{short} of {data.students.length} students are below {data.minimum_percent}% in at least one subject.</p>
                <button className="button-quiet" onClick={download}>Download CSV</button>
              </div>
              {error && <Notice tone="error">{error}</Notice>}
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Roll number</th><th>Name</th><th>Overall</th><th>Subjects</th></tr></thead>
                  <tbody>
                    {data.students.map((student) => (
                      <tr key={student.student_id}>
                        <td className="tabular-nums">{student.roll_number}</td>
                        <td>{student.full_name}</td>
                        <td className="tabular-nums">{percent(student.percentage)}</td>
                        <td>
                          {student.subjects.map((subject) => (
                            <span key={subject.subject_id} className={`mr-4 inline-block tabular-nums ${subject.shortage ? 'font-bold text-margin' : ''}`}>
                              {subject.subject_code} {percent(subject.percentage)}{subject.shortage && ' (short)'}
                            </span>
                          ))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )
        }}</Loaded>
      )}
    </>
  )
}
