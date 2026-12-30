import { useRef, useState, type ReactNode } from 'react'

export function Field({ label, hint, children }: {
  label: string; hint?: string; children: ReactNode
}) {
  return (
    <label className="block">
      <span className="font-medium">{label}</span>
      {children}
      {hint && <span className="block text-sm text-pencil">{hint}</span>}
    </label>
  )
}

export function Notice({ tone = 'info', children }: {
  tone?: 'info' | 'error'; children: ReactNode
}) {
  const color = tone === 'error' ? 'border-margin text-margin' : 'border-ink text-ink'
  return (
    <p role={tone === 'error' ? 'alert' : 'status'} className={`border-l-4 bg-white px-3 py-2 ${color}`}>
      {children}
    </p>
  )
}

/** Shows loading and error text until the data is there. */
export function Loaded<T>({ result, children }: {
  result: { data?: T; error?: string; reload: () => void }
  children: (data: T) => ReactNode
}) {
  return (
    <>
      {result.error && (
        <div className="space-y-2">
          <Notice tone="error">{result.error}</Notice>
          <button className="button-quiet" onClick={result.reload}>Try again</button>
        </div>
      )}
      {result.data !== undefined ? children(result.data) : !result.error && <p className="text-pencil">Loading</p>}
    </>
  )
}

/** A form that shows the server's error, and clears itself after success. */
export function ActionForm({ button, onSubmit, children, className = 'max-w-md space-y-4', keepValues }: {
  button: string
  onSubmit: (values: Record<string, string>, form: FormData) => Promise<string | void>
  children: ReactNode
  className?: string
  keepValues?: boolean
}) {
  const ref = useRef<HTMLFormElement>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ tone: 'info' | 'error'; text: string } | null>(null)

  return (
    <form
      ref={ref}
      className={className}
      onSubmit={async (event) => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        const values: Record<string, string> = {}
        form.forEach((value, key) => { if (typeof value === 'string') values[key] = value })

        setBusy(true)
        setMessage(null)
        try {
          const text = await onSubmit(values, form)
          if (text) setMessage({ tone: 'info', text })
          if (!keepValues) ref.current?.reset()
        } catch (error) {
          setMessage({ tone: 'error', text: (error as Error).message })
        } finally {
          setBusy(false)
        }
      }}
    >
      {children}
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      <button className="button" disabled={busy}>{button}</button>
    </form>
  )
}

export function Select({ name, options, placeholder, required = true, ...rest }: {
  name?: string
  options: { value: string; label: string }[]
  placeholder: string
  required?: boolean
  value?: string
  onChange?: (value: string) => void
}) {
  const controlled = rest.onChange
    ? { value: rest.value, onChange: (event: { target: { value: string } }) => rest.onChange!(event.target.value) }
    : { defaultValue: '' }

  return (
    <select name={name} required={required} className="field" {...controlled}>
      <option value="">{placeholder}</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>{option.label}</option>
      ))}
    </select>
  )
}

/** Extra forms stay closed until somebody needs them. */
export function Reveal({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="border-b border-rule py-3">
      <summary className="cursor-pointer font-medium text-ink">{title}</summary>
      <div className="pt-4 pb-2">{children}</div>
    </details>
  )
}
