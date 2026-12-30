export type Role = 'admin' | 'faculty' | 'student'
export type Mark = 'present' | 'absent' | 'late' | 'excused'
export type SessionStatus = 'scheduled' | 'open' | 'closed' | 'cancelled'

export interface User {
  id: string
  email: string
  role: Role
  is_active: boolean
}

export interface ClassSession {
  id: string
  faculty_id: string
  faculty_name: string
  subject_id: string
  subject_code: string
  subject_name: string
  section_id: string
  section_name: string
  starts_at: string
  ends_at: string | null
  status: SessionStatus
}

export interface RosterEntry {
  student_id: string
  roll_number: string
  full_name: string
  status: Mark | null
  version: number
}

export interface OfflineBundle {
  generated_at: string
  sessions: (ClassSession & { roster: RosterEntry[] })[]
}

export interface Operation {
  operation_id: string
  session_id: string
  student_id: string
  status: Mark
  base_version: number
  recorded_at: string
}

export interface OperationResult {
  operation_id: string
  result: 'accepted' | 'conflict' | 'rejected'
  message: string | null
  server_status: Mark | null
  server_version: number
}

export interface Department { id: string; name: string; code: string }
export interface Term { id: string; name: string; start_date: string; end_date: string }
export interface Subject { id: string; department_id: string; subject_code: string; name: string }
export interface Section { id: string; department_id: string; term_id: string; name: string }

export interface Faculty {
  id: string
  user_id: string
  department_id: string
  employee_code: string
  full_name: string
}

export interface Student {
  id: string
  user_id: string | null
  department_id: string
  roll_number: string
  full_name: string
}

export interface SubjectAttendance {
  subject_id: string
  subject_code: string
  subject_name: string
  present: number
  late: number
  absent: number
  excused: number
  percentage: number | null
  shortage: boolean
}

export interface StudentAttendance {
  student_id: string
  roll_number: string
  full_name: string
  percentage: number | null
  minimum_percent: number
  shortage: boolean
  subjects: SubjectAttendance[]
}

export interface SectionReport {
  section_name: string
  minimum_percent: number
  students: StudentAttendance[]
}

export interface OutboxItem {
  id: string
  payload: Record<string, string | number>
  status: 'pending' | 'processing' | 'delivered' | 'failed'
  retry_count: number
  next_retry_at: string | null
  last_error: string | null
  created_at: string
}

export interface AuditLog {
  id: string
  actor_email: string | null
  action: string
  entity_type: string
  old_data: Record<string, unknown> | null
  new_data: Record<string, unknown> | null
  created_at: string
}
