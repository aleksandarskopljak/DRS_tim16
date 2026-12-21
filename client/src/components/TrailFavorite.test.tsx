import {
  afterEach,
  expect,
  it,
  vi,
} from 'vitest'

import {
  cleanup,
  fireEvent,
  render,
  screen,
} from '@testing-library/react'

import {
  AxiosError,
  AxiosHeaders,
  type InternalAxiosRequestConfig,
} from 'axios'

import { MemoryRouter } from 'react-router-dom'

import App from '../App'
import api from '../api/client'
import TrailFavorite from './TrailFavorite'

import { getFavoriteStatus } from '../api/favorites'
import { listFavoriteTrails } from '../api/trails'

import { AuthProvider } from '../context/AuthProvider'

import {
  clearToken,
  setToken,
  tokenRevision,
} from '../services/token'

import type { AuthUser, UserRole } from '../types/auth'
import type { Trail } from '../types/trail'


const originalAdapter = api.defaults.adapter

const TRAIL_ID = 7

const user: AuthUser = {
  id: 1,
  first_name: 'Test',
  last_name: 'Planinar',
  email: 'test@example.org',
  role: 'HIKER',
  profile_image: null,
  created_at: '2026-12-20T12:00:00Z',
}

const trail: Trail = {
  id: TRAIL_ID,
  name: 'Test staza',
  mountain_range: 'Fruška gora',
  trail_type: 'CIRCULAR',
  difficulty: 'MEDIUM',
  length_km: 8.5,
  elevation_gain_m: 350,
  highest_point_m: 539,
  highest_point_lat: 45.15,
  highest_point_lng: 19.71,
  recommended_season: 'SPRING',
  recommended_time_of_day: 'MORNING',
  estimated_duration_minutes: 179,
  max_group_size: 5,
  equipment: 'Planinarske cipele',
  route_description: 'Probna planinarska ruta.',
  is_marked: true,
  has_water_source: true,
  has_mountain_hut: false,
  kid_friendly: true,
  pet_friendly: true,
  image: null,
  author: {
    id: 2,
    first_name: 'Test',
    last_name: 'Autor',
  },
  created_at: '2026-12-20T12:00:00Z',
  updated_at: '2026-12-20T12:00:00Z',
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


function mountFavorite() {
  setToken('favorite-test-token')

  return render(
    <TrailFavorite
      trailId={TRAIL_ID}
      revision={tokenRevision()}
    />
  )
}


function mountPage(
  path: string,
  role: UserRole = 'HIKER'
) {
  setToken('favorite-test-token')

  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider
        verify={async () => ({
          user: { ...user, role },
        })}
      >
        <App />
      </AuthProvider>
    </MemoryRouter>
  )
}


afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = originalAdapter
  vi.restoreAllMocks()
})


it('loads the initial favorite status', async () => {
  api.defaults.adapter = async config => {
    expect(config.method).toBe('get')

    expect(config.url).toBe(
      '/trails/7/favorite'
    )

    expect(
      config.headers.get('Authorization')
    ).toBe('Bearer favorite-test-token')

    return reply(config, {
      trail_id: TRAIL_ID,
      is_favorite: false,
    })
  }

  mountFavorite()

  await screen.findByRole(
    'button',
    { name: 'Dodaj u omiljene' }
  )

  expect(
    screen.queryByRole(
      'button',
      { name: 'Ukloni iz omiljenih' }
    )
  ).toBeNull()
})


it.each([200, 201])(
  'adds a trail to favorites with status %i',
  async status => {
    let posts = 0

    api.defaults.adapter = async config => {
      expect(config.url).toBe(
        '/trails/7/favorite'
      )

      if (config.method === 'get') {
        return reply(config, {
          trail_id: TRAIL_ID,
          is_favorite: false,
        })
      }

      expect(config.method).toBe('post')
      expect(JSON.parse(config.data)).toEqual({})

      posts++

      return reply(
        config,
        {
          trail_id: TRAIL_ID,
          is_favorite: true,
        },
        status
      )
    }

    mountFavorite()

    fireEvent.click(
      await screen.findByRole(
        'button',
        { name: 'Dodaj u omiljene' }
      )
    )

    await screen.findByText(
      'Staza je dodata u omiljene.'
    )

    expect(
      screen.getByRole(
        'button',
        { name: 'Ukloni iz omiljenih' }
      )
    ).toBeTruthy()

    expect(posts).toBe(1)
  }
)


it('removes a favorite trail from its detail view', async () => {
  let deletes = 0

  api.defaults.adapter = async config => {
    expect(config.url).toBe(
      '/trails/7/favorite'
    )

    if (config.method === 'get') {
      return reply(config, {
        trail_id: TRAIL_ID,
        is_favorite: true,
      })
    }

    expect(config.method).toBe('delete')

    deletes++

    return reply(config, '', 204)
  }

  mountFavorite()

  fireEvent.click(
    await screen.findByRole(
      'button',
      { name: 'Ukloni iz omiljenih' }
    )
  )

  await screen.findByText(
    'Staza je uklonjena iz omiljenih.'
  )

  expect(
    screen.getByRole(
      'button',
      { name: 'Dodaj u omiljene' }
    )
  ).toBeTruthy()

  expect(deletes).toBe(1)
})


it('rejects an invalid favorite status', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      trail_id: TRAIL_ID,
      is_favorite: 'true',
    })

  await expect(
    getFavoriteStatus(TRAIL_ID)
  ).rejects.toMatchObject({
    code: 'INVALID_RESPONSE',
  })
})


it('rejects an invalid favorites list', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      trails: [{ id: TRAIL_ID }],
    })

  await expect(
    listFavoriteTrails()
  ).rejects.toMatchObject({
    code: 'INVALID_RESPONSE',
  })
})


it('displays an empty favorites page', async () => {
  api.defaults.adapter = async config => {
    expect(config.method).toBe('get')

    expect(config.url).toBe(
      '/users/me/favorites'
    )

    return reply(config, {
      trails: [],
    })
  }

  mountPage('/favorites')

  await screen.findByText(
    'Još nemate omiljenih staza.'
  )

  expect(
    screen.getByText(
      'Broj omiljenih staza: 0'
    )
  ).toBeTruthy()

  expect(
    screen.getByRole(
      'link',
      { name: 'Pregledaj staze' }
    )
  ).toBeTruthy()
})


it('displays favorite trails and removes them without reloading', async () => {
  let deletes = 0

  api.defaults.adapter = async config => {
    if (config.method === 'get') {
      expect(config.url).toBe(
        '/users/me/favorites'
      )

      return reply(config, {
        trails: [trail],
      })
    }

    expect(config.method).toBe('delete')

    expect(config.url).toBe(
      '/trails/7/favorite'
    )

    deletes++

    return reply(config, '', 204)
  }

  mountPage('/favorites')

  expect(
    await screen.findByRole(
      'link',
      { name: trail.name }
    )
  ).toBeTruthy()

  expect(
    screen.getByText(
      'Broj omiljenih staza: 1'
    )
  ).toBeTruthy()

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: /Ukloni iz omiljenih/ }
    )
  )

  await screen.findByText(
    'Staza „Test staza“ je uklonjena iz omiljenih.'
  )

  expect(
    screen.queryByRole(
      'link',
      { name: trail.name }
    )
  ).toBeNull()

  expect(
    screen.getByText(
      'Broj omiljenih staza: 0'
    )
  ).toBeTruthy()

  expect(
    screen.getByText(
      'Još nemate omiljenih staza.'
    )
  ).toBeTruthy()

  expect(deletes).toBe(1)
})


it('allows retrying after a failed favorite status request', async () => {
  let requests = 0

  api.defaults.adapter = async config => {
    requests++

    if (requests === 1) {
      throw new AxiosError(
        'Service unavailable',
        undefined,
        config,
        undefined,
        reply(
          config,
          {
            error: {
              code: 'SERVICE_UNAVAILABLE',
              message: 'Servis je privremeno nedostupan.',
            },
          },
          503
        )
      )
    }

    return reply(config, {
      trail_id: TRAIL_ID,
      is_favorite: false,
    })
  }

  mountFavorite()

  await screen.findByText(
    'Servis je privremeno nedostupan.'
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Pokušaj ponovo' }
    )
  )

  await screen.findByRole(
    'button',
    { name: 'Dodaj u omiljene' }
  )

  expect(requests).toBe(2)
})


it('blocks administrator access to the favorites page', async () => {
  const adapter = vi.fn()

  api.defaults.adapter = adapter

  mountPage('/favorites', 'ADMIN')

  await screen.findByText(
    'Pristup nije dozvoljen'
  )

  expect(adapter).not.toHaveBeenCalled()
})


it('does not offer favorites controls on an own trail', async () => {
  const urls: string[] = []

  api.defaults.adapter = async config => {
    urls.push(config.url!)

    if (config.url === '/trails/7/ratings') {
      return reply(config, {
        trail_id: TRAIL_ID,
        average_rating: null,
        rating_count: 0,
        my_rating: null,
      })
    }

    if (config.url === '/trails/7/comments') {
      return reply(config, {
        comments: [],
      })
    }

    expect(config.url).toBe('/trails/7')

    return reply(config, {
      trail: {
        ...trail,
        author: {
          id: user.id,
          first_name: user.first_name,
          last_name: user.last_name,
        },
      },
    })
  }

  mountPage('/trails/7', 'AUTHOR')

  await screen.findByText(
    'Ne možete ocijeniti sopstvenu stazu.'
  )

  await screen.findByText(
    'Ne možete komentarisati sopstvenu stazu.'
  )

  expect(
    screen.queryByRole(
      'button',
      { name: /Dodaj u omiljene/ }
    )
  ).toBeNull()

  expect(
    screen.queryByRole(
      'button',
      { name: /Ukloni iz omiljenih/ }
    )
  ).toBeNull()

  expect(urls).not.toContain(
    '/trails/7/favorite'
  )
})


it('offers favorites controls on another authors trail', async () => {
  api.defaults.adapter = async config => {
    if (config.url === '/trails/7/ratings') {
      return reply(config, {
        trail_id: TRAIL_ID,
        average_rating: null,
        rating_count: 0,
        my_rating: null,
      })
    }

    if (config.url === '/trails/7/comments') {
      return reply(config, {
        comments: [],
      })
    }

    if (config.url === '/trails/7/favorite') {
      return reply(config, {
        trail_id: TRAIL_ID,
        is_favorite: false,
      })
    }

    expect(config.url).toBe('/trails/7')

    return reply(config, {
      trail,
    })
  }

  mountPage('/trails/7', 'AUTHOR')

  await screen.findByRole(
    'button',
    { name: 'Dodaj u omiljene' }
  )

  await screen.findByText(
    'Staza još uvijek nema ocjena.'
  )

  await screen.findByText(
    'Još uvijek nema komentara.'
  )

  expect(
    screen.queryByText('Izmijeni')
  ).toBeNull()

  expect(
    screen.queryByText('Obriši')
  ).toBeNull()
})