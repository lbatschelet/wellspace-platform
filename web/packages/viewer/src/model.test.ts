import { TilesRenderer } from '3d-tiles-renderer/three'
import { Group, Mesh, MeshLambertMaterial, type Object3D, Texture, type WebGLRenderer } from 'three'
import { beforeEach, expect, it, vi } from 'vitest'

import place from '../testdata/house/place.json'
import { Look } from './look'
import { Model } from './model'
import { Rig } from './rig'
import type { Shade } from './shade'
import type { Place } from './types'

const initTexture = vi.fn()
let model: Model
let tiles: TilesRenderer
let plugin: { processTileModel: (piece: Object3D) => Promise<void> }

beforeEach(() => {
  const register = vi.spyOn(TilesRenderer.prototype, 'registerPlugin')
  const look = new Look(place as unknown as Place, {} as Shade['uniforms'])
  const told = { onChange: vi.fn(), onBytes: vi.fn() }
  model = new Model('/tileset.json', { initTexture } as unknown as WebGLRenderer, new Rig(), look, told)
  tiles = register.mock.contexts[0] as TilesRenderer
  plugin = register.mock.lastCall?.[0] as typeof plugin
})

it('shows a piece only once its images are on the graphics chip', async () => {
  const map = new Texture()
  await plugin.processTileModel(new Group().add(new Mesh(undefined, new MeshLambertMaterial({ map }))))
  expect(initTexture).toHaveBeenCalledExactlyOnceWith(map)
})

it('says why a model cannot be shown, whatever the reason looks like', async () => {
  tiles.dispatchEvent({ type: 'load-error', error: 'broken' } as never)
  await expect(model.recognisable).rejects.toThrow('broken')
})
