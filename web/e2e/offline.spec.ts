import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const PASSWORD = process.env.DEMO_PASSWORD ?? ''
const TEACHER = 'demo.teacher@example.com'

test.skip(!PASSWORD, 'Set DEMO_PASSWORD to the password printed by seed_demo')

async function teacherHeaders(request: APIRequestContext) {
  const login = await request.post('/api/v1/auth/login', { form: { username: TEACHER, password: PASSWORD } })
  return { Authorization: `Bearer ${(await login.json()).access_token}` }
}

/** Every test gets its own new class, so the tests can run many times. */
async function createClass(request: APIRequestContext): Promise<string> {
  const headers = await teacherHeaders(request)
  const [existing] = await (await request.get('/api/v1/class-sessions', { headers })).json()
  const created = await request.post('/api/v1/class-sessions', {
    headers,
    data: {
      subject_id: existing.subject_id,
      section_id: existing.section_id,
      starts_at: new Date().toISOString(),
    },
  })
  return (await created.json()).id
}

async function loginAsTeacher(page: Page) {
  await page.goto('')
  await page.getByLabel('Email').fill(TEACHER)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByText('Everything is synced')).toBeVisible()
  // Wait until the app files are saved for offline use.
  await page.evaluate(() => navigator.serviceWorker.ready)
}

const markOf = (page: Page, student: string, mark: string) =>
  page.getByRole('group', { name: `Attendance for ${student}` }).getByRole('button', { name: mark })

test('attendance marked offline survives a reload and syncs later', async ({ page, context, request }) => {
  const sessionId = await createClass(request)
  await loginAsTeacher(page)
  await context.setOffline(true)
  await page.reload()

  await expect(page.getByText('You are offline')).toBeVisible()
  await page.locator(`a[href$="/class/${sessionId}"]`).click()
  await page.getByRole('button', { name: 'Mark all 12 present' }).click()
  await markOf(page, 'Karan Mehra', 'Absent').click()
  await expect(markOf(page, 'Karan Mehra', 'Absent')).toHaveAttribute('data-ink', 'pencil')
  await expect(page.getByText('12 marks are saved on this device')).toBeVisible()

  await page.reload()
  await expect(markOf(page, 'Karan Mehra', 'Absent')).toHaveAttribute('data-ink', 'pencil')

  await context.setOffline(false)
  await expect(page.getByText('Everything is synced')).toBeVisible()
  await expect(markOf(page, 'Karan Mehra', 'Absent')).toHaveAttribute('data-ink', 'saved')
  await expect(page.locator('[data-ink="saved"][aria-pressed]')).toHaveCount(12)
})

test('the teacher decides when somebody else changed the same student', async ({ page, context, request }) => {
  const sessionId = await createClass(request)
  await loginAsTeacher(page)
  await context.setOffline(true)
  await page.locator(`a[href$="/class/${sessionId}"]`).click()
  await markOf(page, 'Meera Nautiyal', 'Present').click()

  // Meanwhile, a second device saves a different answer.
  const headers = await teacherHeaders(request)
  const bundle = await (await request.get('/api/v1/sync/bundle', { headers })).json()
  const session = bundle.sessions.find((item: { id: string }) => item.id === sessionId)
  const student = session.roster.find((item: { full_name: string }) => item.full_name === 'Meera Nautiyal')
  const saved = await request.post('/api/v1/sync/attendance', {
    headers,
    data: {
      operations: [{
        operation_id: crypto.randomUUID(), session_id: sessionId, student_id: student.student_id,
        status: 'absent', base_version: student.version, recorded_at: new Date().toISOString(),
      }],
    },
  })
  expect((await saved.json()).results[0].result).toBe('accepted')

  await context.setOffline(false)
  await expect(page.getByText('1 needs your decision')).toBeVisible()
  await page.getByRole('button', { name: 'Keep present' }).click()

  await expect(page.getByText('Everything is synced')).toBeVisible()
  await expect(markOf(page, 'Meera Nautiyal', 'Present')).toHaveAttribute('data-ink', 'saved')
})

test('a broken server is not the same as no internet', async ({ page }) => {
  await loginAsTeacher(page)
  await page.route('**/api/**', (route) => route.fulfill({ status: 503, json: {} }))

  await page.getByRole('button', { name: 'Sync now' }).click()
  await expect(page.getByText('The server is not reachable')).toBeVisible()

  await page.unroute('**/api/**')
  await expect(page.getByText('Everything is synced')).toBeVisible({ timeout: 10_000 })
})
