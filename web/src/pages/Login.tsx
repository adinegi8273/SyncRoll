import { useEffect, useState } from 'react'
import { ActionForm, Field, Notice } from '../components/ui'
import { getJson } from '../lib/api'

interface Demo {
  enabled: boolean
  password: string
  teacher_email: string
  student_email: string
}

export function Login({ login }: { login: (email: string, password: string) => Promise<void> }) {
  return (
    <main className="grid min-h-dvh md:grid-cols-[2fr_3fr]">
      <div className="flex items-end bg-cover p-6 text-white md:border-r-8 md:border-cover-deep md:p-10">
        <div className="space-y-2">
          <p className="text-4xl font-bold">SyncRoll</p>
          <p className="max-w-sm text-lg">
            The attendance register that keeps working when the internet or the ERP does not.
          </p>
        </div>
      </div>
      <div className="space-y-5 p-6 md:self-center md:p-16">
        <h1>Log in</h1>
        <ActionForm button="Log in" keepValues onSubmit={({ email, password }) => login(email, password)}>
          <Field label="Email">
            <input name="email" type="email" autoComplete="username" required className="field" />
          </Field>
          <Field label="Password">
            <input name="password" type="password" autoComplete="current-password" required className="field" />
          </Field>
        </ActionForm>
        <DemoButtons login={login} />
        <p className="text-pencil">No account? Ask your college administrator to create one.</p>
      </div>
    </main>
  )
}

/** Only a public demo shows these. Normal colleges never see them. */
function DemoButtons({ login }: { login: (email: string, password: string) => Promise<void> }) {
  const [demo, setDemo] = useState<Demo | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    getJson<Demo>('/auth/demo', null).then(setDemo).catch(() => setDemo(null))
  }, [])

  if (!demo?.enabled) return null

  const open = async (email: string) => {
    setBusy(true)
    setError('')
    try {
      await login(email, demo.password)
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  return (
    <section className="max-w-md space-y-3 border-t border-rule pt-5">
      <h2>Try the demo</h2>
      <p>The students are not real, and everyone shares the same demo data.</p>
      <div className="flex flex-wrap gap-3">
        <button className="button-quiet" disabled={busy} onClick={() => open(demo.teacher_email)}>Open as teacher</button>
        <button className="button-quiet" disabled={busy} onClick={() => open(demo.student_email)}>Open as student</button>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
    </section>
  )
}
