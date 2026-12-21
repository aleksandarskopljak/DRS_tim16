export type RatingValue = 1 | 2 | 3 | 4 | 5

export interface RatingSummary {
  trail_id: number
  average_rating: number | null
  rating_count: number
  my_rating: RatingValue | null
}

export interface RatingInput {
  rating: RatingValue
}