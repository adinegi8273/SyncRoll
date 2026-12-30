import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { db } from '../lib/db'

export function Layout({ links, status, children }: {
  links: { to: string; label: string }[]
  status?: ReactNode
  children: ReactNode
}) {
  const { user, logout } = useAuth()

  const confirmLogout = async () => {
    const unsynced = await db.queue.where({ userId: user.id }).count()
    const question = `${unsynced} change(s) are not synced yet. They stay on this device, and only you can `
      + 'send them after you log in here again. Log out?'
    if (unsynced === 0 || window.confirm(question)) await logout()
  }

  return (
    <div className="min-h-dvh">
      <header className="bg-cover text-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
          <span className="text-xl font-bold">SyncRoll</span>
          <span className="ml-auto max-w-48 truncate text-sm sm:max-w-none">{user.email}</span>
          <button className="min-h-10 underline underline-offset-4" onClick={confirmLogout}>Log out</button>
        </div>
        <nav aria-label="Main" className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-3">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === '/'}
              className={({ isActive }) =>
                `rounded-t-sm px-3 py-2 font-medium whitespace-nowrap focus-visible:-outline-offset-4 ${
                  isActive ? 'bg-paper text-ink' : 'text-white hover:bg-cover-deep focus-visible:outline-white'
                }`}
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
      </header>
      {status}
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">{children}</main>
    </div>
  )
}
