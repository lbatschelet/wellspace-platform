import type { QuestionOf } from '@wellspace/api'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { nth } from '../../../tests/in-front'
import { later } from '../../../tests/later'
import { noMap, WORDS } from '../../../tests/question-words'
import { microphone, noMicrophone, Recorder } from '../../../tests/recorder'
import { describe, QuestionField, typeOf } from '.'
import { record } from './voice/record'

const question: QuestionOf<'voice'> = {
  ...{ key: 'say', type: 'voice', label: { de: 'Wie ist es hier?' }, help: {}, retired: false },
  ...{ about_person: false, max_seconds: 60, max_length: 100 },
}
let phone = microphone()

beforeEach(() => {
  phone = microphone()
})
afterEach(noMicrophone)

/** Shows the question and returns what would be sent at this moment. */
function show(textOnly = false) {
  const type = typeOf(question)
  let current = type.begin(question)
  function Example() {
    const [value, setValue] = useState(current)
    return (
      <QuestionField
        {...{ question, value, textOnly }}
        onChange={(next) => {
          current = next
          setValue(next)
        }}
        say={(texts) => texts.de ?? ''}
        words={WORDS}
        pointAt={noMap}
        required={false}
        requiredLabel="nötig"
      />
    )
  }
  const { unmount } = render(<Example />)
  return { unmount, finished: () => type.finish(current, question), files: () => type.files?.(current) }
}

const button = (name: string) => screen.getByRole('button', { name })
const start = async () => {
  await userEvent.click(button(WORDS.voiceRecord))
  await screen.findByRole('button', { name: WORDS.voiceStop })
}
const NAMES = { ...WORDS, photo: 'Foto', voice: 'Sprachmemo' }
const SKIPPED = { state: 'skipped', value: null }

it('[W1] records a voice memo, plays it, and names it in the answer', async () => {
  const { finished, files } = show()
  expect(finished()).toEqual(SKIPPED)
  expect(screen.getByText(WORDS.voiceHint)).toBeInTheDocument()
  expect(phone.asked).not.toHaveBeenCalled()
  await start()
  expect(phone.asked).toHaveBeenCalledWith({ audio: true })
  expect(screen.getByRole('timer')).toHaveTextContent('0:00 / 1:00')
  expect(finished()).toBe('voice_running')
  expect(files()).toEqual([])
  phone.recorder().hear('Es ist ')
  phone.recorder().hear('warm.')
  await userEvent.click(button(WORDS.voiceStop))
  expect(await screen.findByLabelText(WORDS.voice)).toHaveAttribute('src', 'blob:sound')
  const file = nth(files() ?? [], 0)
  await expect(file.content.text()).resolves.toBe('Es ist warm.')
  expect(file.content.type).toBe('audio/webm;codecs=opus')
  expect(file.number).toMatch(/^[0-9a-f-]{36}$/)
  expect(file.without).toEqual({ voice: null, words: null, lost: true })
  expect(finished()).toEqual({ state: 'answered', value: { voice: file.number, words: null, lost: false } })
  expect(phone.closed).toHaveBeenCalledTimes(2)
  await userEvent.click(button(WORDS.voiceRemove))
  expect(finished()).toEqual(SKIPPED)
  expect(button(WORDS.voiceRecord)).toBeEnabled()
})

it('[K13] takes words instead of a recording, and never asks for the microphone', async () => {
  const { finished, files } = show()
  await userEvent.type(screen.getByRole('textbox', { name: WORDS.voiceWords }), ' Warm ')
  expect(finished()).toEqual({ state: 'answered', value: { voice: null, words: 'Warm', lost: false } })
  expect(files()).toEqual([])
  expect(phone.asked).not.toHaveBeenCalled()
})

it('waits for the permission, and keeps what is written meanwhile', async () => {
  const allowed = later()
  phone = microphone(() => allowed.promise)
  const { finished } = show()
  await userEvent.click(button(WORDS.voiceRecord))
  expect(button(WORDS.voiceRecord)).toBeDisabled()
  expect(finished()).toBe('voice_running')
  await userEvent.type(screen.getByRole('textbox'), 'Warm')
  allowed.resolve(undefined)
  await screen.findByRole('button', { name: WORDS.voiceStop })
  phone.recorder().hear('x')
  await userEvent.click(button(WORDS.voiceStop))
  await screen.findByLabelText(WORDS.voice)
  expect(finished()).toMatchObject({ value: { words: 'Warm' } })
})

it.each([
  ['is blocked', new DOMException('No', 'NotAllowedError'), WORDS.voiceDenied],
  ['is missing', new DOMException('No', 'NotFoundError'), WORDS.voiceFailed],
  ['breaks', new Error('NotAllowedError'), WORDS.voiceFailed],
])('says so if the microphone %s, and takes words or another try', async (_, error, said) => {
  phone = microphone(() => Promise.reject(error))
  const { finished } = show()
  await userEvent.click(button(WORDS.voiceRecord))
  expect((await screen.findAllByRole('alert')).map((alert) => alert.textContent)).toEqual([said])
  expect(finished()).toEqual(SKIPPED)
  phone = microphone()
  await start()
  expect(screen.queryByRole('alert')).toBeNull()
})

it('says so if nothing was recorded', async () => {
  const { finished } = show()
  await start()
  await userEvent.click(button(WORDS.voiceStop))
  expect(await screen.findByRole('alert')).toHaveTextContent(WORDS.voiceFailed)
  expect(finished()).toEqual(SKIPPED)
})

it('closes the microphone and keeps the recording if the question goes away', async () => {
  const { unmount, files } = show()
  await start()
  phone.recorder().hear('x')
  unmount()
  expect(phone.closed).toHaveBeenCalledTimes(2)
  await waitFor(() => {
    expect(files()).toHaveLength(1)
  })
})

it('closes the microphone if it is allowed when the question is gone', async () => {
  const allowed = later()
  phone = microphone(() => allowed.promise)
  const { unmount, finished } = show()
  await userEvent.click(button(WORDS.voiceRecord))
  unmount()
  allowed.resolve(undefined)
  await waitFor(() => {
    expect(finished()).toEqual(SKIPPED)
  })
  expect(phone.closed).toHaveBeenCalledTimes(2)
})

it('[A17] asks only for words on a shared tablet', async () => {
  const { finished } = show(true)
  expect(screen.queryByRole('button')).toBeNull()
  await userEvent.type(screen.getByRole('textbox', { name: 'Wie ist es hier?' }), 'Warm')
  expect(screen.getByRole('textbox')).not.toHaveAttribute('placeholder')
  expect(finished()).toMatchObject({ state: 'answered', value: { words: 'Warm' } })
})

it.each([
  ['microphone', noMicrophone],
  ['recorder', () => Reflect.deleteProperty(window, 'MediaRecorder')],
  ['format that the server reads', () => (Recorder.formats = ['audio/ogg'])],
])('[K13] asks for words in a browser without a %s', (_, take) => {
  take()
  show()
  expect(screen.queryByRole('button')).toBeNull()
  expect(screen.getByRole('textbox', { name: 'Wie ist es hier?' })).toBeInTheDocument()
})

it('stops by itself after the longest time, and not before', async () => {
  vi.useFakeTimers()
  const { stop, sound } = await record('audio/mp4', 60)
  const recorder = phone.recorder()
  recorder.hear('x')
  vi.advanceTimersByTime(59_999)
  expect(recorder.state).toBe('recording')
  vi.advanceTimersByTime(1)
  expect(recorder.state).toBe('inactive')
  await expect(sound).resolves.toHaveProperty('size', 1)
  // Somebody may press the button in the same moment.
  expect(stop).not.toThrow()
  vi.useRealTimers()
})

it('forgets the longest time once it was stopped', async () => {
  vi.useFakeTimers()
  const { stop } = await record('audio/mp4', 60)
  expect(vi.getTimerCount()).toBe(1)
  stop()
  expect(vi.getTimerCount()).toBe(0)
  vi.useRealTimers()
})

it.each([
  [['audio/mp4'], 'audio/mp4'],
  [['audio/mp4', 'audio/webm;codecs=opus'], 'audio/webm;codecs=opus'],
])('of %o it records what the server reads, and small', async (formats, chosen) => {
  Recorder.formats = formats
  show()
  await start()
  expect(phone.recorder().options).toEqual({ mimeType: chosen, audioBitsPerSecond: 64_000 })
})

it('[W2] describes a recording and its words', () => {
  const said = (voice: string | null, words: string | null) =>
    describe(question, { voice, words, lost: false }, String, NAMES)
  expect(said('n', null)).toBe('Sprachmemo')
  expect(said('n', 'Warm')).toBe('Sprachmemo: Warm')
})
