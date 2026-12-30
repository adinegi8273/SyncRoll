import { useState } from 'react'
import { ActionForm, Field, Loaded, Notice, Reveal, Select } from '../../components/ui'
import { request } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import type { Department, Faculty, Role, Section, Student, User } from '../../lib/types'
import { useApi, useSend } from '../../lib/useApi'

const PAGE = 100

export function People() {
  const [userPage, setUserPage] = useState(0)
  const [studentPage, setStudentPage] = useState(0)
  const users = useApi<User[]>(`/users?limit=${PAGE}&offset=${userPage * PAGE}`)
  const students = useApi<Student[]>(`/students?limit=${PAGE}&offset=${studentPage * PAGE}`)
  const faculty = useApi<Faculty[]>('/faculty')
  const departments = useApi<Department[]>('/departments')
  const sections = useApi<Section[]>('/sections')
  const { user: me, token } = useAuth()
  const send = useSend()
  const [error, setError] = useState('')

  const reload = () => { users.reload(); students.reload(); faculty.reload() }

  const changeStatus = async (user: User) => {
    setError('')
    try {
      await send('PATCH', `/users/${user.id}/status`, { is_active: !user.is_active })
      users.reload()
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  const departmentOptions = departments.data?.map((item) => ({ value: item.id, label: `${item.code} ${item.name}` })) ?? []
  const sectionOptions = sections.data?.map((item) => ({ value: item.id, label: item.name })) ?? []
  const nameOf = (user: User) =>
    faculty.data?.find((item) => item.user_id === user.id)?.full_name
    ?? students.data?.find((item) => item.user_id === user.id)?.full_name

  return (
    <>
      <h1>People</h1>
      <div className="border-t border-rule">
        <Reveal title="Create a login">
          <ActionForm button="Create login" onSubmit={async ({ email, password, role }) => {
            await send('POST', '/auth/register', { email, password, role })
            reload()
            return `Login created for ${email}`
          }}>
            <Field label="Email"><input name="email" type="email" required className="field" /></Field>
            <Field label="First password" hint="At least 15 characters. The person can change it later">
              <input name="password" type="password" autoComplete="new-password" minLength={15} maxLength={128} required className="field" />
            </Field>
            <Field label="Role">
              <Select name="role" placeholder="Choose a role" options={(['faculty', 'student', 'admin'] as Role[]).map((value) => ({ value, label: value }))} />
            </Field>
          </ActionForm>
        </Reveal>
        <Reveal title="Add a teacher profile">
          <ActionForm button="Add teacher" onSubmit={async (values) => {
            await send('POST', '/faculty', values)
            reload()
            return `${values.full_name} added`
          }}>
            <LoginSelect role="faculty" taken={faculty.data?.map((item) => item.user_id)} />
            <Field label="Full name"><input name="full_name" required className="field" /></Field>
            <Field label="Employee code"><input name="employee_code" required className="field" /></Field>
            <Field label="Department"><Select name="department_id" placeholder="Choose a department" options={departmentOptions} /></Field>
          </ActionForm>
        </Reveal>
        <Reveal title="Add a student">
          <ActionForm button="Add student" onSubmit={async (values) => {
            await send('POST', '/students', { ...values, user_id: values.user_id || null })
            reload()
            return `${values.full_name} added`
          }}>
            <Field label="Full name"><input name="full_name" required className="field" /></Field>
            <Field label="Roll number"><input name="roll_number" required className="field" /></Field>
            <Field label="Department"><Select name="department_id" placeholder="Choose a department" options={departmentOptions} /></Field>
            <LoginSelect role="student" optional taken={students.data?.flatMap((item) => item.user_id ?? [])} />
          </ActionForm>
        </Reveal>
        <Reveal title="Import students from a CSV file">
          <ActionForm button="Import students" onSubmit={async ({ section_id }, form) => {
            const upload = new FormData()
            upload.set('file', form.get('file')!)
            const query = section_id ? `?section_id=${section_id}` : ''
            const response = await request(`/students/import${query}`, token, { method: 'POST', body: upload })
            const result = await response.json()
            reload()
            return `${result.created} added, ${result.existing} already existed, ${result.enrolled} enrolled in the section`
          }}>
            <Field label="CSV file" hint="First line: roll_number, full_name, department_code">
              <input name="file" type="file" accept=".csv" required className="field" />
            </Field>
            <Field label="Enroll them in"><Select name="section_id" required={false} placeholder="No section" options={sectionOptions} /></Field>
          </ActionForm>
        </Reveal>
        <Reveal title="Link a student to a login">
          <ActionForm button="Link login" onSubmit={async ({ student_id, user_id }) => {
            await send('PATCH', `/students/${student_id}/account`, { user_id })
            reload()
            return 'Login linked'
          }}>
            <Field label="Student">
              <Select name="student_id" placeholder="Choose a student" options={(students.data ?? [])
                .filter((item) => !item.user_id)
                .map((item) => ({ value: item.id, label: `${item.roll_number} ${item.full_name}` }))} />
            </Field>
            <LoginSelect role="student" taken={students.data?.flatMap((item) => item.user_id ?? [])} />
          </ActionForm>
        </Reveal>
      </div>

      {error && <Notice tone="error">{error}</Notice>}

      <section className="space-y-3">
        <h2>Logins</h2>
        <Loaded result={users}>{(list) => (
          <>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Email</th><th>Name</th><th>Role</th><th>Status</th><th><span className="sr-only">Action</span></th></tr></thead>
                <tbody>
                  {list.map((user) => (
                    <tr key={user.id}>
                      <td>{user.email}</td>
                      <td>{nameOf(user) ?? <span className="text-pencil">{user.role === 'admin' ? 'Administrator' : 'No profile shown'}</span>}</td>
                      <td>{user.role}</td>
                      <td className={user.is_active ? '' : 'text-margin'}>{user.is_active ? 'Active' : 'Deactivated'}</td>
                      <td className="text-right">
                        {user.id !== me.id && (
                          <button className="font-medium text-ink underline underline-offset-4" onClick={() => changeStatus(user)}>
                            {user.is_active ? 'Deactivate' : 'Activate'}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={userPage} setPage={setUserPage} full={list.length === PAGE} />
          </>
        )}</Loaded>
      </section>

      <section className="space-y-3">
        <h2>Students</h2>
        <Loaded result={students}>{(list) => (
          <>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Roll number</th><th>Name</th><th>Login</th></tr></thead>
                <tbody>
                  {list.map((student) => (
                    <tr key={student.id}>
                      <td className="tabular-nums">{student.roll_number}</td>
                      <td>{student.full_name}</td>
                      <td>{student.user_id ? 'Linked' : <span className="text-pencil">None</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={studentPage} setPage={setStudentPage} full={list.length === PAGE} />
          </>
        )}</Loaded>
      </section>
    </>
  )
}

function LoginSelect({ role, taken = [], optional }: { role: Role; taken?: string[]; optional?: boolean }) {
  const users = useApi<User[]>(`/users?role=${role}&is_active=true&limit=${PAGE}`)
  return (
    <Field label={optional ? 'Login (can be added later)' : 'Login'}>
      <Select name="user_id" required={!optional} placeholder={optional ? 'No login yet' : 'Choose a login'}
        options={(users.data ?? []).filter((user) => !taken.includes(user.id)).map((user) => ({ value: user.id, label: user.email }))} />
    </Field>
  )
}

export function Pager({ page, setPage, full }: { page: number; setPage: (page: number) => void; full: boolean }) {
  if (page === 0 && !full) return null
  return (
    <div className="flex items-center gap-3">
      <button className="button-quiet" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page + 1}</span>
      <button className="button-quiet" disabled={!full} onClick={() => setPage(page + 1)}>Next</button>
    </div>
  )
}
