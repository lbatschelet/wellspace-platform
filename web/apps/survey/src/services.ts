import type { Api } from '@wellspace/api'
import type { CreateViewer } from '@wellspace/viewer'

import type { Address } from './address'
import type { FileStore } from './files'
import type { Memory } from './memory'
import type { Outbox } from './outbox'

export interface Services {
  api: Api
  createViewer: CreateViewer
  /** Kept on this device. */
  device: Memory
  /** Files kept on this device until they are sent. */
  files: FileStore
  /** Kept until the browser tab closes. */
  session: Memory
}

export interface AppProps {
  address: Address | null
  services: Services
  /** Called once the survey is shown. Returns what to do when it is left. */
  onReady?: ((outbox: Outbox) => () => void) | undefined
}
