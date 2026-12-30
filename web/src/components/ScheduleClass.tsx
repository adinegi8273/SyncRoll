import { useApi, useSend } from '../lib/useApi'
import type { ClassSession, Faculty, Section, Subject } from '../lib/types'
import { ActionForm, Field, Loaded, Select } from './ui'

export function ScheduleClass({ faculty, onDone }: { faculty?: Faculty[]; onDone: () => void }) {
  const subjects = useApi<Subject[]>('/subjects')
  const sections = useApi<Section[]>('/sections')
  const send = useSend()

  return (
    <Loaded result={subjects}>{(subjectList) => (
      <Loaded result={sections}>{(sectionList) => (
        <ActionForm
          button="Schedule class"
          onSubmit={async (values) => {
            const start = new Date(values.starts_at)
            const end = new Date(start.getTime() + Number(values.minutes) * 60_000)
            await send<ClassSession>('POST', '/class-sessions', {
              faculty_id: values.faculty_id || null,
              subject_id: values.subject_id,
              section_id: values.section_id,
              starts_at: start.toISOString(),
              ends_at: end.toISOString(),
            })
            onDone()
            return 'Class scheduled'
          }}
        >
          {faculty && (
            <Field label="Teacher">
              <Select name="faculty_id" placeholder="Choose a teacher"
                options={faculty.map((item) => ({ value: item.id, label: item.full_name }))} />
            </Field>
          )}
          <Field label="Subject">
            <Select name="subject_id" placeholder="Choose a subject"
              options={subjectList.map((item) => ({ value: item.id, label: `${item.subject_code} ${item.name}` }))} />
          </Field>
          <Field label="Section">
            <Select name="section_id" placeholder="Choose a section"
              options={sectionList.map((item) => ({ value: item.id, label: item.name }))} />
          </Field>
          <Field label="Starts at">
            <input name="starts_at" type="datetime-local" required className="field" />
          </Field>
          <Field label="Length in minutes">
            <input name="minutes" type="number" min={5} max={480} defaultValue={60} required className="field" />
          </Field>
        </ActionForm>
      )}</Loaded>
    )}</Loaded>
  )
}
