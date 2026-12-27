import {
  Color,
  DataTexture,
  InstancedMesh,
  LinearFilter,
  type Material,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  MeshStandardMaterial,
  type Object3D,
  RedFormat,
  Vector2,
  Vector4,
} from 'three'

import { IN_THE_SHADE, type Kind, PAINTS, SKY } from './paint'
import { contains } from './ring'
import { type Shade, sunlight } from './shade'
import type { Place } from './types'

const MASK_SIDE = 256
const EVERYTHING = 1e6

const VERTEX = `
#include <project_vertex>
vec4 placeAt = vec4(transformed, 1.0);
vTree = 0.0;
#ifdef USE_INSTANCING
  placeAt = instanceMatrix * placeAt;
  vTree = fract(sin(dot(floor(instanceMatrix[3].xy * 0.5), vec2(12.99, 78.23))) * 43758.5);
#endif
vPlace = (modelMatrix * placeAt).xyz;
`
const HIDE = `
void main() {
  if (vPlace.z > uFloor.y) discard;
`
const PAINT = `
#include <dithering_fragment>
float outside = 1.0 - texture2D(uMask, (vPlace.xy - uMaskArea.xy) / uMaskArea.zw).r;
gl_FragColor.rgb = paint(gl_FragColor.rgb) * mix(vec3(${IN_THE_SHADE.join(', ')}), vec3(1.0), sunlight());
float below = vPlace.z < uFloor.x ? 0.75 : 0.0;
gl_FragColor.rgb = mix(gl_FragColor.rgb, uSky, max(outside * 0.6, below));
`

/**
 * How the place is drawn: in the light colours of a map. Outside the boundary it fades into the sky, so that one
 * sees where answers may go. Above the chosen floor nothing is drawn, below it everything is faint.
 */
export class Look {
  private readonly uniforms

  constructor(place: Place, shade: Shade['uniforms']) {
    const { min, max } = place.extent
    const area = new Vector4(min.e - place.origin.e, min.n - place.origin.n, max.e - min.e, max.n - min.n)
    this.uniforms = {
      ...shade,
      uMask: { value: boundaryMask(place) },
      uMaskArea: { value: area },
      uFloor: { value: new Vector2(-EVERYTHING, EVERYTHING) },
      uSky: { value: new Color(SKY).convertLinearToSRGB() },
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
      mesh.material = this.adapt(simpler(before), kindOf(mesh, before))
      if (mesh.material !== before) before.dispose()
    })
  }

  dispose(): void {
    this.uniforms.uMask.value.dispose()
  }

  private adapt(material: Material, kind: Kind): Material {
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, this.uniforms)
      shader.vertexShader = `varying vec3 vPlace; varying float vTree;\n${shader.vertexShader}`.replace(
        '#include <project_vertex>',
        VERTEX,
      )
      const names =
        'varying vec3 vPlace; varying float vTree; uniform sampler2D uMask; uniform vec4 uMaskArea; uniform vec2 uFloor; uniform vec3 uSky;'
      shader.fragmentShader = `${names}\n${sunlight(kind)}\n${PAINTS[kind]}\n${shader.fragmentShader}`
        .replace('void main() {', HIDE)
        .replace('#include <dithering_fragment>', PAINT)
    }
    material.customProgramCacheKey = () => `place ${kind}`
    return material
  }
}

/** Only the aerial image is drawn without light. Only trees come as many copies of one shape. */
function kindOf(mesh: Mesh, material: Material): Kind {
  if (mesh instanceof InstancedMesh) return 'tree'
  return material instanceof MeshBasicMaterial && material.map ? 'photo' : 'thing'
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
