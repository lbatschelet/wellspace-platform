import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const finding = async (page: Page) => {
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  return violations.map(({ id, nodes }) => `${id}: ${nodes.map(({ html }) => html).join('\n')}`)
}

const look = async (page: Page, name: string) => {
  // Waits for sheets to finish sliding in, whose half-transparent text would fail the contrast check.
  await page.evaluate(() =>
    Promise.all(document.getAnimations().map((animation) => animation.finished.catch(() => null))),
  )
  await page.screenshot({ path: test.info().outputPath(`${name}.png`) })
  expect(await finding(page)).toEqual([])
  // Not window.innerWidth: a phone zooms out to fit a page that is too wide, and that grows with it.
  const width = await page.evaluate(() => document.documentElement.scrollWidth)
  expect(width).toBeLessThanOrEqual(page.viewportSize()?.width ?? 0)
}

for (const name of ['studio', 'controls', 'foundations']) {
  test(`${name} is accessible and fits the screen`, async ({ page }) => {
    await page.goto(`/#${name}`)
    await page.evaluate(() => document.fonts.ready)
    await look(page, name)
    await page.screenshot({ path: test.info().outputPath(`${name}-full.png`), fullPage: true })
  })
}

test('a person can answer the four question types', async ({ page }) => {
  await page.goto('/#survey')
  await page.evaluate(() => document.fonts.ready)
  await look(page, 'survey')

  await page.getByRole('button', { name: 'Add your answer' }).click()
  await look(page, 'survey-place')
  await page.getByRole('button', { name: 'Street in 3D' }).click({ position: { x: 190, y: 250 } })
  await page.getByRole('button', { name: 'Next' }).click()
  await expect(page.getByRole('alert')).toHaveText('Please move or tap the slider')
  await look(page, 'question-error')

  await page.getByRole('slider').click({ position: { x: 280, y: 24 } })
  await expect(page.getByRole('alert')).toHaveCount(0)
  await look(page, 'question-slider')
  await page.getByRole('button', { name: 'Next' }).click()

  await page.getByRole('radio', { name: 'Something else' }).check()
  await page.getByRole('textbox', { name: 'Something else' }).fill('Visiting a friend')
  await look(page, 'question-choice')
  await page.getByRole('button', { name: 'Next' }).click()

  await page.getByRole('checkbox', { name: 'Shade' }).check()
  await page.getByRole('slider', { name: 'Shade' }).press('ArrowRight')
  await page.getByRole('checkbox', { name: 'Traffic' }).check()
  await look(page, 'question-influence')

  await page.keyboard.press('Escape')
  await look(page, 'question-leave')
  await page.getByRole('button', { name: 'Keep answering' }).last().click()

  await page.getByRole('button', { name: 'Next' }).click()
  await look(page, 'question-text')
  await page.getByRole('button', { name: 'Send answer' }).click()
  await expect(page.getByRole('status')).toHaveText('Thank you! Your answer is saved.')
})

for (const scheme of ['Forest', 'Sun', 'Brick', 'Plum', 'Blossom', 'Ice', 'Night']) {
  test(`the scheme ${scheme} can be read on every surface`, async ({ page }) => {
    await page.goto('/#controls')
    await page.getByRole('radio', { name: scheme }).check()
    await look(page, `controls-${scheme}`)
    await page.goto('/#survey')
    await page.getByRole('radio', { name: scheme }).check()
    await page.getByRole('button', { name: 'Add your answer' }).click()
    await page.getByRole('button', { name: 'Street in 3D' }).click({ position: { x: 190, y: 160 } })
    await page.getByRole('slider').click({ position: { x: 280, y: 40 } })
    await look(page, `slider-${scheme}`)
    await page.getByRole('button', { name: 'Next' }).click()
    await page.getByRole('radio', { name: 'I work here' }).check()
    await page.getByRole('button', { name: 'Next' }).click()
    await page.getByRole('checkbox', { name: 'Shade' }).check()
    await look(page, `influence-${scheme}`)
  })
}

test('a project can bring any colour of its own', async ({ page }) => {
  await page.goto('/#controls')
  await page.getByLabel('Your own colour').fill('#7a9a00')
  await look(page, 'own-colour')
  const colours = await page.evaluate(() => {
    const style = getComputedStyle(document.documentElement)
    return [style.getPropertyValue('--field'), style.getPropertyValue('--on-field')]
  })
  expect(colours).toEqual(['#7a9a00', '#000000'])
})

test('things can be put in order by dragging', async ({ page }) => {
  await page.goto('/#controls')
  const handle = page.getByRole('button', { name: 'Move Shade, 1 of 4' })
  await handle.scrollIntoViewIfNeeded()
  const from = await handle.boundingBox()
  const to = await page.getByRole('button', { name: 'Move Greenery, 3 of 4' }).boundingBox()
  if (!from || !to) throw new Error('The handles are not visible')
  await page.mouse.move(from.x + 20, from.y + 20)
  await page.mouse.down()
  await page.mouse.move(to.x + 20, to.y + 24, { steps: 8 })
  await page.mouse.up()
  await expect(page.getByRole('button', { name: 'Move Shade, 3 of 4' })).toBeVisible()
})

test('reads the two parts of a project’s name as one word', async ({ page }) => {
  await page.goto('/#survey')
  await expect(page.getByRole('heading', { level: 1 })).toHaveAccessibleName('wohlOpti')
  // The heading around it uses the wide cut, which has no bold.
  await expect(page.locator('.ws-project-name')).toHaveCSS('font-family', /^"Special Gothic",/)
})
