import type { QuestionOf } from '@wellspace/api'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { beforeEach, expect, it, vi } from 'vitest'

import { later } from '../../../tests/later'
import { noMap, WORDS } from '../../../tests/question-words'
import { describe, QuestionField, typeOf } from '.'
import { LONGEST_SIDE, shrink } from './photo/shrink'

const question: QuestionOf<'photo'> = {
  ...{ key: 'view', type: 'photo', label: { de: 'Was siehst du?' }, help: {}, retired: false },
  about_person: false,
  max_length: 100,
}
const SMALL = new Blob(['small'], { type: 'image/jpeg' })
const FILE = new File(['large'], 'IMG_1.jpg', { type: 'image/jpeg' })
const drawn = vi.fn()
const closed = vi.fn()
const forgotten = vi.fn()
const written = vi.fn()

/** The simulated browser cannot draw: it says how large the picture is, and what was drawn. */
function pictures(size: { width: number; height: number }, copy: Blob | null = SMALL) {
  const read = vi.fn(() => Promise.resolve({ ...size, close: closed }))
  vi.stubGlobal('createImageBitmap', read)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: drawn } as never)
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done, ...how) => {
    written(...how)
    done(copy)
  })
  return read
}

beforeEach(() => {
  drawn.mockReset()
  closed.mockReset()
  URL.createObjectURL = vi.fn(() => 'blob:photo')
  URL.revokeObjectURL = forgotten
  pictures({ width: 4000, height: 3000 })
})

/** Shows the question and returns what would be sent at this moment. */
function show(textOnly = false) {
  const type = typeOf(question)
  let current = type.begin(question)
  function Example() {
    const [value, setValue] = useState(current)
    current = value
    return (
      <QuestionField
        {...{ question, value, textOnly }}
        onChange={setValue}
        say={(texts) => texts.de ?? ''}
        words={WORDS}
        pointAt={noMap}
        required={false}
        requiredLabel="nötig"
      />
    )
  }
  render(<Example />)
  return { finished: () => type.finish(current, question), files: () => type.files?.(current) }
}

it('[W1] takes a photo, and names it in the answer', async () => {
  const { finished, files } = show()
  expect(finished()).toEqual({ state: 'skipped', value: null })
  expect(files()).toEqual([])
  expect(screen.getByText(WORDS.photoHint)).toBeInTheDocument()
  expect(screen.queryByRole('status')).toBeNull()
  await userEvent.upload(screen.getByLabelText(WORDS.photoTake), FILE)
  expect(await screen.findByRole('img', { name: 'Foto' })).toHaveAttribute('src', 'blob:photo')
  const [file] = files() ?? []
  expect(file).toMatchObject({ content: SMALL, without: { photo: null, words: null, lost: true } })
  expect(file?.number).toMatch(/^[0-9a-f-]{36}$/)
  expect(finished()).toEqual({ state: 'answered', value: { photo: file?.number, words: null, lost: false } })
  await userEvent.click(screen.getByRole('button', { name: WORDS.photoRemove }))
  expect(finished()).toEqual({ state: 'skipped', value: null })
  expect(forgotten).toHaveBeenCalledWith('blob:photo')
})

it('[K13] takes words instead of a photo', async () => {
  const { finished, files } = show()
  await userEvent.type(screen.getByRole('textbox', { name: WORDS.photoWords }), ' Ein Baum ')
  expect(finished()).toEqual({ state: 'answered', value: { photo: null, words: 'Ein Baum', lost: false } })
  expect(files()).toEqual([])
})

it('waits for the photo, and keeps what is written meanwhile', async () => {
  const reading = later()
  vi.stubGlobal('createImageBitmap', () => reading.promise)
  const { finished, files } = show()
  await userEvent.upload(screen.getByLabelText(WORDS.photoChoose), FILE)
  expect(screen.getByRole('status')).toHaveTextContent(WORDS.photoReading)
  expect(finished()).toBe('photo_reading')
  expect(files()).toEqual([])
  await userEvent.type(screen.getByRole('textbox'), 'Ein Baum')
  reading.resolve({ width: 10, height: 10, close: vi.fn() })
  await screen.findByRole('img')
  expect(finished()).toMatchObject({ value: { words: 'Ein Baum' } })
  expect(files()?.[0]?.without).toEqual({ photo: null, words: 'Ein Baum', lost: true })
})

it('says so if a picture cannot be read, and takes another one', async () => {
  vi.stubGlobal('createImageBitmap', () => Promise.reject(new Error('no picture')))
  const { finished } = show()
  await userEvent.upload(screen.getByLabelText(WORDS.photoChoose), FILE)
  expect(await screen.findByRole('alert')).toHaveTextContent(WORDS.photoFailed)
  expect(finished()).toEqual({ state: 'skipped', value: null })
  pictures({ width: 10, height: 10 })
  await userEvent.upload(screen.getByLabelText(WORDS.photoChoose), FILE)
  expect(await screen.findByRole('img')).toBeInTheDocument()
  expect(screen.queryByRole('alert')).toBeNull()
})

it('does nothing if somebody leaves the camera without a photo', () => {
  const { finished } = show()
  fireEvent.change(screen.getByLabelText(WORDS.photoTake), { target: { files: null } })
  expect(finished()).toEqual({ state: 'skipped', value: null })
})

it('[A17] asks only for words on a shared tablet', async () => {
  const { finished } = show(true)
  expect(screen.queryByLabelText(WORDS.photoTake)).toBeNull()
  await userEvent.type(screen.getByRole('textbox', { name: 'Was siehst du?' }), 'Ein Baum')
  expect(finished()).toMatchObject({ state: 'answered', value: { words: 'Ein Baum' } })
})

it.each([
  [{ width: 4000, height: 3000 }, [LONGEST_SIDE, 1200]],
  [{ width: 1500, height: 6000 }, [400, LONGEST_SIDE]],
  [{ width: 800, height: 600 }, [800, 600]],
])('makes a picture of %o small, but never larger', async (size, expected) => {
  const read = pictures(size)
  await expect(shrink(FILE)).resolves.toBe(SMALL)
  expect(read).toHaveBeenCalledWith(FILE)
  expect(drawn).toHaveBeenCalledWith(expect.anything(), 0, 0, ...expected)
  expect(written).toHaveBeenCalledWith('image/jpeg', 0.8)
  // A picture takes much memory, and a phone has little.
  expect(closed).toHaveBeenCalledOnce()
})

it('notices if the browser cannot write the copy', async () => {
  pictures({ width: 10, height: 10 }, null)
  await expect(shrink(FILE)).rejects.toThrow('could not be written')
})

it('[W2] describes a photo and its words', () => {
  const said = (photo: string | null, words: string | null) =>
    describe(question, { photo, words, lost: false }, String, {
      ...WORDS,
      photo: 'Foto',
      voice: 'Sprachmemo',
    })
  expect(said('n', null)).toBe('Foto')
  expect(said('n', 'Ein Baum')).toBe('Foto: Ein Baum')
  expect(said(null, 'Ein Baum')).toBe('Ein Baum')
})

it('sends no black picture if the phone has no memory left to draw', async () => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
  await expect(shrink(FILE)).rejects.toThrow('nothing to draw on')
})
