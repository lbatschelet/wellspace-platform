import { unwrap } from '@wellspace/api'
import { Button, Navigation } from '@wellspace/design'
import { useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { createContext, Suspense, useContext } from 'react'
import { Link, type LinkProps, Navigate, Outlet, useLocation, useNavigate } from 'react-router'

import { api, read } from './data'
import { LanguageChoice } from './ui/LanguageChoice'
import { useProject } from './ui/parts'
import { ReportLink } from './ui/ReportLink'
import { useAction } from './ui/useAction'
import { t } from './words'

/** Who is signed in. Outside of the studio's frame that is nobody, who may do nothing. */
const Person = createContext({ id: '', name: '', is_administrator: false, can_create_projects: false })

export const usePerson = () => useContext(Person)

/** Around every page for people who are signed in. */
export function StudioFrame() {
  return (
    <Suspense>
      <SignedIn />
    </Suspense>
  )
}

function SignedIn() {
  const { person } = useSuspenseQuery(read.session()).data
  const queries = useQueryClient()
  const navigate = useNavigate()
  const logout = useAction(() => unwrap(api.POST('/api/studio/logout')), {
    onDone: () => {
      queries.clear()
      void navigate('/studio/login')
    },
  })
  if (!person) return <Navigate to="/studio/login" replace />
  return (
    <Person value={person}>
      <header className="top">
        <Link to="/studio" className="brand">
          Wellspace
        </Link>
        <Link to="/studio/account" className="top-person">
          {person.name}
        </Link>
        <LanguageChoice />
        <Button
          size="small"
          kind="quiet"
          onClick={() => {
            logout.run(undefined)
          }}
        >
          {t('Sign out')}
        </Button>
      </header>
      <main className="page">
        <Suspense>
          <Outlet />
        </Suspense>
      </main>
      <footer className="foot">
        <ReportLink />
      </footer>
    </Person>
  )
}

const PAGES = [
  ['', t('Surveys'), 'questionnaire'],
  ['/places', t('Places'), 'place'],
  ['/texts', t('App texts'), 'translate'],
  ['/people', t('People'), 'people'],
  ['/changes', t('Changes'), 'clock'],
  ['/settings', t('Settings'), 'edit'],
] as const

/** Around every page of a project. */
export function ProjectFrame() {
  const project = useProject()
  const { pathname } = useLocation()
  const base = `/studio/projects/${project.id}`
  const items = PAGES.map(([path, label, icon]) => ({
    href: base + path,
    label,
    icon,
    current:
      path === '' ? pathname === base || pathname.startsWith(`${base}/surveys`) : pathname === base + path,
  }))
  return (
    <>
      <p className="project-name">{project.name}</p>
      <Navigation label={project.name} items={items} link={PageLink} />
      <Suspense>
        <Outlet />
      </Suspense>
    </>
  )
}

/** The design's navigation gives an address, the router wants to know where `to`. */
function PageLink({ href, ...rest }: Omit<LinkProps, 'to'> & { href: string }) {
  return <Link to={href} {...rest} />
}
