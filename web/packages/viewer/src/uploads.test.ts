import { Group, Mesh, MeshLambertMaterial, ShaderMaterial, Texture } from 'three'
import { expect, it, vi } from 'vitest'

import { Uploads } from './uploads'

function piece(...images: (Texture | null)[]): Group {
  return new Group().add(...images.map((map) => new Mesh(undefined, new MeshLambertMaterial({ map }))))
}

/** Lets one picture pass, and everything that waits for it. */
async function picture(show: FrameRequestCallback[]): Promise<void> {
  for (const callback of show.splice(0)) callback(0)
  await new Promise((resolve) => setTimeout(resolve))
}

it('hands over one image with each picture, however many pieces arrive at once', async () => {
  const waiting: FrameRequestCallback[] = []
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => waiting.push(callback))
  const upload = vi.fn()
  const uploads = new Uploads(upload)
  const [a, b, c] = [new Texture(), new Texture(), new Texture()]
  const done: string[] = []
  void uploads.prepare(piece(a, null, a)).then(() => done.push('first'))
  void uploads.prepare(piece(b, c)).then(() => done.push('second'))
  await picture([])
  expect(upload).not.toHaveBeenCalled()

  await picture(waiting)
  expect(upload.mock.calls).toEqual([[a]])
  expect(done).toEqual(['first'])
  await picture(waiting)
  expect(upload).toHaveBeenCalledTimes(2)
  expect(done).toEqual(['first'])
  await picture(waiting)
  expect(upload).toHaveBeenLastCalledWith(c)
  expect(done).toEqual(['first', 'second'])
})

it('does not hold up a piece without images', async () => {
  await expect(new Uploads(vi.fn()).prepare(piece(null))).resolves.toBeUndefined()
})

it('finds the images of a piece with several materials', async () => {
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    callback(0)
  })
  const upload = vi.fn()
  const map = new Texture()
  const materials = [new MeshLambertMaterial({ map }), new MeshLambertMaterial(), new ShaderMaterial()]
  await new Uploads(upload).prepare(new Group().add(new Mesh(undefined, materials)))
  expect(upload.mock.calls).toEqual([[map]])
})
