/** Enough to recognise a place, and small enough for a slow connection. */
export const LONGEST_SIDE = 1600
const QUALITY = 0.8

/**
 * Draws the photo anew, smaller. The copy has no hidden data: no place, no time, no device.
 * Rejects if the browser cannot read the file.
 */
export async function shrink(file: Blob): Promise<Blob> {
  const picture = await createImageBitmap(file)
  const factor = Math.min(1, LONGEST_SIDE / Math.max(picture.width, picture.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(picture.width * factor)
  canvas.height = Math.round(picture.height * factor)
  // Phones give no canvas when their memory is full. Nothing may be sent then: the copy would be black.
  const pen = canvas.getContext('2d')
  if (!pen) throw new Error('There is nothing to draw on')
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height)
  picture.close()
  return new Promise((resolve, reject) => {
    const done = (copy: Blob | null) => {
      if (copy) resolve(copy)
      else reject(new Error('The photo could not be written'))
    }
    canvas.toBlob(done, 'image/jpeg', QUALITY)
  })
}
