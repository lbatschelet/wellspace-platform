import { useEffect, useState } from 'react'

import { Button } from './Button'
import { useSource } from './useSource'

export interface VoiceInputProps {
  recordLabel: string
  stopLabel: string
  removeLabel: string
  /** What there is to hear, for people who do not see the player. */
  name: string
  /** Seconds after which it stops by itself. */
  longest: number
  /** What was recorded, or whether it is being recorded just now. */
  sound: Blob | 'recording' | null
  /** While the browser asks for the microphone. */
  busy?: boolean
  onRecord: () => void
  onStop: () => void
  onRemove: () => void
}

/** Records one voice memo and plays it. */
export function VoiceInput({ sound, name, longest, busy = false, ...rest }: VoiceInputProps) {
  if (sound instanceof Blob) {
    return (
      <div className="ws-voice">
        <Player {...{ sound, name }} />
        <Button icon="trash" size="small" onClick={rest.onRemove}>
          {rest.removeLabel}
        </Button>
      </div>
    )
  }
  const recording = sound === 'recording'
  // One and the same button, so that the keyboard stays on it.
  return (
    <div className="ws-voice-record">
      <Button
        icon={recording ? 'stop' : 'microphone'}
        disabled={busy}
        onClick={recording ? rest.onStop : rest.onRecord}
      >
        {recording ? rest.stopLabel : rest.recordLabel}
      </Button>
      {recording && <Elapsed longest={longest} />}
    </div>
  )
}

function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

function Elapsed({ longest }: { longest: number }) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const start = Date.now()
    const ticking = setInterval(() => {
      setSeconds(Math.floor((Date.now() - start) / 1000))
    }, 250)
    return () => {
      clearInterval(ticking)
    }
  }, [])
  return (
    <span className="ws-elapsed" role="timer">
      {clock(Math.min(seconds, longest))} / {clock(longest)}
    </span>
  )
}

/** Plays what is only in the browser's memory. */
export function Player({ sound, name }: { sound: Blob; name: string }) {
  return (
    <audio ref={useSource(sound)} controls aria-label={name}>
      {/* Empty: nobody has written down what is said. */}
      <track kind="captions" />
    </audio>
  )
}
