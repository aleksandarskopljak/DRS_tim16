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

import api from '../api/client'
import { getTrailRatings } from '../api/ratings'
import { getTrailComments } from '../api/comments'

import {
  clearToken,
  setToken,
  tokenRevision,
} from '../services/token'

import type { RatingSummary } from '../types/rating'
import type { TrailComment } from '../types/comment'

import TrailRating from './TrailRating'
import TrailComments from './TrailComments'


const originalAdapter = api.defaults.adapter

const TRAIL_ID = 1
const USER_ID = 2

const emptyRating: RatingSummary = {
  trail_id: TRAIL_ID,
  average_rating: null,
  rating_count: 0,
  my_rating: null,
}

const savedRating: RatingSummary = {
  trail_id: TRAIL_ID,
  average_rating: 4,
  rating_count: 1,
  my_rating: 4,
}

const ownComment: TrailComment = {
  id: 10,
  user_id: USER_ID,
  trail_id: TRAIL_ID,
  content: 'Odlična testna staza!',
  author: {
    id: USER_ID,
    first_name: 'Test',
    last_name: 'Planinar',
  },
  created_at: '2026-12-20T12:00:00Z',
  updated_at: '2026-12-20T12:00:00Z',
}

const otherComment: TrailComment = {
  ...ownComment,
  id: 11,
  user_id: 3,
  content: 'Komentar drugog korisnika.',
  author: {
    id: 3,
    first_name: 'Drugi',
    last_name: 'Planinar',
  },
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


function mountRating(owner = false) {
  setToken('interaction-test-token')

  return render(
    <TrailRating
      trailId={TRAIL_ID}
      owner={owner}
      revision={tokenRevision()}
    />
  )
}


function mountComments(owner = false) {
  setToken('interaction-test-token')

  return render(
    <TrailComments
      trailId={TRAIL_ID}
      userId={USER_ID}
      owner={owner}
      revision={tokenRevision()}
    />
  )
}


afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = originalAdapter
  vi.restoreAllMocks()
})


it('displays an empty rating summary', async () => {
  api.defaults.adapter = async config => {
    expect(config.url).toBe(
      '/trails/1/ratings'
    )

    expect(config.method).toBe('get')

    expect(
      config.headers.get('Authorization')
    ).toBe('Bearer interaction-test-token')

    return reply(config, emptyRating)
  }

  mountRating()

  await screen.findByText(
    'Staza još uvijek nema ocjena.'
  )

  expect(
    screen.getByText('Broj ocjena: 0')
  ).toBeTruthy()

  const button = screen.getByRole(
    'button',
    { name: 'Sačuvaj ocjenu' }
  ) as HTMLButtonElement

  expect(button.disabled).toBe(true)
})


it('creates a rating and updates its summary', async () => {
  let posts = 0

  api.defaults.adapter = async config => {
    expect(config.url).toBe(
      '/trails/1/ratings'
    )

    if (config.method === 'get') {
      return reply(config, emptyRating)
    }

    expect(config.method).toBe('post')
    expect(JSON.parse(config.data)).toEqual({
      rating: 4,
    })

    posts++

    return reply(config, savedRating, 201)
  }

  mountRating()

  fireEvent.click(
    await screen.findByRole(
      'button',
      { name: 'Ocjena 4 od 5' }
    )
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Sačuvaj ocjenu' }
    )
  )

  await screen.findByText(
    'Ocjena je uspješno sačuvana.'
  )

  expect(
    screen.getByText('Broj ocjena: 1')
  ).toBeTruthy()

  expect(
    screen.getByText('Vaša sačuvana ocjena: 4/5')
  ).toBeTruthy()

  expect(posts).toBe(1)
})


it('edits an existing rating without increasing the count', async () => {
  let patches = 0

  api.defaults.adapter = async config => {
    if (config.method === 'get') {
      return reply(config, savedRating)
    }

    expect(config.method).toBe('patch')

    expect(config.url).toBe(
      '/trails/1/ratings/me'
    )

    expect(JSON.parse(config.data)).toEqual({
      rating: 5,
    })

    patches++

    return reply(config, {
      ...savedRating,
      average_rating: 5,
      my_rating: 5,
    })
  }

  mountRating()

  await screen.findByText(
    'Vaša sačuvana ocjena: 4/5'
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Ocjena 5 od 5' }
    )
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Izmijeni ocjenu' }
    )
  )

  await screen.findByText(
    'Ocjena je uspješno izmijenjena.'
  )

  expect(
    screen.getByText('Broj ocjena: 1')
  ).toBeTruthy()

  expect(
    screen.getByText('Vaša sačuvana ocjena: 5/5')
  ).toBeTruthy()

  expect(patches).toBe(1)
})


it('does not offer rating controls to the trail owner', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      ...savedRating,
      my_rating: null,
    })

  mountRating(true)

  await screen.findByText(
    'Ne možete ocijeniti sopstvenu stazu.'
  )

  expect(
    screen.getByText('Broj ocjena: 1')
  ).toBeTruthy()

  expect(
    screen.queryByRole(
      'button',
      { name: 'Ocjena 5 od 5' }
    )
  ).toBeNull()

  expect(
    screen.queryByRole(
      'button',
      { name: 'Sačuvaj ocjenu' }
    )
  ).toBeNull()
})


it('rejects an invalid rating summary', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      ...savedRating,
      average_rating: 8,
    })

  await expect(
    getTrailRatings(TRAIL_ID)
  ).rejects.toMatchObject({
    code: 'INVALID_RESPONSE',
  })
})


it('displays an empty comments list', async () => {
  api.defaults.adapter = async config => {
    expect(config.method).toBe('get')

    expect(config.url).toBe(
      '/trails/1/comments'
    )

    return reply(config, {
      comments: [],
    })
  }

  mountComments()

  await screen.findByText(
    'Još uvijek nema komentara.'
  )

  expect(
    screen.getByRole(
      'heading',
      { name: 'Komentari (0)' }
    )
  ).toBeTruthy()

  const button = screen.getByRole(
    'button',
    { name: 'Objavi komentar' }
  ) as HTMLButtonElement

  expect(button.disabled).toBe(true)
})


it('publishes a comment and displays it immediately', async () => {
  let posts = 0

  api.defaults.adapter = async config => {
    if (config.method === 'get') {
      return reply(config, {
        comments: [],
      })
    }

    expect(config.method).toBe('post')

    expect(config.url).toBe(
      '/trails/1/comments'
    )

    expect(JSON.parse(config.data)).toEqual({
      content: ownComment.content,
    })

    posts++

    return reply(
      config,
      { comment: ownComment },
      201
    )
  }

  mountComments()

  const field = await screen.findByLabelText(
    'Napišite komentar'
  )

  fireEvent.change(field, {
    target: {
      value: ownComment.content,
    },
  })

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Objavi komentar' }
    )
  )

  await screen.findByText(
    'Komentar je uspješno objavljen.'
  )

  expect(
    screen.getByText(ownComment.content)
  ).toBeTruthy()

  expect(
    screen.getByRole(
      'heading',
      { name: 'Komentari (1)' }
    )
  ).toBeTruthy()

  expect(
    (field as HTMLTextAreaElement).value
  ).toBe('')

  expect(posts).toBe(1)
})


it('edits an existing comment', async () => {
  const updated = {
    ...ownComment,
    content: 'Izmijenjeni komentar.',
    updated_at: '2026-12-20T13:00:00Z',
  }

  api.defaults.adapter = async config => {
    if (config.method === 'get') {
      return reply(config, {
        comments: [ownComment],
      })
    }

    expect(config.method).toBe('patch')

    expect(config.url).toBe(
      '/comments/10'
    )

    expect(JSON.parse(config.data)).toEqual({
      content: updated.content,
    })

    return reply(config, {
      comment: updated,
    })
  }

  mountComments()

  fireEvent.click(
    await screen.findByRole(
      'button',
      { name: 'Izmijeni' }
    )
  )

  fireEvent.change(
    screen.getByLabelText(
      'Izmjena komentara'
    ),
    {
      target: {
        value: updated.content,
      },
    }
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Sačuvaj izmjene' }
    )
  )

  await screen.findByText(
    'Komentar je uspješno izmijenjen.'
  )

  expect(
    screen.getByText(updated.content)
  ).toBeTruthy()

  expect(
    screen.queryByText(ownComment.content)
  ).toBeNull()
})


it('deletes an existing comment after confirmation', async () => {
  vi.spyOn(window, 'confirm')
    .mockReturnValue(true)

  let deletes = 0

  api.defaults.adapter = async config => {
    if (config.method === 'get') {
      return reply(config, {
        comments: [ownComment],
      })
    }

    expect(config.method).toBe('delete')

    expect(config.url).toBe(
      '/comments/10'
    )

    deletes++

    return reply(config, '', 204)
  }

  mountComments()

  fireEvent.click(
    await screen.findByRole(
      'button',
      { name: 'Obriši' }
    )
  )

  await screen.findByText(
    'Komentar je uspješno obrisan.'
  )

  expect(
    screen.queryByText(ownComment.content)
  ).toBeNull()

  expect(
    screen.getByRole(
      'heading',
      { name: 'Komentari (0)' }
    )
  ).toBeTruthy()

  expect(deletes).toBe(1)
})


it('does not allow editing comments of another user', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      comments: [otherComment],
    })

  mountComments()

  await screen.findByText(
    otherComment.content
  )

  expect(
    screen.queryByRole(
      'button',
      { name: 'Izmijeni' }
    )
  ).toBeNull()

  expect(
    screen.queryByRole(
      'button',
      { name: 'Obriši' }
    )
  ).toBeNull()
})


it('lets the trail owner read comments without publishing', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      comments: [otherComment],
    })

  mountComments(true)

  await screen.findByText(
    'Ne možete komentarisati sopstvenu stazu.'
  )

  expect(
    screen.getByText(otherComment.content)
  ).toBeTruthy()

  expect(
    screen.queryByLabelText(
      'Napišite komentar'
    )
  ).toBeNull()

  expect(
    screen.queryByRole(
      'button',
      { name: 'Objavi komentar' }
    )
  ).toBeNull()
})


it('rejects comments belonging to a different trail', async () => {
  api.defaults.adapter = async config =>
    reply(config, {
      comments: [
        {
          ...ownComment,
          trail_id: 999,
        },
      ],
    })

  await expect(
    getTrailComments(TRAIL_ID)
  ).rejects.toMatchObject({
    code: 'INVALID_RESPONSE',
  })
})


it('allows retrying after a failed comments request', async () => {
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
      comments: [],
    })
  }

  mountComments()

  await screen.findByText(
    'Servis je privremeno nedostupan.'
  )

  fireEvent.click(
    screen.getByRole(
      'button',
      { name: 'Pokušaj ponovo' }
    )
  )

  await screen.findByText(
    'Još uvijek nema komentara.'
  )

  expect(requests).toBe(2)
})