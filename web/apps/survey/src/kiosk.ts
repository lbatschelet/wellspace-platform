import type { Outbox } from './outbox'

export const IDLE_MS = 60_000
const SIGNS_OF_LIFE = ['pointerdown', 'pointermove', 'keydown', 'input', 'wheel'] as const

type Watched = Pick<Outbox, 'unsent'>

/**
 * Watches a tablet that goes from person to person. Starts the page over when nobody has used it for a minute.
 * Waits while an answer is still being sent, also one of an earlier person, because reloading would lose it.
 * Gives what to call for every new person, which returns how to stop.
 */
export function startKiosk(
  reload: () => void = () => {
    window.history.go(0)
  },
): (outbox: Watched) => () => void {
  const outboxes = new Set<Watched>()
  return (outbox) => {
    outboxes.add(outbox)
    let timer: ReturnType<typeof setTimeout>
    const restart = () => {
      clearTimeout(timer)
      timer = setTimeout(() => {
        if ([...outboxes].some(({ unsent }) => unsent)) restart()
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
}
