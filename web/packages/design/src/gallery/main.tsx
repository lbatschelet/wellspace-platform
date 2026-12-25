import '../styles.css'
import './gallery.css'

import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'

import { Navigation, scalesFor, type Scheme, SchemePicker, SCHEMES, schemeStyle } from '..'
import { AnswersPage } from './AnswersPage'
import { ControlsPage } from './ControlsPage'
import { FoundationsPage } from './FoundationsPage'
import { NAMED_SCHEMES } from './schemes'
import { SurveyPage } from './SurveyPage'

const PAGES = [
  { href: '#survey', label: 'Survey', page: SurveyPage },
  { href: '#studio', label: 'Studio', page: AnswersPage },
  { href: '#controls', label: 'Controls', page: ControlsPage },
  { href: '#foundations', label: 'Colour and type', page: FoundationsPage },
]

function Gallery() {
  const [hash, setHash] = useState(window.location.hash)
  const [scheme, setScheme] = useState<Scheme>(SCHEMES.lake)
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
  useEffect(() => {
    for (const [name, colour] of Object.entries(schemeStyle(scheme))) {
      document.documentElement.style.setProperty(name, colour)
    }
  }, [scheme])
  const current = PAGES.find(({ href }) => hash.startsWith(href)) ?? PAGES[0]
  if (!current) return null
  const Page = current.page
  return (
    <>
      <div className="gallery-bar">
        <Navigation
          label="Gallery"
          items={PAGES.map(({ href, label }) => ({ href, label, current: href === current.href }))}
        />
        <div className="gallery-schemes">
          <SchemePicker
            label="Colours of the project"
            schemes={NAMED_SCHEMES}
            customLabel="Your own colour"
            value={scheme}
            onChange={setScheme}
          />
        </div>
      </div>
      <Page scale={scalesFor(scheme.field)[0] ?? 'default'} />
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
