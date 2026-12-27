import { createApi, unwrap } from '@wellspace/api'
import { queryOptions } from '@tanstack/react-query'

/** Everything the studio reads from the server, each under its own name so that it can be refreshed. */
export const api = createApi()

const inProject = (project: string) => ({ params: { path: { project } } })
const inSurvey = (project: string, survey: string) => ({ params: { path: { project, survey } } })

export const read = {
  session: () =>
    queryOptions({ queryKey: ['session'], queryFn: () => unwrap(api.GET('/api/studio/session')) }),
  passkeys: () =>
    queryOptions({ queryKey: ['passkeys'], queryFn: () => unwrap(api.GET('/api/studio/passkeys')) }),
  accounts: () =>
    queryOptions({ queryKey: ['accounts'], queryFn: () => unwrap(api.GET('/api/studio/accounts')) }),
  reports: () =>
    queryOptions({ queryKey: ['reports'], queryFn: () => unwrap(api.GET('/api/studio/reports')) }),
  projects: () =>
    queryOptions({ queryKey: ['projects'], queryFn: () => unwrap(api.GET('/api/studio/projects')) }),
  deletedProjects: () =>
    queryOptions({
      queryKey: ['deleted-projects'],
      queryFn: () => unwrap(api.GET('/api/studio/deleted-projects')),
    }),
  project: (project: string) =>
    queryOptions({
      queryKey: ['project', project],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}', inProject(project))),
    }),
  members: (project: string) =>
    queryOptions({
      queryKey: ['project', project, 'members'],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}/members', inProject(project))),
    }),
  invitations: (project: string) =>
    queryOptions({
      queryKey: ['project', project, 'invitations'],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}/invitations', inProject(project))),
    }),
  changes: (project: string, offset: number) =>
    queryOptions({
      queryKey: ['project', project, 'changes', offset],
      queryFn: () =>
        unwrap(
          api.GET('/api/studio/projects/{project}/changes', {
            params: { path: { project }, query: { offset } },
          }),
        ),
    }),
  standardTexts: () =>
    queryOptions({ queryKey: ['texts'], queryFn: () => unwrap(api.GET('/api/studio/words')) }),
  projectTexts: (project: string) =>
    queryOptions({
      queryKey: ['project', project, 'texts'],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}/words', inProject(project))),
    }),
  places: (project: string) =>
    queryOptions({
      queryKey: ['project', project, 'places'],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}/places', inProject(project))),
      // While something is being imported, look again until it is finished.
      refetchInterval: ({ state }) =>
        state.data?.some((place) => place.versions.some((version) => version.state === 'working'))
          ? 3000
          : false,
    }),
  picture: (project: string, picture: string) =>
    queryOptions({
      queryKey: ['project', project, 'picture', picture],
      queryFn: () =>
        unwrap(
          api.GET('/api/studio/projects/{project}/pictures/{picture}', {
            params: { path: { project, picture } },
          }),
        ),
      // Cleaning takes a moment.
      refetchInterval: ({ state }) => state.data?.state === 'arrived' && 1000,
    }),
  surveys: (project: string) =>
    queryOptions({
      queryKey: ['project', project, 'surveys'],
      queryFn: () => unwrap(api.GET('/api/studio/projects/{project}/surveys', inProject(project))),
    }),
  survey: (project: string, survey: string) =>
    queryOptions({
      queryKey: ['project', project, 'survey', survey],
      queryFn: () =>
        unwrap(api.GET('/api/studio/projects/{project}/surveys/{survey}', inSurvey(project, survey))),
    }),
  problems: (project: string, survey: string, revision: number) =>
    queryOptions({
      queryKey: ['project', project, 'survey', survey, 'problems', revision],
      queryFn: () =>
        unwrap(
          api.GET('/api/studio/projects/{project}/surveys/{survey}/problems', inSurvey(project, survey)),
        ),
    }),
  overview: (project: string, survey: string) =>
    queryOptions({
      queryKey: ['project', project, 'survey', survey, 'overview'],
      queryFn: () =>
        unwrap(
          api.GET('/api/studio/projects/{project}/surveys/{survey}/overview', inSurvey(project, survey)),
        ),
    }),
  submissions: (project: string, survey: string, wanted: Wanted, offset: number) =>
    queryOptions({
      queryKey: ['project', project, 'survey', survey, 'submissions', wanted, offset],
      queryFn: () =>
        unwrap(
          api.GET('/api/studio/projects/{project}/surveys/{survey}/submissions', {
            params: { path: { project, survey }, query: { ...wanted, offset, limit: PAGE } },
          }),
        ),
    }),
}

export const PAGE = 50
export type Shelf = 'all' | 'waiting' | 'approved' | 'rejected' | 'set_aside'

/** Which answers a list shows. */
export interface Wanted {
  shelf: Shelf
  search: string
  /** Empty for those that began at no station, null for all. */
  station: string | null
  /** As in 2027-07-01, in Switzerland. The last day counts as a whole. */
  first_day: string | null
  last_day: string | null
  oldest_first: boolean
}
