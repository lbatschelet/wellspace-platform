import type { QuestionOf } from '@wellspace/api'
import { Notice, VoiceInput } from '@wellspace/design'
import { useEffect, useRef } from 'react'

import { FileWords } from '../file/FileWords'
import { type FileDraft, fileType, held } from '../file/type'
import { useFile } from '../file/useFile'
import type { ViewProps } from '../types'
import { record, type Recording, soundFormat } from './record'
import { VOICE } from './words'

type State = 'asking' | 'recording' | 'denied' | 'failed'

/** Starts and stops recordings, and never leaves the microphone open behind a question that is gone. */
function useRecorder(format: string, longest: number, put: (file: FileDraft<State>['file']) => void) {
  const running = useRef<Recording | null>(null)
  const gone = useRef(false)
  const stop = () => running.current?.stop()
  useEffect(() => {
    gone.current = false
    return () => {
      gone.current = true
      stop()
    }
  }, [])
  const start = async () => {
    put('asking')
    try {
      const recording = await record(format, longest)
      if (gone.current) {
        recording.stop()
        put(null)
        return
      }
      running.current = recording
      put('recording')
      const content = await recording.sound
      put(content.size > 0 ? { number: crypto.randomUUID(), content } : 'failed')
    } catch (error) {
      put(error instanceof DOMException && error.name === 'NotAllowedError' ? 'denied' : 'failed')
    }
  }
  return { start, stop }
}

type Props = ViewProps<QuestionOf<'voice'>, FileDraft<State>>

function Recorder({ format, question, value, onChange, words }: Props & { format: string }) {
  const { start, stop } = useRecorder(format, question.max_seconds, useFile(value, onChange))
  return (
    <>
      <VoiceInput
        recordLabel={words.voiceRecord}
        stopLabel={words.voiceStop}
        removeLabel={words.voiceRemove}
        name={words.voice}
        longest={question.max_seconds}
        sound={value.file === 'recording' ? 'recording' : (held(value)?.content ?? null)}
        busy={value.file === 'asking'}
        onRecord={() => void start()}
        onStop={stop}
        onRemove={() => {
          onChange({ ...value, file: null })
        }}
      />
      {value.file === 'denied' && <Notice kind="error">{words.voiceDenied}</Notice>}
      {value.file === 'failed' && <Notice kind="error">{words.voiceFailed}</Notice>}
    </>
  )
}

function View(props: Props) {
  const { question, value, onChange, say, words } = props
  const format = props.textOnly ? undefined : soundFormat()
  return (
    <>
      {format && <Recorder {...props} format={format} />}
      <FileWords
        label={format ? words.voiceWords : say(question.label)}
        placeholder={format ? words.voiceWords : undefined}
        maxLength={question.max_length}
        value={value.words}
        onChange={(written) => {
          onChange({ ...value, words: written })
        }}
      />
    </>
  )
}

export const voice = fileType<'voice', State>({
  kind: 'voice',
  name: VOICE,
  busy: ['asking', 'recording'],
  unfinished: 'voice_running',
  View,
  reminder: (words) => words.voiceHint,
})
