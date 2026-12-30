import { ActionForm, Field } from '../components/ui'
import { useSend } from '../lib/useApi'

export function Account() {
  const send = useSend()
  return (
    <>
      <h1>Change password</h1>
      <ActionForm
        button="Change password"
        onSubmit={async ({ current_password, new_password, repeat }) => {
          if (new_password !== repeat) throw new Error('The two new passwords are different')
          await send('POST', '/auth/change-password', { current_password, new_password })
          return 'Password changed'
        }}
      >
        <Field label="Current password">
          <input name="current_password" type="password" autoComplete="current-password" required className="field" />
        </Field>
        <Field label="New password" hint="At least 15 characters">
          <input name="new_password" type="password" autoComplete="new-password" minLength={15} maxLength={128} required className="field" />
        </Field>
        <Field label="New password again">
          <input name="repeat" type="password" autoComplete="new-password" required className="field" />
        </Field>
      </ActionForm>
    </>
  )
}
