import '@wellspace/design/styles.css'
import './studio.css'

import { studioLanguage } from '@wellspace/words'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { Studio } from './Studio'

document.documentElement.lang = studioLanguage()
const root = document.getElementById('app')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <Studio />
    </StrictMode>,
  )
}
