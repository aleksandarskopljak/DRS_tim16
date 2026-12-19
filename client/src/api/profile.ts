import api from './client'

import type { ApiError } from '../types/auth'

import type {
    UserProfile,
    ProfileUpdate,
    ProfileResponse,
    ProfileMutationResponse,
} from '../types/profile'


function invalid(): never {

    throw {
        code: 'INVALID_RESPONSE',
        status: null,
        message: 'Neispravan odgovor servera.',
    } satisfies ApiError
}


function validateProfile(value: unknown): UserProfile {

    if (
        !value ||
        typeof value !== 'object' ||
        Array.isArray(value)
    ) {
        invalid()
    }

    const profile = value as UserProfile

    if (
        !Number.isSafeInteger(profile.id) ||
        profile.id <= 0 ||
        !['HIKER', 'AUTHOR'].includes(profile.role) ||
        !['MALE', 'FEMALE', 'OTHER'].includes(profile.gender)
    ) {
        invalid()
    }

    const fields = [
        profile.first_name,
        profile.last_name,
        profile.email,
        profile.date_of_birth,
        profile.country,
        profile.street,
        profile.street_number,
        profile.created_at,
        profile.updated_at,
    ]

    if (
        !fields.every(
            field =>
                typeof field === 'string' &&
                field.trim()
        )
    ) {
        invalid()
    }

    if (
        !/^\d{4}-\d{2}-\d{2}$/.test(profile.date_of_birth) ||
        !Number.isFinite(Date.parse(profile.created_at)) ||
        !Number.isFinite(Date.parse(profile.updated_at))
    ) {
        invalid()
    }

    if (
        profile.profile_image !== null &&
        profile.profile_image !==
            `/api/users/${profile.id}/profile-image`
    ) {
        invalid()
    }

    return profile
}


export async function getUserProfile(): Promise<ProfileResponse> {

    const { data, status } =
        await api.get<ProfileResponse>('/users/me')

    if (status !== 200 || !data) {
        invalid()
    }

    return {
        user: validateProfile(data.user),
    }
}


export async function updateUserProfile(
    input: ProfileUpdate
): Promise<ProfileMutationResponse> {

    const {
        first_name,
        last_name,
        email,
        date_of_birth,
        gender,
        country,
        street,
        street_number,
    } = input

    const { data, status } =
        await api.patch<ProfileMutationResponse>(
            '/users/me',
            {
                first_name,
                last_name,
                email,
                date_of_birth,
                gender,
                country,
                street,
                street_number,
            }
        )

    return mutation(data, status)
}

function mutation(data: ProfileMutationResponse, status: number) {

    if (
        status !== 200 ||
        typeof data?.message !== 'string' ||
        !data.message.trim()
    ) {
        invalid()
    }

    return {
        message: data.message,
        user: validateProfile(data.user),
    }
}

export function validImage(file: Blob) {
    return ['image/jpeg', 'image/png'].includes(file.type) &&
        file.size > 0 && file.size <= 5 * 1024 * 1024
}

export async function uploadImage(file: File) {
    if (!validImage(file)) invalid()
    const form = new FormData()
    form.append('image', file)
    const { data, status } = await api.post<ProfileMutationResponse>(
        '/users/me/profile-image', form, { headers: { 'Content-Type': undefined } }
    )
    const result = mutation(data, status)
    if (!result.user.profile_image) invalid()
    return result
}

export async function downloadImage(id: number) {
    if (!Number.isSafeInteger(id) || id <= 0) invalid()
    const { data, status } = await api.get<Blob>(
        `/users/${id}/profile-image`, { responseType: 'blob' }
    )
    if (status !== 200 || !(data instanceof Blob) || !validImage(data)) invalid()
    return data
}
