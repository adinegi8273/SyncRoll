import Dexie, { type EntityTable, type Table } from 'dexie'
import type { ClassSession, Mark } from './types'

/*
 * Everything the teacher needs offline is stored in the browser.
 * Every row has a userId, so two teachers can share one computer
 * without seeing or sending each other's work.
 */

export interface LocalSession extends ClassSession {
  key: string // userId:sessionId
  userId: string
}

/** What the SERVER has for one student in one class. */
export interface LocalMark {
  key: string // userId:sessionId:studentId
  userId: string
  sessionKey: string
  studentId: string
  rollNumber: string
  fullName: string
  status: Mark | null
  version: number
}

/*
 * One change that the server has not confirmed yet.
 *
 * waiting   not sent yet, so it can still be edited
 * sent      sent at least once. It must not be edited, because
 *           the server may already have saved it
 * conflict  somebody else changed the record. The teacher must choose
 * rejected  the server refused it. The reason is in `message`
 */
export type QueueState = 'waiting' | 'sent' | 'conflict' | 'rejected'

export interface QueueItem {
  seq: number
  operationId: string
  userId: string
  markKey: string
  sessionKey: string
  sessionId: string
  studentId: string
  status: Mark
  baseVersion: number
  recordedAt: string
  state: QueueState
  message?: string
  serverStatus?: Mark | null
}

export const db = new Dexie('syncroll') as Dexie & {
  sessions: Table<LocalSession, string>
  marks: Table<LocalMark, string>
  queue: EntityTable<QueueItem, 'seq'>
}

db.version(1).stores({
  sessions: 'key, userId',
  marks: 'key, userId, sessionKey',
  queue: '++seq, &operationId, userId, markKey, sessionKey',
})

export const sessionKeyOf = (userId: string, sessionId: string) =>
  `${userId}:${sessionId}`

export const markKeyOf = (userId: string, sessionId: string, studentId: string) =>
  `${userId}:${sessionId}:${studentId}`
