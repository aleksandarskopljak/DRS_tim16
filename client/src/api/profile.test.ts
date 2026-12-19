import {
    afterEach,
    expect,
    it,
} from 'vitest'

import {
    AxiosError,
    AxiosHeaders,
    type InternalAxiosRequestConfig,
} from 'axios'

import api from './client'

import {
    getUserProfile,
    updateUserProfile,
} from './profile'

import {
    clearToken,
    setToken,
} from '../services/token'

import type { UserProfile } from '../types/profile'


const originalAdapter = api.defaults.adapter

const profile: UserProfile = {
    id: 1,
    first_name: 'Ana',
    last_name: 'Ivic',
    email: 'ana@example.org',
    role: 'HIKER',
    date_of_birth: '2000-01-01',
    gender: 'FEMALE',
    country: 'Srbija',
    street: 'Glavna',
    street_number: '12',
    profile_image: null,
    created_at: '2026-12-01T10:00:00Z',
    updated_at: '2026-12-01T10:00:00Z',
}


function reply(
    config: InternalAxiosRequestConfig,
    data: unknown,
    status = 200
) {
    return {
        config,
        data,
        status,
        statusText: '',
        headers: new AxiosHeaders(),
    }
}


afterEach(() => {
    api.defaults.adapter = originalAdapter
    clearToken()
})


it('retrieves the authenticated user profile', async () => {

    setToken('profile-test-token')

    api.defaults.adapter = async config => {

        expect(config.url).toBe('/users/me')

        expect(config.method).toBe('get')

        expect(
            config.headers.get('Authorization')
        ).toBe('Bearer profile-test-token')

        return reply(config, { user: profile })
    }

    expect(await getUserProfile()).toEqual({
        user: profile,
    })
})


it('updates only allowed profile fields', async () => {

    const input = {
        first_name: 'Marija',
        role: 'ADMIN',
    }

    api.defaults.adapter = async config => {

        expect(config.url).toBe('/users/me')

        expect(config.method).toBe('patch')

        expect(JSON.parse(config.data)).toEqual({
            first_name: 'Marija',
        })

        return reply(config, {
            message: 'Profil je ažuriran.',
            user: {
                ...profile,
                first_name: 'Marija',
            },
        })
    }

    const result = await updateUserProfile(input)

    expect(result.user.first_name).toBe('Marija')
})


it('rejects an invalid profile role', async () => {

    api.defaults.adapter = async config =>
        reply(config, {
            user: {
                ...profile,
                role: 'ADMIN',
            },
        })

    await expect(
        getUserProfile()
    ).rejects.toMatchObject({
        code: 'INVALID_RESPONSE',
    })
})


it('rejects an invalid update response', async () => {

    api.defaults.adapter = async config =>
        reply(config, {
            message: '',
            user: profile,
        })

    await expect(
        updateUserProfile({
            first_name: 'Marija',
        })
    ).rejects.toMatchObject({
        code: 'INVALID_RESPONSE',
    })
})


it('handles an email conflict', async () => {

    api.defaults.adapter = async config => {

        throw new AxiosError(
            'Conflict',
            undefined,
            config,
            undefined,
            reply(
                config,
                {
                    error: {
                        code: 'EMAIL_ALREADY_EXISTS',
                        message: 'Email već postoji.',
                    },
                },
                409
            )
        )
    }

    await expect(
        updateUserProfile({
            email: 'existing@example.org',
        })
    ).rejects.toMatchObject({
        status: 409,
        code: 'EMAIL_ALREADY_EXISTS',
    })
})