export interface RoleRequest {
  id: number
  user_id: number
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  rejection_reason: string | null
  created_at: string
  reviewed_at: string | null
}
