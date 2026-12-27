import './viewer.css'

import {
  Box3,
  Color,
  DirectionalLight,
  HemisphereLight,
  MathUtils,
  Mesh,
  MeshLambertMaterial,
  Scene,
  Shape,
  ShapeGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from 'three'

import { credits } from './credits'
import { Daylight } from './daylight'
import { fetchPlace } from './fetchPlace'
import { Gestures } from './gestures'
import { Glide } from './glide'
import { Look } from './look'
import { Model } from './model'
import { SKY } from './paint'
import { type Cluster, Pins } from './pins'
import { type Pixel, Rig } from './rig'
import { contains } from './ring'
import type { CreateViewer, Marker, Place, PlaceViewer, Position, View, ViewerEvents } from './types'

const SHARPEST = 2
const CLOSER = 0.45

/** The real 3D view. It draws only when something has changed, which saves the battery. */
class SceneViewer implements PlaceViewer {
  private readonly frame = document.createElement('div')
  private readonly renderer: WebGLRenderer
  private readonly scene = new Scene()
  private readonly rig = new Rig()
  private readonly gestures: Gestures
  private readonly glide = new Glide(this.rig, () => {
    this.draw()
  })
  private readonly pins: Pins
  private readonly resizing: ResizeObserver
  private place: Place | null = null
  private origin: Position = { e: 0, n: 0, h: 0 }
  /** What one sees of a place without a model. */
  private plate: Mesh | null = null
  private look: Look | null = null
  private daylight: Daylight | null = null
  private model: Model | null = null
  private placing = false
  private waiting = 0
  private gone = false

  constructor(
    private readonly element: HTMLElement,
    private readonly events: ViewerEvents,
  ) {
    this.renderer = new WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, SHARPEST))
    const canvas = this.renderer.domElement
    canvas.tabIndex = 0
    this.scene.background = new Color(SKY)
    this.scene.add(new HemisphereLight('#ffffff', '#d9d4ca', 2.3), sun())
    this.pins = new Pins(this.rig, (marker) => this.toScene(marker.position), this.onCluster)
    this.gestures = new Gestures(canvas, this.rig, { onChange: this.onGesture, onTap: this.onTap })
    this.frame.className = 'viewer'
    this.frame.append(canvas, this.pins.layer)
    element.replaceChildren(this.frame)
    this.resizing = new ResizeObserver(this.onResize)
    this.resizing.observe(this.frame)
    this.onResize()
  }

  async load(url: string): Promise<Place> {
    const place = await fetchPlace(url)
    if (this.gone) return place
    this.clear()
    this.place = place
    this.origin = place.origin
    const { min, max } = place.extent
    const [low, high] = [this.toScene(min), this.toScene(max)]
    this.rig.limit(new Vector2(low.x, low.y), new Vector2(high.x, high.y))
    this.show()
    this.frame.append(credits(place.credits))
    if (place.tileset === null) {
      this.plate = plate(place)
      this.scene.add(this.plate)
      this.draw()
      return place
    }
    const tileset = new URL(place.tileset, new URL(url, window.location.href)).toString()
    const daylight = new Daylight(this.renderer, new Box3(low, high), place.origin, this.draw)
    this.daylight = daylight
    this.look = new Look(place, daylight.uniforms)
    this.model = new Model(tileset, this.renderer, this.rig, this.look, {
      onChange: this.draw,
      onBytes: this.counted(place.size.first_view_bytes),
    })
    this.scene.add(this.model.group)
    this.draw()
    daylight.cast(await this.model.recognisable)
    return place
  }

  setMarkers(markers: readonly Marker[]): void {
    this.pins.setMarkers(markers)
    this.draw()
  }

  setDraft(position: Position | null): void {
    this.pins.setDraft(position && this.toScene(position))
    this.draw()
  }

  setPlacing(on: boolean): void {
    this.placing = on
    this.renderer.domElement.style.cursor = on ? 'crosshair' : 'grab'
  }

  setFloor(index: number | null): void {
    const floor = index === null ? undefined : this.place?.floors[index]
    this.look?.setFloor(floor ? { from: floor.from - this.origin.h, to: floor.to - this.origin.h } : null)
    this.daylight?.setIndoors(floor !== undefined)
    this.draw()
  }

  focus(position: Position, coveredBelow: boolean): void {
    this.glide.closeTo(this.toScene(position), coveredBelow)
  }

  show(view = this.place?.start_view): void {
    this.glide.stop()
    if (view) this.rig.look(this.toScene(view.target), view.distance, MathUtils.degToRad(view.bearing))
    this.draw()
  }

  view(): View {
    const bearing = MathUtils.euclideanModulo(MathUtils.radToDeg(this.rig.bearing), 360)
    return { target: this.toSwiss(this.rig.target), distance: this.rig.distance, bearing }
  }

  dispose(): void {
    this.gone = true
    this.glide.stop()
    cancelAnimationFrame(this.waiting)
    this.resizing.disconnect()
    this.gestures.dispose()
    this.clear()
    this.renderer.dispose()
    this.element.replaceChildren()
  }

  /** Turns bytes into the part of the first view that has arrived. It stays whole while details follow. */
  private counted(all: number): (bytes: number) => void {
    let arrived = 0
    return (bytes) => {
      arrived += bytes
      this.events.onProgress?.(Math.min(arrived / all, 1))
    }
  }

  private clear(): void {
    this.frame.querySelector('.viewer-credits')?.remove()
    if (this.model) this.scene.remove(this.model.group)
    if (this.plate) this.scene.remove(this.plate)
    this.model?.dispose()
    this.look?.dispose()
    this.daylight?.dispose()
    this.model = null
    this.look = null
    this.daylight = null
    this.plate = null
  }

  private toScene({ e, n, h }: Position): Vector3 {
    return new Vector3(e - this.origin.e, n - this.origin.n, h - this.origin.h)
  }

  private toSwiss({ x, y, z }: Vector3): Position {
    return { e: this.origin.e + x, n: this.origin.n + y, h: this.origin.h + z }
  }

  private readonly onResize = (): void => {
    const { clientWidth: x, clientHeight: y } = this.frame
    this.renderer.setSize(x, y)
    this.rig.resize({ x, y })
    this.draw()
  }

  private readonly onGesture = (): void => {
    this.glide.stop()
    this.draw()
  }

  private readonly onTap = (at: Pixel, taps: 1 | 2): void => {
    if (this.placing || taps === 2) this.choose(this.model ? this.model.pick(at) : this.pickPlate(at))
  }

  private choose(point: Vector3 | null): void {
    if (!this.place) return
    const position = point && this.toSwiss(point)
    if (position && contains(this.place.boundary, position)) this.events.onPlace?.(position)
    else this.events.onOutside?.()
  }

  private pickPlate(at: Pixel): Vector3 | null {
    const [hit] = this.rig.ray(at).intersectObjects(this.scene.children, false)
    return hit?.point ?? null
  }

  private readonly onCluster = ({ markers, at }: Cluster): void => {
    const [first] = markers
    if (markers.length === 1) this.events.onMarker?.(first.id)
    else {
      this.rig.look(at, this.rig.distance * CLOSER, this.rig.bearing)
      this.draw()
    }
  }

  /** Draws once with the next picture of the screen, however often it is called until then. */
  private readonly draw = (): void => {
    if (this.waiting || this.gone) return
    this.waiting = requestAnimationFrame(() => {
      this.waiting = 0
      this.model?.update()
      this.renderer.render(this.scene, this.rig.camera)
      this.pins.update()
    })
  }
}

function sun(): DirectionalLight {
  const light = new DirectionalLight('#fffaf0', 1.7)
  light.position.set(-0.5, -0.8, 1.1)
  return light
}

function plate(place: Place): Mesh {
  const ring = place.boundary.map(([e, n]) => new Vector2(e - place.origin.e, n - place.origin.n))
  return new Mesh(new ShapeGeometry(new Shape(ring)), new MeshLambertMaterial({ color: '#ffffff' }))
}

export const createSceneViewer: CreateViewer = (element, events) => new SceneViewer(element, events)
