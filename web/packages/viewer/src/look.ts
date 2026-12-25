import {
  Color,
  DataTexture,
  LinearFilter,
  type Material,
  Mesh,
  MeshLambertMaterial,
  MeshStandardMaterial,
  type Object3D,
  RedFormat,
  Vector2,
  Vector4,
} from 'three'

import { contains } from './ring'
import type { Place } from './types'

export const PAPER = '#f0f0f0'
const MASK_SIDE = 256
const EVERYTHING = 1e6

const VERTEX = `
#include <project_vertex>
vec4 placeAt = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
  placeAt = instanceMatrix * placeAt;
#endif
vPlace = (modelMatrix * placeAt).xyz;
`
const HIDE = `
void main() {
  if (vPlace.z > uFloor.y) discard;
`
const PALE = `
#include <dithering_fragment>
float outside = 1.0 - texture2D(uMask, (vPlace.xy - uMaskArea.xy) / uMaskArea.zw).r;
// Grey, so that only answers carry colour. The weights are how bright the eye sees red, green and blue.
float grey = dot(gl_FragColor.rgb, vec3(0.2126, 0.7152, 0.0722));
gl_FragColor.rgb = vec3(min(1.0, grey * 1.06));
float below = vPlace.z < uFloor.x ? 0.75 : 0.0;
gl_FragColor.rgb = mix(gl_FragColor.rgb, uPaper, max(outside * 0.55, below));
`

/**
 * How the place is drawn: in grey. Outside the boundary it fades towards paper, so that one sees where answers
 * may go. Above the chosen floor nothing is drawn, below it everything is faint.
 */
export class Look {
  private readonly uniforms

  constructor(place: Place) {
    const { min, max } = place.extent
    const area = new Vector4(min.e - place.origin.e, min.n - place.origin.n, max.e - min.e, max.n - min.n)
    this.uniforms = {
      uMask: { value: boundaryMask(place) },
      uMaskArea: { value: area },
      uFloor: { value: new Vector2(-EVERYTHING, EVERYTHING) },
      uPaper: { value: new Color(PAPER).convertLinearToSRGB() },
    }
  }

  /** Scene heights of the floor, or null for everything. */
  setFloor(floor: { from: number; to: number } | null): void {
    this.uniforms.uFloor.value.set(floor?.from ?? -EVERYTHING, floor?.to ?? EVERYTHING)
  }

  /** Whether something at this height is hidden at the moment. */
  hides(z: number): boolean {
    return z > this.uniforms.uFloor.value.y
  }

  /** Replaces the materials of a freshly loaded piece by simpler ones that phones draw faster. */
  dress(piece: Object3D): void {
    piece.traverse((object) => {
      if (!(object instanceof Mesh)) return
      const mesh = object as Mesh
      if (Array.isArray(mesh.material)) return
      const before = mesh.material
      mesh.material = this.adapt(simpler(before))
      if (mesh.material !== before) before.dispose()
    })
  }

  dispose(): void {
    this.uniforms.uMask.value.dispose()
  }

  private adapt(material: Material): Material {
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, this.uniforms)
      shader.vertexShader = `varying vec3 vPlace;\n${shader.vertexShader}`.replace(
        '#include <project_vertex>',
        VERTEX,
      )
      const names =
        'varying vec3 vPlace; uniform sampler2D uMask; uniform vec4 uMaskArea; uniform vec2 uFloor; uniform vec3 uPaper;'
      shader.fragmentShader = `${names}\n${shader.fragmentShader}`
        .replace('void main() {', HIDE)
        .replace('#include <dithering_fragment>', PALE)
    }
    material.customProgramCacheKey = () => 'place'
    return material
  }
}

function simpler(material: Material): Material {
  if (!(material instanceof MeshStandardMaterial)) return material
  const { color, map, vertexColors, flatShading, side, transparent, opacity, alphaTest, depthWrite } =
    material
  return new MeshLambertMaterial({
    color,
    map,
    vertexColors,
    flatShading,
    side,
    transparent,
    opacity,
    alphaTest,
    depthWrite,
  })
}

/** A small picture of the boundary: white inside, black outside. The phone's graphics chip blurs its edge. */
export function boundaryMask(place: Place): DataTexture {
  const { min, max } = place.extent
  const data = new Uint8Array(MASK_SIDE * MASK_SIDE)
  for (let row = 0; row < MASK_SIDE; row++) {
    const n = min.n + ((row + 0.5) / MASK_SIDE) * (max.n - min.n)
    for (let column = 0; column < MASK_SIDE; column++) {
      const e = min.e + ((column + 0.5) / MASK_SIDE) * (max.e - min.e)
      data[row * MASK_SIDE + column] = contains(place.boundary, { e, n }) ? 255 : 0
    }
  }
  const mask = new DataTexture(data, MASK_SIDE, MASK_SIDE, RedFormat)
  mask.minFilter = LinearFilter
  mask.magFilter = LinearFilter
  mask.needsUpdate = true
  return mask
}
