import { ApiError, getJson, NetworkError, sendJson } from './api'
import { applyResults, saveBundle, takeBatch } from './queue'
import type { OfflineBundle, OperationResult } from './types'

export type SyncPhase = 'idle' | 'syncing' | 'offline' | 'server-down' | 'login-needed'

export interface SyncState {
  phase: SyncPhase
  lastSyncedAt: number | null
  error: string | null
}

const NORMAL_DELAY = 30_000
const MAX_DELAY = 60_000

/** 2s, 4s, 8s ... up to 60s, plus randomness so devices do not retry together. */
export function retryDelay(failures: number): number {
  return Math.min(1000 * 2 ** Math.min(failures, 6), MAX_DELAY) * (0.8 + Math.random() * 0.4)
}

/** Send everything that is waiting, then download the newest classes. */
export async function syncOnce(userId: string, token: string): Promise<void> {
  // Internet can work while our database is down, so ask the server first.
  await getJson('/health/ready', null)

  for (;;) {
    const operations = await takeBatch(userId)
    if (operations.length === 0) break

    let results: OperationResult[]
    try {
      const response = await sendJson<{ results: OperationResult[] }>(
        'POST', '/sync/attendance', token, { operations },
      )
      results = response.results
    } catch (error) {
      // These answers never get better by retrying. Show them to the teacher.
      if (error instanceof ApiError && [400, 403, 422].includes(error.status)) {
        results = operations.map((operation) => ({
          operation_id: operation.operation_id,
          result: 'rejected',
          message: error.message,
          server_status: null,
          server_version: 0,
        }))
      } else {
        throw error
      }
    }

    await applyResults(results)
  }

  await saveBundle(userId, await getJson<OfflineBundle>('/sync/bundle', token))
}

/** Decides WHEN to sync, and tells the screen what is happening. */
export class SyncManager {
  state: SyncState = { phase: 'idle', lastSyncedAt: null, error: null }

  private listeners = new Set<() => void>()
  private timer: ReturnType<typeof setTimeout> | undefined
  private failures = 0
  private running = false
  private runAgain = false
  private stopped = false

  constructor(private userId: string, private token: string) {}

  start = () => {
    this.stopped = false
    window.addEventListener('online', this.syncNow)
    window.addEventListener('offline', this.goOffline)
    document.addEventListener('visibilitychange', this.onVisible)
    void this.syncNow()
  }

  stop = () => {
    this.stopped = true
    clearTimeout(this.timer)
    window.removeEventListener('online', this.syncNow)
    window.removeEventListener('offline', this.goOffline)
    document.removeEventListener('visibilitychange', this.onVisible)
  }

  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => { this.listeners.delete(listener) }
  }

  getState = () => this.state

  /** Call after every tap. Waits a moment, so many taps go in one request. */
  syncSoon = () => {
    if (this.failures === 0) this.schedule(800)
  }

  syncNow = async () => {
    if (this.stopped) return
    if (this.running) {
      this.runAgain = true
      return
    }

    if (!navigator.onLine) {
      this.goOffline()
      return
    }

    this.running = true
    clearTimeout(this.timer)
    this.set({ phase: 'syncing' })

    try {
      // Only one browser tab may sync at a time.
      await navigator.locks.request('syncroll-sync', () => syncOnce(this.userId, this.token))
      this.failures = 0
      this.set({ phase: 'idle', lastSyncedAt: Date.now(), error: null })
    } catch (error) {
      this.failures += 1
      this.set({
        phase: this.phaseFor(error),
        error: error instanceof Error ? error.message : 'Sync failed',
      })
    } finally {
      this.running = false
    }

    if (this.runAgain) {
      this.runAgain = false
      this.schedule(this.failures ? retryDelay(this.failures) : 0)
    } else if (this.state.phase !== 'login-needed') {
      this.schedule(this.failures ? retryDelay(this.failures) : NORMAL_DELAY)
    }
  }

  private phaseFor(error: unknown): SyncPhase {
    if (error instanceof ApiError && error.status === 401) return 'login-needed'
    if (error instanceof NetworkError && !navigator.onLine) return 'offline'
    return 'server-down'
  }

  private schedule(delay: number) {
    if (this.stopped || this.state.phase === 'login-needed') return
    clearTimeout(this.timer)
    this.timer = setTimeout(this.syncNow, delay)
  }

  private goOffline = () => {
    clearTimeout(this.timer)
    this.set({ phase: 'offline', error: null })
  }

  private onVisible = () => {
    if (document.visibilityState === 'visible') void this.syncNow()
  }

  private set(change: Partial<SyncState>) {
    if (this.stopped) return
    this.state = { ...this.state, ...change }
    this.listeners.forEach((listener) => listener())
  }
}
