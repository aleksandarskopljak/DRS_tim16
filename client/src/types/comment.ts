export interface CommentAuthor {
  id: number
  first_name: string
  last_name: string
}

export interface TrailComment {
  id: number
  user_id: number
  trail_id: number
  content: string
  author: CommentAuthor
  created_at: string
  updated_at: string
}

export interface CommentInput {
  content: string
}

export interface CommentsResponse {
  comments: TrailComment[]
}

export interface CommentResponse {
  comment: TrailComment
}