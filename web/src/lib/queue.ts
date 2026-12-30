import { db, markKeyOf, sessionKeyOf, type LocalMark, type QueueItem } from './db'
import type { Mark, OfflineBundle, Operation, OperationResult } from './types'

const tables = [db.sessions, db.marks, db.queue]

function newItem(mark: LocalMark, status: Mark, baseVersion: number): Omit<QueueItem, 'seq'> {
  return {
    operationId: crypto.randomUUID(),
    userId: mark.userId,
    markKey: mark.key,
    sessionKey: mark.sessionKey,
    sessionId: mark.sessionKey.slice(mark.userId.length + 1),
    studentId: mark.studentId,
    status,
    baseVersion,
    recordedAt: new Date().toISOString(),
    state: 'waiting',
  }
}

/** Save what the teacher tapped. Works with or without internet. */
export function setMark(markKey: string, status: Mark): Promise<void> {
  return db.transaction('rw', tables, async () => {
    const mark = await db.marks.get(markKey)
    if (!mark) return

    const items = await db.queue.where({ markKey }).sortBy('seq')
    if (items.some((item) => item.state === 'conflict')) return

    const sent = items.find((item) => item.state === 'sent')
    const waiting = items.find((item) => item.state === 'waiting')
    const rejected = items.filter((item) => item.state === 'rejected')
    await db.queue.bulkDelete(rejected.map((item) => item.seq))

    // Back to what the server has (or is about to have): nothing to send.
    if (status === (sent ? sent.status : mark.status)) {
      if (waiting) await db.queue.delete(waiting.seq)
      return
    }

    if (waiting) {
      await db.queue.update(waiting.seq, {
        status,
        recordedAt: new Date().toISOString(),
      })
      return
    }

    await db.queue.add(newItem(mark, status, mark.version))
  })
}

/**
 * Mark many students at once. It is one transaction, so a tap that comes
 * right after it always wins and is never overwritten.
 */
export function setMarks(markKeys: string[], status: Mark): Promise<void> {
  return db.transaction('rw', tables, async () => {
    for (const key of markKeys) await setMark(key, status)
  })
}

/** Take the next changes to send: only one for each student and class. */
export function takeBatch(userId: string, limit = 100): Promise<Operation[]> {
  return db.transaction('rw', tables, async () => {
    const items = await db.queue.where({ userId }).sortBy('seq')
    const first = new Map<string, QueueItem>()

    for (const item of items) {
      if (!first.has(item.markKey)) first.set(item.markKey, item)
    }

    const batch = [...first.values()]
      .filter((item) => item.state === 'waiting' || item.state === 'sent')
      .slice(0, limit)

    // From now on these items are frozen. If the answer gets lost,
    // we send exactly the same thing again with the same operation id.
    for (const item of batch) {
      await db.queue.update(item.seq, { state: 'sent' })
    }

    return batch.map((item) => ({
      operation_id: item.operationId,
      session_id: item.sessionId,
      student_id: item.studentId,
      status: item.status,
      base_version: item.baseVersion,
      recorded_at: item.recordedAt,
    }))
  })
}

/** Update this device with the server's answers. */
export function applyResults(results: OperationResult[]): Promise<void> {
  return db.transaction('rw', tables, async () => {
    for (const result of results) {
      const item = await db.queue.get({ operationId: result.operation_id })
      if (!item) continue

      // A newer tap made while this one was on its way.
      const later = (await db.queue.where({ markKey: item.markKey }).sortBy('seq'))
        .find((other) => other.seq > item.seq)

      const mark = await db.marks.get(item.markKey)

      if (result.result !== 'rejected' && mark && result.server_version >= mark.version) {
        await db.marks.update(mark.key, {
          status: result.server_status,
          version: result.server_version,
        })
      }

      if (result.result === 'accepted') {
        await db.queue.delete(item.seq)

        if (later?.status === result.server_status) {
          await db.queue.delete(later.seq)
        } else if (later) {
          await db.queue.update(later.seq, { baseVersion: result.server_version })
        }
        continue
      }

      // Keep only the teacher's latest choice, and show the problem once.
      const status = later?.status ?? item.status
      if (later) await db.queue.delete(later.seq)

      if (result.result === 'conflict' && status === result.server_status) {
        await db.queue.delete(item.seq)
        continue
      }

      await db.queue.update(item.seq, {
        status,
        state: result.result,
        baseVersion: result.server_version,
        serverStatus: result.server_status,
        message: result.message ?? 'The server refused this change',
      })
    }
  })
}

/** Solve a conflict. Keeping yours sends it again on top of the server's version. */
export function resolveConflict(seq: number, keepMine: boolean): Promise<void> {
  return db.transaction('rw', tables, async () => {
    const item = await db.queue.get(seq)
    if (item?.state !== 'conflict') return

    await db.queue.delete(seq)

    const mark = await db.marks.get(item.markKey)
    if (keepMine && mark) {
      await db.queue.add(newItem(mark, item.status, item.baseVersion))
    }
  })
}

/** Try a refused change again, for example after an admin reopened the class. */
export function retryRejected(seq: number): Promise<void> {
  return db.transaction('rw', tables, async () => {
    const item = await db.queue.get(seq)
    if (item?.state !== 'rejected') return

    await db.queue.delete(seq)

    const mark = await db.marks.get(item.markKey)
    if (mark && mark.status !== item.status) {
      await db.queue.add(newItem(mark, item.status, mark.version))
    }
  })
}

export async function discardRejected(seq: number): Promise<void> {
  const item = await db.queue.get(seq)
  if (item?.state === 'rejected') await db.queue.delete(seq)
}

/** Replace the saved classes, but never touch changes that are not synced. */
export function saveBundle(userId: string, bundle: OfflineBundle): Promise<void> {
  return db.transaction('rw', tables, async () => {
    const queue = await db.queue.where({ userId }).toArray()
    const busySessions = new Set(queue.map((item) => item.sessionKey))
    const busyMarks = new Set(queue.map((item) => item.markKey))

    await db.sessions.where({ userId }).filter((row) => !busySessions.has(row.key)).delete()
    await db.marks.where({ userId }).filter((row) => !busyMarks.has(row.key)).delete()

    await db.sessions.bulkPut(
      bundle.sessions.map(({ roster: _roster, ...session }) => ({
        ...session,
        key: sessionKeyOf(userId, session.id),
        userId,
      })),
    )

    await db.marks.bulkPut(
      bundle.sessions.flatMap((session) =>
        session.roster.map((entry) => ({
          key: markKeyOf(userId, session.id, entry.student_id),
          userId,
          sessionKey: sessionKeyOf(userId, session.id),
          studentId: entry.student_id,
          rollNumber: entry.roll_number,
          fullName: entry.full_name,
          status: entry.status,
          version: entry.version,
        })),
      ),
    )
  })
}

/** On logout: remove student names from this device, except unsynced work. */
export function clearSyncedData(userId: string): Promise<void> {
  return saveBundle(userId, { generated_at: '', sessions: [] })
}
