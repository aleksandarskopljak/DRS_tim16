import api from './client'

import type { ApiError } from '../types/auth'
import type {
  TrailComment,
  CommentInput,
  CommentsResponse,
  CommentResponse,
} from '../types/comment'


function invalid(): never {
  throw {
    code: 'INVALID_RESPONSE',
    status: null,
    message: 'Neispravan odgovor servera.',
  } satisfies ApiError
}


function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value)
  )
}


function isValidId(value: unknown): value is number {
  return (
    typeof value === 'number' &&
    Number.isSafeInteger(value) &&
    value > 0 &&
    value <= 2147483647
  )
}


function validateComment(
  value: unknown
): TrailComment {
  if (!isRecord(value)) {
    invalid()
  }

  const {
    id,
    user_id,
    trail_id,
    content,
    author,
    created_at,
    updated_at,
  } = value

  if (
    !isValidId(id) ||
    !isValidId(user_id) ||
    !isValidId(trail_id) ||
    typeof content !== 'string' ||
    !content.trim() ||
    Array.from(content).length > 2000 ||
    typeof created_at !== 'string' ||
    typeof updated_at !== 'string' ||
    !Number.isFinite(Date.parse(created_at)) ||
    !Number.isFinite(Date.parse(updated_at))
  ) {
    invalid()
  }

  if (
    !isRecord(author) ||
    !isValidId(author.id) ||
    author.id !== user_id ||
    typeof author.first_name !== 'string' ||
    typeof author.last_name !== 'string'
  ) {
    invalid()
  }

  return {
    id,
    user_id,
    trail_id,
    content,
    author: {
      id: author.id,
      first_name: author.first_name,
      last_name: author.last_name,
    },
    created_at,
    updated_at,
  }
}


export async function getTrailComments(
  trailId: number
): Promise<CommentsResponse> {
  if (!isValidId(trailId)) {
    invalid()
  }

  const { data, status } = await api.get<unknown>(
    `/trails/${trailId}/comments`
  )

  if (
    status !== 200 ||
    !isRecord(data) ||
    !Array.isArray(data.comments)
  ) {
    invalid()
  }

  const comments = data.comments.map(validateComment)

  if (
    comments.some(
      comment => comment.trail_id !== trailId
    )
  ) {
    invalid()
  }

  return { comments }
}


export async function createComment(
  trailId: number,
  input: CommentInput
): Promise<CommentResponse> {
  if (!isValidId(trailId)) {
    invalid()
  }

  const { data, status } = await api.post<unknown>(
    `/trails/${trailId}/comments`,
    {
      content: input.content,
    }
  )

  if (status !== 201 || !isRecord(data)) {
    invalid()
  }

  const comment = validateComment(data.comment)

  if (comment.trail_id !== trailId) {
    invalid()
  }

  return { comment }
}


export async function updateComment(
  commentId: number,
  input: CommentInput
): Promise<CommentResponse> {
  if (!isValidId(commentId)) {
    invalid()
  }

  const { data, status } = await api.patch<unknown>(
    `/comments/${commentId}`,
    {
      content: input.content,
    }
  )

  if (status !== 200 || !isRecord(data)) {
    invalid()
  }

  const comment = validateComment(data.comment)

  if (comment.id !== commentId) {
    invalid()
  }

  return { comment }
}


export async function deleteComment(
  commentId: number
): Promise<void> {
  if (!isValidId(commentId)) {
    invalid()
  }

  const { status } = await api.delete(
    `/comments/${commentId}`
  )

  if (status !== 204) {
    invalid()
  }
}