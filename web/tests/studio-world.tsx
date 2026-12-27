import { render } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { newSurvey } from '../apps/studio/src/editor/document'
import { Studio } from '../apps/studio/src/Studio'
import type { Project, StudioPlace, StudioSurvey, Submission } from '../packages/api/src/index.ts'
import { type Reply, serve } from './server'

/** A studio with one project, and a server that only writes down what it is asked for. */

export const NOON = '2027-06-01T12:00:00Z'

export const PERSON = {
  ...{ id: 'me', name: 'Ada', email: 'ada@example.org' },
  ...{ is_administrator: false, can_create_projects: true, is_active: true },
}

export const PROJECT: Project = {
  ...{ id: 'p1', name: 'Kühle Plätze', role: 'owner', may_download: true, reviewers_may_download: false },
  look: { slanted: 'Kühle', field: '#1f7a5c', on_field: '#ffffff' },
}

export const SURVEY: StudioSurvey = {
  ...{ id: 's1', key: 'hitze-1a2b', open: true, revision: 3, published: [] },
  document: newSurvey('Hitze'),
}

export const PUBLISHED: StudioSurvey['published'][number] = {
  ...{ number: 1, at: NOON, changed: false, place: `${location.origin}/places/v1/place.json` },
}

export const PLACE: StudioPlace = {
  ...{ id: 'place-1', name: 'Turbinenplatz', retired: false },
  versions: [
    {
      ...{
        id: 'v1',
        number: 1,
        kind: 'area',
        state: 'ready',
        created_at: NOON,
        url: '/places/v1/place.json',
      },
      ...{ problems: [], report: {} },
    },
  ],
}

/** One page of answers. Every shelf holds as many as there are, unless a test says otherwise. */
export function answers(items: Submission[], total = items.length, shelves: Record<string, number> = {}) {
  const each = { all: total, waiting: total, approved: total, rejected: total, set_aside: total }
  return { items, total, shelves: { ...each, ...shelves } }
}

const P = '/projects/p1'

/** What the server says if a test asks for nothing else. */
const USUAL: Record<string, Reply> = {
  'GET /session': () => ({ person: PERSON }),
  'GET /studio/projects': () => [PROJECT],
  'GET /deleted-projects': () => [],
  'GET /studio/reports': () => [],
  [`GET ${P}`]: () => PROJECT,
  [`GET ${P}/members`]: () => [{ id: 'me', name: 'Ada', email: 'ada@example.org', role: 'owner' }],
  [`GET ${P}/invitations`]: () => [],
  [`GET ${P}/changes`]: () => ({ items: [], total: 0 }),
  [`GET ${P}/places`]: () => [PLACE],
  [`GET ${P}/surveys`]: () => [],
  [`GET ${P}/surveys/s1`]: () => SURVEY,
  [`GET ${P}/surveys/s1/problems`]: () => ({ problems: [] }),
  [`GET ${P}/surveys/s1/overview`]: () => ({
    ...{ shelves: answers([]).shelves, days: [], stations: [] },
  }),
  [`GET ${P}/surveys/s1/submissions`]: () => answers([]),
}

/** For somebody who may only look. */
export const AS_REVIEWER: Record<string, Reply> = {
  [`GET ${P}`]: () => ({ ...PROJECT, role: 'reviewer', may_download: false }),
}

/** What the server says when it refuses something. */
export function refusal(message: string, code = 'made_up', status = 422): Response {
  return new Response(JSON.stringify({ problems: [{ code, message, where: '' }] }), { status })
}

/** Opens a page of the studio. `replies` come before the usual ones. */
export function openStudio(path: string, replies: Record<string, Reply> = {}) {
  window.history.replaceState(null, '', `/studio${path}`)
  const asked = serve({ ...replies, ...USUAL, ...replies })
  const view = render(<Studio retries={0} />)
  return {
    ...{ asked, view, user: userEvent.setup() },
    /** What was sent to change something: method, end of the path, content. */
    changes: () =>
      asked
        .filter(({ method }) => method !== 'GET')
        .map(({ method, path: to, body }) => [`${method} ${to.replace('/api/studio', '')}`, body]),
  }
}
