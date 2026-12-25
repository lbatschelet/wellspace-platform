import '../styles.css'
import '../looks/looks.css'
import './gallery.css'

import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'

import { Navigation } from '..'
import { AnswersPage } from './AnswersPage'
import { ControlsPage } from './ControlsPage'
import { FoundationsPage } from './FoundationsPage'
import { SurveyPage } from './SurveyPage'

const PAGES = [
  { id: 'survey', label: 'Survey', page: SurveyPage },
  { id: 'studio', label: 'Studio', page: AnswersPage },
  { id: 'controls', label: 'Controls', page: ControlsPage },
  { id: 'foundations', label: 'Colour and type', page: FoundationsPage },
]

/** Directions to choose from. Only the chosen one stays. */
const LOOKS = [
  { id: 'first', label: 'First' },
  { id: 'way', label: 'Signpost' },
  { id: 'sheet', label: 'Map sheet' },
  { id: 'field', label: 'Colour field' },
]

const address = (look: string, page: string) => (look === 'first' ? `#${page}` : `#${look}-${page}`)

function Gallery() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const follow = () => {
      setHash(window.location.hash)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', follow)
    return () => {
      window.removeEventListener('hashchange', follow)
    }
  }, [])
  const look = LOOKS.find(({ id }) => hash.startsWith(`#${id}-`))?.id ?? 'first'
  useEffect(() => {
    if (look === 'first') delete document.documentElement.dataset.look
    else document.documentElement.dataset.look = look
  }, [look])
  const current = PAGES.find(({ id }) => hash.endsWith(id)) ?? PAGES[0]
  if (!current) return null
  const Page = current.page
  return (
    <>
      <nav className="gallery-looks" aria-label="Directions">
        <div>
          {LOOKS.map(({ id, label }) => (
            <a key={id} href={address(id, current.id)} aria-current={id === look ? 'page' : undefined}>
              {label}
            </a>
          ))}
        </div>
      </nav>
      <div className="gallery-bar">
        <Navigation
          label="Gallery"
          items={PAGES.map(({ id, label }) => ({
            href: address(look, id),
            label,
            current: id === current.id,
          }))}
        />
      </div>
      <Page key={look} />
    </>
  )
}

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <Gallery />
    </StrictMode>,
  )
}
