import 'fake-indexeddb/auto'
import { beforeEach, expect, test } from 'vitest'
import { db, markKeyOf } from './db'
import { applyResults, clearSyncedData, resolveConflict, saveBundle, setMark, setMarks, takeBatch } from './queue'
import type { Mark, OfflineBundle, OperationResult } from './types'

const USER = 'teacher'
const KEY = markKeyOf(USER, 'class1', 'student1')

const bundle = (status: Mark | null, version: number): OfflineBundle => ({
  generated_at: '',
  sessions: [{
    id: 'class1', faculty_id: 'f', faculty_name: 'F', subject_id: 's', subject_code: 'S',
    subject_name: 'S', section_id: 'x', section_name: 'X', starts_at: '2026-12-29T04:00:00Z',
    ends_at: null, status: 'scheduled',
    roster: [{ student_id: 'student1', roll_number: 'R1', full_name: 'A', status, version }],
  }],
})

const answer = (
  id: string, result: OperationResult['result'], status: Mark | null, version: number,
): OperationResult => ({
  operation_id: id, result, message: null, server_status: status, server_version: version,
})

beforeEach(async () => {
  await Promise.all([db.sessions.clear(), db.marks.clear(), db.queue.clear()])
  await saveBundle(USER, bundle(null, 0))
})

test('changing your mind before sending makes only one change', async () => {
  await setMark(KEY, 'present')
  await setMark(KEY, 'absent')

  const batch = await takeBatch(USER)
  expect(batch).toHaveLength(1)
  expect(batch[0]).toMatchObject({ status: 'absent', base_version: 0 })
})

test('going back to the saved mark removes the change', async () => {
  await saveBundle(USER, bundle('present', 1))
  await setMark(KEY, 'absent')
  await setMark(KEY, 'present')

  expect(await takeBatch(USER)).toEqual([])
})

test('a lost answer is retried with exactly the same operation', async () => {
  await setMark(KEY, 'present')

  const first = await takeBatch(USER)
  const second = await takeBatch(USER)
  expect(second).toEqual(first)
})

test('a tap during sending is sent afterwards on the new version', async () => {
  await setMark(KEY, 'present')
  const [first] = await takeBatch(USER)

  await setMark(KEY, 'late')
  expect(await takeBatch(USER)).toEqual([first])

  await applyResults([answer(first.operation_id, 'accepted', 'present', 1)])

  const [next] = await takeBatch(USER)
  expect(next).toMatchObject({ status: 'late', base_version: 1 })
  expect(next.operation_id).not.toBe(first.operation_id)
})

test('a conflict waits for the teacher, then keeps the chosen mark', async () => {
  await setMark(KEY, 'present')
  const [sent] = await takeBatch(USER)
  await applyResults([answer(sent.operation_id, 'conflict', 'absent', 4)])

  expect(await takeBatch(USER)).toEqual([])

  const [item] = await db.queue.toArray()
  expect(item).toMatchObject({ state: 'conflict', status: 'present', serverStatus: 'absent' })

  await resolveConflict(item.seq, true)
  const [resent] = await takeBatch(USER)
  expect(resent).toMatchObject({ status: 'present', base_version: 4 })
})

test('using the server mark clears the conflict', async () => {
  await setMark(KEY, 'present')
  const [sent] = await takeBatch(USER)
  await applyResults([answer(sent.operation_id, 'conflict', 'absent', 4)])

  const [item] = await db.queue.toArray()
  await resolveConflict(item.seq, false)

  expect(await db.queue.count()).toBe(0)
  expect(await db.marks.get(KEY)).toMatchObject({ status: 'absent', version: 4 })
})

test('new data from the server keeps the version the teacher saw', async () => {
  await setMark(KEY, 'present')
  await saveBundle(USER, bundle('absent', 3))

  // Still 0, so the server can notice the conflict.
  const [operation] = await takeBatch(USER)
  expect(operation.base_version).toBe(0)
})

test('logout keeps unsynced work and removes the rest', async () => {
  await clearSyncedData(USER)
  expect(await db.marks.count()).toBe(0)

  await saveBundle(USER, bundle(null, 0))
  await setMark(KEY, 'present')
  await clearSyncedData(USER)

  expect(await db.marks.count()).toBe(1)
  expect(await db.queue.count()).toBe(1)
})

test('another teacher on the same computer does not send this work', async () => {
  await setMark(KEY, 'present')
  expect(await takeBatch('someone-else')).toEqual([])
})

test('a tap right after "mark all present" is not overwritten', async () => {
  const roster = Array.from({ length: 40 }, (_, index) => ({
    student_id: `s${index}`, roll_number: `R${index}`, full_name: 'A', status: null, version: 0,
  }))
  await saveBundle(USER, { ...bundle(null, 0), sessions: [{ ...bundle(null, 0).sessions[0], roster }] })

  const keys = roster.map((entry) => markKeyOf(USER, 'class1', entry.student_id))
  await Promise.all([setMarks(keys, 'present'), setMark(keys[39], 'absent')])

  const last = await db.queue.where({ markKey: keys[39] }).toArray()
  expect(last.map((item) => item.status)).toEqual(['absent'])
})
