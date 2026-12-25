import '@wellspace/design/styles.css'
import './survey.css'

import { createApi } from '@wellspace/api'
import { createPlanViewer } from '@wellspace/viewer'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { readAddress } from './address'
import { App } from './App'
import { startKiosk } from './kiosk'
import { forgetful, lasting } from './memory'

const root = document.getElementById('app')
const address = readAddress(window.location.pathname)
if (root) {
  const prefix = `wellspace:${address?.survey ?? ''}:`
  const kiosk = address?.kiosk ?? false
  const services = {
    api: createApi(),
    createViewer: createPlanViewer,
    device: kiosk ? forgetful() : lasting(prefix, window.localStorage),
    session: kiosk ? forgetful() : lasting(prefix, window.sessionStorage),
  }
  createRoot(root).render(
    <StrictMode>
      <App address={address} services={services} onReady={kiosk ? startKiosk : undefined} />
    </StrictMode>,
  )
}
