import type {
    AuthUser,
    RegisterRequest,
} from './auth'

export type ProfileFields = Pick<
    RegisterRequest,
    | 'first_name'
    | 'last_name'
    | 'email'
    | 'date_of_birth'
    | 'gender'
    | 'country'
    | 'street'
    | 'street_number'
>

export type UserProfile = AuthUser & ProfileFields & {
    role: 'HIKER' | 'AUTHOR'
    updated_at: string
}

export type ProfileUpdate = Partial<ProfileFields>

export interface ProfileResponse {
    user: UserProfile
}

export interface ProfileMutationResponse extends ProfileResponse {
    message: string
}