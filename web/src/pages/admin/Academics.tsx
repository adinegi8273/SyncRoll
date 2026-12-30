import { useState } from 'react'
import { ActionForm, Field, Loaded, Notice, Reveal, Select } from '../../components/ui'
import type { Department, Section, Student, Subject, Term } from '../../lib/types'
import { useApi, useSend } from '../../lib/useApi'

export function Academics() {
  const departments = useApi<Department[]>('/departments')
  const terms = useApi<Term[]>('/terms')
  const subjects = useApi<Subject[]>('/subjects')
  const sections = useApi<Section[]>('/sections')
  const send = useSend()

  const codeOf = (id: string) => departments.data?.find((item) => item.id === id)?.code ?? ''
  const termOf = (id: string) => terms.data?.find((item) => item.id === id)?.name ?? ''
  const departmentSelect = (
    <Field label="Department">
      <Select name="department_id" placeholder="Choose a department"
        options={departments.data?.map((item) => ({ value: item.id, label: `${item.code} ${item.name}` })) ?? []} />
    </Field>
  )
  const create = (path: string, reload: () => void) => async (values: Record<string, string>) => {
    await send('POST', path, values)
    reload()
    return `${values.name} added`
  }

  return (
    <>
      <div>
        <h1>Academics</h1>
        <p>Set these up in order: departments, terms, subjects, then sections.</p>
      </div>

      <section>
        <h2>Departments</h2>
        <Loaded result={departments}>{(list) => <NameList rows={list.map((item) => [item.id, item.code, item.name])} />}</Loaded>
        <Reveal title="Add a department">
          <ActionForm button="Add department" onSubmit={create('/departments', departments.reload)}>
            <Field label="Name"><input name="name" required className="field" /></Field>
            <Field label="Code"><input name="code" required maxLength={20} className="field" /></Field>
          </ActionForm>
        </Reveal>
      </section>

      <section>
        <h2>Terms</h2>
        <Loaded result={terms}>{(list) => <NameList rows={list.map((item) => [item.id, item.name, `${item.start_date} to ${item.end_date}`])} />}</Loaded>
        <Reveal title="Add a term">
          <ActionForm button="Add term" onSubmit={create('/terms', terms.reload)}>
            <Field label="Name"><input name="name" required className="field" /></Field>
            <Field label="First day"><input name="start_date" type="date" required className="field" /></Field>
            <Field label="Last day"><input name="end_date" type="date" required className="field" /></Field>
          </ActionForm>
        </Reveal>
      </section>

      <section>
        <h2>Subjects</h2>
        <Loaded result={subjects}>{(list) => <NameList rows={list.map((item) => [item.id, item.subject_code, item.name])} />}</Loaded>
        <Reveal title="Add a subject">
          <ActionForm button="Add subject" onSubmit={create('/subjects', subjects.reload)}>
            {departmentSelect}
            <Field label="Name"><input name="name" required className="field" /></Field>
            <Field label="Subject code"><input name="subject_code" required maxLength={30} className="field" /></Field>
          </ActionForm>
        </Reveal>
      </section>

      <section>
        <h2>Sections</h2>
        <Loaded result={sections}>{(list) => (
          <NameList rows={list.map((item) => [item.id, item.name, `${codeOf(item.department_id)}, ${termOf(item.term_id)}`])} />
        )}</Loaded>
        <Reveal title="Add a section">
          <ActionForm button="Add section" onSubmit={create('/sections', sections.reload)}>
            {departmentSelect}
            <Field label="Term">
              <Select name="term_id" placeholder="Choose a term" options={terms.data?.map((item) => ({ value: item.id, label: item.name })) ?? []} />
            </Field>
            <Field label="Section name"><input name="name" required maxLength={50} className="field" /></Field>
          </ActionForm>
        </Reveal>
        <Reveal title="Students in a section"><SectionStudents sections={sections.data ?? []} /></Reveal>
      </section>
    </>
  )
}

function NameList({ rows }: { rows: string[][] }) {
  if (rows.length === 0) return <p>None yet.</p>
  return (
    <ul className="ruled">
      {rows.map(([id, name, detail]) => (
        <li key={id} className="flex flex-wrap gap-x-4 py-2">
          <span className="min-w-36 font-medium">{name}</span><span>{detail}</span>
        </li>
      ))}
    </ul>
  )
}

function SectionStudents({ sections }: { sections: Section[] }) {
  const [sectionId, setSectionId] = useState('')
  const [error, setError] = useState('')
  const enrolled = useApi<Student[]>(sectionId ? `/sections/${sectionId}/students` : null)
  const students = useApi<Student[]>('/students?limit=500')
  const send = useSend()

  const remove = async (student: Student) => {
    if (!window.confirm(`Remove ${student.full_name} from this section? Past attendance is kept.`)) return
    setError('')
    try {
      await send('DELETE', `/sections/${sectionId}/students/${student.id}`)
      enrolled.reload()
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  return (
    <div className="max-w-xl space-y-4">
      <Field label="Section">
        <Select placeholder="Choose a section" value={sectionId} onChange={setSectionId}
          options={sections.map((item) => ({ value: item.id, label: item.name }))} />
      </Field>
      {error && <Notice tone="error">{error}</Notice>}
      {sectionId && (
        <Loaded result={enrolled}>{(list) => (
          <>
            <ActionForm button="Enroll student" onSubmit={async ({ student_id }) => {
              await send('POST', `/sections/${sectionId}/students`, { student_ids: [student_id] })
              enrolled.reload()
            }}>
              <Field label="Add one student" hint="For a whole class, import a CSV file on the People page">
                <Select name="student_id" placeholder="Choose a student" options={(students.data ?? [])
                  .filter((item) => !list.some((other) => other.id === item.id))
                  .map((item) => ({ value: item.id, label: `${item.roll_number} ${item.full_name}` }))} />
              </Field>
            </ActionForm>
            <ul className="ruled">
              {list.map((student) => (
                <li key={student.id} className="flex items-center gap-4 py-1">
                  <span className="flex-1">{student.roll_number} {student.full_name}</span>
                  <button className="min-h-10 text-margin underline underline-offset-4" onClick={() => remove(student)}>Remove</button>
                </li>
              ))}
            </ul>
          </>
        )}</Loaded>
      )}
    </div>
  )
}
