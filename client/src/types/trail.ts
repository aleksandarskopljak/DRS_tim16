export type TrailType = 'CIRCULAR' | 'ONE_WAY' | 'SUMMIT' | 'RIDGE' | 'RIVERSIDE'
export type TrailDifficulty = 'EASY' | 'MEDIUM' | 'HARD'
export type TrailSeason = 'SPRING' | 'SUMMER' | 'AUTUMN' | 'WINTER'
export type TimeOfDay = 'MORNING' | 'AFTERNOON' | 'EVENING' | 'NIGHT'

export const trailTypeLabels: Record<TrailType, string> = {
  CIRCULAR: 'Kružna', ONE_WAY: 'Jednosmjerna', SUMMIT: 'Uspon na vrh',
  RIDGE: 'Grebenska', RIVERSIDE: 'Uz rijeku',
}
export const difficultyLabels: Record<TrailDifficulty, string> = {
  EASY: 'Laka', MEDIUM: 'Srednja', HARD: 'Teška',
}
export const seasonLabels: Record<TrailSeason, string> = {
  SPRING: 'Proljeće', SUMMER: 'Ljeto', AUTUMN: 'Jesen', WINTER: 'Zima',
}
export const timeOfDayLabels: Record<TimeOfDay, string> = {
  MORNING: 'Jutro', AFTERNOON: 'Popodne', EVENING: 'Veče', NIGHT: 'Noć',
}

export const trailFlags = ['is_marked', 'has_water_source', 'has_mountain_hut',
  'kid_friendly', 'pet_friendly'] as const
export type TrailFlag = typeof trailFlags[number]
export const flagLabels: Record<TrailFlag, string> = {
  is_marked: 'Markirana staza', has_water_source: 'Izvor vode', has_mountain_hut: 'Planinarski dom',
  kid_friendly: 'Pogodna za djecu', pet_friendly: 'Pogodna za kućne ljubimce',
}

export interface TrailAuthor {
  id: number
  first_name: string
  last_name: string
}

export interface TrailSummary {
  id: number
  name: string
  mountain_range: string
  trail_type: TrailType
  difficulty: TrailDifficulty
  length_km: number
  elevation_gain_m: number
  estimated_duration_minutes: number
  image: string | null
  author: TrailAuthor
  created_at: string
}

export interface TrailInput extends Record<TrailFlag, boolean> {
  name: string
  mountain_range: string
  trail_type: TrailType
  difficulty: TrailDifficulty
  length_km: number
  elevation_gain_m: number
  estimated_duration_minutes: number
  highest_point_m: number
  highest_point_lat: number
  highest_point_lng: number
  recommended_season: TrailSeason
  recommended_time_of_day: TimeOfDay
  max_group_size: number
  equipment: string
  route_description: string
}

export type TrailField = keyof TrailInput
export type TrailUpdate = Partial<TrailInput>

export type Trail = TrailSummary & TrailInput & { updated_at: string }

export interface TrailMutationResponse {
  message: string
  trail: Trail
}
