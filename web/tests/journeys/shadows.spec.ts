import { readFile } from 'node:fs/promises'
import { join } from 'node:path'

import { expect, type Page, test } from '@playwright/test'

/** A house of 20 by 10 metres, 6 metres high. Its south-west corner is the origin of the place. */
const HOUSE = join(import.meta.dirname, '../../packages/viewer/testdata/house')
/** How the view opens on it, see place.json and rig.ts. */
const [DISTANCE, TILT, ANGLE] = [104, (50 * Math.PI) / 180, (45 * Math.PI) / 180]

/** Where a spot on the ground appears, from the middle of the screen, as parts of its height. */
function onScreen(east: number, north: number): { x: number; y: number } {
  const away = DISTANCE + north * Math.sin(TILT)
  const whole = 2 * Math.tan(ANGLE / 2) * away
  return { x: east / whole, y: (-north * Math.cos(TILT)) / whole }
}

async function open(page: Page, moment: string): Promise<void> {
  await page.clock.setFixedTime(moment)
  // Without floors: where one storey is shown alone, its roof is gone and there are no shadows.
  const place = { ...(JSON.parse(await readFile(join(HOUSE, 'place.json'), 'utf8')) as object), floors: [] }
  await page.route(/\/place\.json$/, (route) => route.fulfill({ json: place }))
  await page.route(/\/(tileset\.json|[\w-]+\.glb)$/, (route) =>
    route.fulfill({ path: join(HOUSE, new URL(route.request().url()).pathname.split('/').at(-1) ?? '') }),
  )
  await page.goto('/s/turbinenplatz')
  await page.getByRole('button', { name: 'Los geht’s' }).click()
}

/** How bright the picture is around these spots, from 0 to 255. */
async function brightness(page: Page, spots: { x: number; y: number }[]): Promise<number[]> {
  const picture = (await page.locator('.viewer canvas').screenshot()).toString('base64')
  return page.evaluate(
    async ([data, places]) => {
      const image = new Image()
      image.src = `data:image/png;base64,${data}`
      await image.decode()
      const canvas = new OffscreenCanvas(image.width, image.height)
      const pen = canvas.getContext('2d')
      if (!pen) throw new Error('no canvas')
      pen.drawImage(image, 0, 0)
      return places.map(({ x, y }) => {
        const [left, top] = [image.width / 2 + x * image.height, image.height / 2 + y * image.height]
        const dots = Array.from(pen.getImageData(left - 2, top - 2, 5, 5).data)
        return dots.reduce((sum, value) => sum + value, 0) / dots.length
      })
    },
    [picture, spots] as const,
  )
}

/** How much darker it is north of the house than south of it: 1 is the same. */
async function behind(page: Page): Promise<number> {
  const [north = 0, south = 1] = await brightness(page, [onScreen(10, 22), onScreen(10, -8)])
  return north / south
}

test('[D9] a house throws its shadow while the sun stands behind it', async ({ page }) => {
  await open(page, '2027-12-21T11:30Z')
  await expect.poll(() => behind(page)).toBeLessThan(0.9)
})

test('[D9] there are no shadows before the sun is up', async ({ page }) => {
  await open(page, '2027-12-21T06:30Z')
  await expect(page.locator('.viewer-credits')).toBeVisible()
  await page.waitForLoadState('networkidle')
  await expect.poll(() => behind(page)).toBeGreaterThan(0.97)
})
