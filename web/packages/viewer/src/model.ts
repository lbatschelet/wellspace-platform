import { TilesRenderer } from '3d-tiles-renderer/three'
import { InstancedMesh, type Object3D, type Vector3, type WebGLRenderer } from 'three'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

import { fetchCounting } from './counting'
import type { Look } from './look'
import type { Pixel, Rig } from './rig'
import { Uploads } from './uploads'

/** Detail loads once an error covers this many pixels. The worker writes its files for this number. */
const ERROR_PX = 16
const MOST_MEMORY_BYTES = 250e6

export interface ModelEvents {
  onChange: () => void
  /** So many more bytes of the coarse view have arrived. */
  onBytes: (bytes: number) => void
}

/** The 3D files of a place: loads what the camera needs, coarse first. */
export class Model {
  private readonly tiles: TilesRenderer
  /** Resolves with the first piece, which shows the whole place coarsely. */
  readonly recognisable: Promise<Object3D>

  constructor(
    url: string,
    private readonly renderer: WebGLRenderer,
    private readonly rig: Rig,
    private readonly look: Look,
    { onChange, onBytes }: ModelEvents,
  ) {
    this.tiles = new TilesRenderer(url)
    // Detail would share the connection with the coarse view, which is what people are waiting for.
    this.tiles.errorTarget = Infinity
    this.tiles.lruCache.maxBytesSize = MOST_MEMORY_BYTES
    const loader = new GLTFLoader(this.tiles.manager).setMeshoptDecoder(MeshoptDecoder)
    this.tiles.manager.addHandler(/\.glb$/, loader)
    const uploads = new Uploads((image) => {
      renderer.initTexture(image)
    })
    // A piece counts as loaded only once this has resolved, and is shown after that.
    this.tiles.registerPlugin({
      processTileModel: (piece: Object3D) => uploads.prepare(piece),
      fetchData: (file: string, options: RequestInit) => fetchCounting(file, options, onBytes),
    })
    this.tiles.setCamera(rig.camera)
    this.tiles.addEventListener('needs-update', onChange)
    this.recognisable = new Promise((resolve, reject) => {
      this.tiles.addEventListener('load-model', ({ scene }) => {
        this.look.dress(scene)
        this.tiles.errorTarget = ERROR_PX
        onChange()
        resolve(scene)
      })
      this.tiles.addEventListener('load-error', ({ error }) => {
        reject(error instanceof Error ? error : new Error(String(error)))
      })
    })
  }

  get group(): Object3D {
    return this.tiles.group
  }

  update(): void {
    this.tiles.setResolutionFromRenderer(this.rig.camera, this.renderer)
    this.tiles.update()
  }

  /** What one sees at this pixel. Trees do not count: people mean the ground below. */
  pick(at: Pixel): Vector3 | null {
    this.tiles.group.updateMatrixWorld(true)
    const hits = this.rig.ray(at).intersectObject(this.tiles.group, true)
    const hit = hits.find(
      ({ object, point }) => !(object instanceof InstancedMesh) && !this.look.hides(point.z),
    )
    return hit?.point ?? null
  }

  dispose(): void {
    this.tiles.dispose()
  }
}
