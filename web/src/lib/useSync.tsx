import { useLiveQuery } from 'dexie-react-hooks'
import { createContext, use, useEffect, useMemo, useSyncExternalStore, type ReactNode } from 'react'
import { useAuth } from './auth'
import { db } from './db'
import { SyncManager } from './sync'

const SyncContext = createContext<SyncManager | null>(null)

export function SyncProvider({ children }: { children: ReactNode }) {
  const { user, token } = useAuth()
  const manager = useMemo(() => new SyncManager(user.id, token), [user.id, token])

  useEffect(() => {
    // Ask the browser not to delete our data when the disk is almost full.
    void navigator.storage?.persist?.()
    manager.start()
    return manager.stop
  }, [manager])

  return <SyncContext value={manager}>{children}</SyncContext>
}

export function useSync() {
  const manager = use(SyncContext)
  if (!manager) throw new Error('useSync must be used inside SyncProvider')

  const state = useSyncExternalStore(manager.subscribe, manager.getState)
  return { ...state, syncNow: manager.syncNow, syncSoon: manager.syncSoon }
}

export function useQueue() {
  const { user } = useAuth()
  return useLiveQuery(() => db.queue.where({ userId: user.id }).sortBy('seq'), [user.id])
}
