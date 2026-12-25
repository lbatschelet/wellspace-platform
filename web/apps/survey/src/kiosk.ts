import type { Outbox } from './outbox'

export const IDLE_MS = 60_000
const SIGNS_OF_LIFE = ['pointerdown', 'pointermove', 'keydown', 'input', 'wheel'] as const

/**
 * Starts the page over when nobody has used the tablet for a minute. Waits while an answer is still being
 * sent, because reloading would lose it. Returns how to stop.
 */
export function startKiosk(
  outbox: Pick<Outbox, 'unsent'>,
  reload: () => void = () => {
    window.location.reload()
  },
): () => void {
  let timer: ReturnType<typeof setTimeout>
  const restart = () => {
    clearTimeout(timer)
    timer = setTimeout(() => {
      if (outbox.unsent) restart()
      else reload()
    }, IDLE_MS)
  }
  for (const sign of SIGNS_OF_LIFE) window.addEventListener(sign, restart, { passive: true })
  restart()
  return () => {
    clearTimeout(timer)
    for (const sign of SIGNS_OF_LIFE) window.removeEventListener(sign, restart)
  }
}
