import { vi } from 'vitest'

import { nth } from './in-front'

const SOUND = 'audio/webm;codecs=opus'

/** The simulated browser has no microphone: this one records what a test lets it hear. */
export class Recorder {
  static readonly started: Recorder[] = []
  static formats = [SOUND]
  static isTypeSupported(name: string) {
    return Recorder.formats.includes(name)
  }

  state = 'inactive'
  mimeType: string
  ondataavailable?: (event: { data: Blob }) => void
  onstop?: () => void

  constructor(
    readonly microphone: MediaStream,
    readonly options: MediaRecorderOptions,
  ) {
    this.mimeType = options.mimeType ?? ''
    Recorder.started.push(this)
  }

  start() {
    this.state = 'recording'
  }

  hear(sound: string) {
    this.ondataavailable?.({ data: new Blob([sound]) })
  }

  /** Like the real one, it refuses to stop twice. */
  stop() {
    if (this.state === 'inactive') throw new Error('It does not record.')
    this.state = 'inactive'
    this.onstop?.()
  }
}

/** Gives the page a microphone, and returns what tells whether it is still open. */
export function microphone(ask: () => Promise<unknown> = () => Promise.resolve()) {
  const closed = vi.fn()
  const tracks = [{ stop: closed }, { stop: closed }]
  const asked = vi.fn<(what: MediaStreamConstraints) => Promise<unknown>>(async () => {
    await ask()
    return { getTracks: () => tracks }
  })
  Recorder.started.length = 0
  Recorder.formats = [SOUND]
  vi.stubGlobal('MediaRecorder', Recorder)
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: asked } })
  URL.createObjectURL = () => 'blob:sound'
  URL.revokeObjectURL = () => undefined
  return { closed, asked, recorder: () => nth(Recorder.started.slice(-1), 0) }
}

export function noMicrophone() {
  Reflect.deleteProperty(navigator, 'mediaDevices')
}
