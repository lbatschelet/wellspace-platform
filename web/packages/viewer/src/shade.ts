import {
  type Box3,
  DepthTexture,
  DoubleSide,
  LessEqualCompare,
  LinearFilter,
  type Material,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  type Object3D,
  OrthographicCamera,
  RedFormat,
  Scene,
  Sphere,
  Vector3,
  type WebGLRenderer,
  WebGLRenderTarget,
} from 'three'

import type { Kind } from './paint'
import type { Sun } from './sun'

/** Dots on each side of the picture that the sun sees. For a place of 500 metres one covers 30 cm. */
const SIDE = 2048
/** From the camera's numbers, -1 to 1, to those of a picture, 0 to 1. */
const TO_PICTURE = new Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1)

/**
 * The shadows of houses and trees. The place is drawn once as the sun sees it, and only how far away each dot is
 * gets kept. What lies farther away than its dot is in the shade. That picture is drawn again only when the sun has
 * moved, so shadows cost a phone little while somebody looks around.
 */
export class Shade {
  /** For the programs that draw the place, see `sunlight`. */
  readonly uniforms
  private readonly target = new WebGLRenderTarget(SIDE, SIDE, { format: RedFormat })
  private readonly casters = new Scene()
  private readonly materials: Material[] = []
  private readonly eye: OrthographicCamera
  private readonly around: Sphere

  constructor(
    private readonly renderer: WebGLRenderer,
    place: Box3,
  ) {
    this.around = place.getBoundingSphere(new Sphere())
    const { radius } = this.around
    this.eye = new OrthographicCamera(-radius, radius, radius, -radius, 0, 2 * radius)
    const depth = new DepthTexture(SIDE, SIDE)
    depth.compareFunction = LessEqualCompare
    depth.minFilter = LinearFilter
    depth.magFilter = LinearFilter
    this.target.depthTexture = depth
    this.uniforms = {
      uShade: { value: depth },
      uToShade: { value: new Matrix4() },
      uShadeDepth: { value: 2 * radius },
      uToSun: { value: new Vector3() },
      uSunny: { value: false },
    }
    // Some graphics chips draw nothing at all while a program knows a picture that was never drawn.
    this.draw()
  }

  /** Houses and trees of this piece throw shadows from now on. The aerial image lies flat and throws none. */
  cast(piece: Object3D): void {
    piece.updateWorldMatrix(true, true)
    piece.traverse((object) => {
      if (!(object instanceof Mesh)) return
      const mesh = object as Mesh
      if (mesh.material instanceof MeshLambertMaterial) this.casters.add(this.twin(mesh, mesh.material))
    })
  }

  /** Null draws no shadows. */
  shine(sun: Sun | null): void {
    this.uniforms.uSunny.value = sun !== null
    if (!sun) return
    const height = MathUtils.degToRad(sun.height)
    const azimuth = MathUtils.degToRad(sun.azimuth)
    const { center, radius } = this.around
    const toSun = this.uniforms.uToSun.value
    toSun.set(Math.sin(azimuth) * Math.cos(height), Math.cos(azimuth) * Math.cos(height), Math.sin(height))
    this.eye.position.copy(center).addScaledVector(toSun, radius)
    this.eye.lookAt(center)
    this.eye.updateMatrixWorld()
    this.uniforms.uToShade.value
      .copy(TO_PICTURE)
      .multiply(this.eye.projectionMatrix)
      .multiply(this.eye.matrixWorldInverse)
    this.draw()
  }

  /** The shapes belong to the place and stay. */
  dispose(): void {
    for (const material of this.materials) material.dispose()
    this.uniforms.uShade.value.dispose()
    this.target.dispose()
  }

  /** The same shape at the same spot, drawn as simply as possible. Of leaves, the gaps count too. */
  private twin(mesh: Mesh, { map, alphaTest }: MeshLambertMaterial): Mesh {
    const material = new MeshBasicMaterial({ map, alphaTest, side: DoubleSide })
    this.materials.push(material)
    const copy = mesh.clone()
    copy.material = material
    copy.frustumCulled = false
    copy.matrixAutoUpdate = false
    copy.matrix.copy(mesh.matrixWorld)
    return copy
  }

  private draw(): void {
    this.renderer.setRenderTarget(this.target)
    this.renderer.render(this.casters, this.eye)
    this.renderer.setRenderTarget(null)
  }
}

/**
 * Metres that something may lie behind what the sun sees and still count as lit. The sun sees the coarse view of the
 * place, and the detail that people see lies up to a metre beside it.
 */
const TOLERANCE: Record<Kind, string> = { photo: '0.3', thing: '1.2', tree: '2.0' }

/** A side that is turned away from the sun is dark, and one that the sun only grazes nearly so. */
const FACING = `
  vec3 outwards = normalize(cross(dFdx(vPlace), dFdy(vPlace)));
  float facing = smoothstep(0.02, 0.15, dot(outwards, uToSun));`

/** The function `sunlight` for the graphics chip: how much sun reaches the dot at `vPlace`, from 0 to 1. */
export const sunlight = (kind: Kind) => `
uniform highp sampler2DShadow uShade;
uniform mat4 uToShade;
uniform float uShadeDepth;
uniform vec3 uToSun;
uniform bool uSunny;
float sunlight() {
  if (!uSunny) return 1.0;
  ${kind === 'thing' ? FACING : 'float facing = 1.0;'}
  vec3 at = (uToShade * vec4(vPlace, 1.0)).xyz;
  at.z -= ${TOLERANCE[kind]} / uShadeDepth;
  float lit = 0.0;
  for (int i = 0; i < 4; i++)
    lit += texture(uShade, at + vec3(float(i / 2) - 0.5, float(i % 2) - 0.5, 0.0) * vec3(vec2(1.0 / ${String(SIDE)}.0), 0.0));
  return facing * lit / 4.0;
}`
