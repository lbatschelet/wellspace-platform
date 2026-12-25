import { Mesh, type Object3D, Texture } from 'three'

/**
 * Hands the images of new pieces to the graphics chip, one with each picture. A place changes from coarse to
 * fine in one go. If all images were handed over in that moment, a phone would stand still for seconds.
 */
export class Uploads {
  private queue: Promise<void> = Promise.resolve()

  constructor(private readonly upload: (image: Texture) => void) {}

  /** Resolves when all images of this piece are on the graphics chip. */
  async prepare(piece: Object3D): Promise<void> {
    await Promise.all([...imagesOf(piece)].map((image) => this.inTurn(image)))
  }

  private inTurn(image: Texture): Promise<void> {
    this.queue = this.queue.then(nextPicture).then(() => {
      this.upload(image)
    })
    return this.queue
  }
}

function nextPicture(): Promise<void> {
  return new Promise((resolve) => {
    requestAnimationFrame(() => {
      resolve()
    })
  })
}

function imagesOf(piece: Object3D): Set<Texture> {
  const images = new Set<Texture>()
  piece.traverse((object) => {
    if (!(object instanceof Mesh)) return
    const { material } = object as Mesh
    for (const one of Array.isArray(material) ? material : [material])
      if ('map' in one && one.map instanceof Texture) images.add(one.map as Texture)
  })
  return images
}
