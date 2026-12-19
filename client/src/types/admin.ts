import type { AuthUser } from './auth'
import type { RoleRequest } from './roleRequest'

export type AdminUser = Omit<AuthUser, 'profile_image'>
export type AdminRequest = RoleRequest & {
  reviewed_by_id: number | null
  user: Omit<AdminUser, 'created_at'>
}
export type Filter = '' | RoleRequest['status']
