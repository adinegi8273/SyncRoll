import type { ClassSession, Mark } from './types'

export const MARKS: { value: Mark; letter: string; label: string; tone: string }[] = [
  { value: 'present', letter: 'P', label: 'Present', tone: 'var(--color-ink)' },
  { value: 'absent', letter: 'A', label: 'Absent', tone: 'var(--color-margin)' },
  { value: 'late', letter: 'L', label: 'Late', tone: 'var(--color-late)' },
  { value: 'excused', letter: 'E', label: 'Excused', tone: 'var(--color-pencil)' },
]

export const markLabel = (mark: Mark | null | undefined) =>
  MARKS.find((item) => item.value === mark)?.label ?? 'Not marked'

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })

export const day = (iso: string) =>
  new Date(iso).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', {
    day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit',
  })

export const isToday = (iso: string) =>
  new Date(iso).toDateString() === new Date().toDateString()

export const className = (session: ClassSession) =>
  `${session.subject_name}, ${session.section_name}`

export const percent = (value: number | null) =>
  value === null ? 'No classes yet' : `${value}%`

/** How many classes in a row must be attended to reach the minimum. */
export function classesNeeded(attended: number, total: number, minimum: number): number {
  const target = minimum / 100
  if (total === 0 || attended / total >= target) return 0
  return Math.ceil((target * total - attended) / (1 - target) - 1e-9)
}
