import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const SURVEY = '/s/turbinenplatz'

async function open(page: Page, address = SURVEY) {
  await page.goto(address)
  await page.getByRole('button', { name: 'Los geht’s' }).click()
}

/** Marks the middle of the place and agrees to take part. */
async function markSpot(page: Page) {
  await page.getByRole('button', { name: 'Ort markieren' }).click()
  const place = await page.locator('.place').boundingBox()
  if (!place) throw new Error('no place')
  await page.mouse.click(place.x + place.width / 2, place.y + place.height / 2)
  await page.getByRole('button', { name: 'Ja, weiter' }).click()
}

/** Goes on to the question, past those that nobody has to answer. */
async function goTo(page: Page, question: string) {
  const group = page.getByRole('group', { name: question })
  while (!(await group.isVisible())) await page.getByRole('button', { name: 'Weiter', exact: true }).click()
}

/** Answers the first four questions and stays at the last of them. */
async function answer(page: Page) {
  await page.getByRole('slider', { name: 'Wie wohl fühlst du dich hier?' }).press('End')
  await goTo(page, 'Wie empfindest du die Temperatur gerade?')
  await page.getByRole('radio', { name: 'heiss', exact: true }).check()
  await goTo(page, 'Was beeinflusst das?')
  await page.getByRole('checkbox', { name: 'Schatten' }).check()
  await goTo(page, 'Was machst du hier?')
  await page.getByRole('radio', { name: 'Etwas anderes' }).check()
  await page.getByRole('textbox', { name: 'Bitte angeben' }).fill('Zmittag ässe')
}

/** Goes past the questions that are left and sends the answers. */
async function send(page: Page) {
  const button = page.getByRole('button', { name: 'Absenden' })
  while (!(await button.isVisible())) await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  await button.click()
}

async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.flatMap(({ id, nodes }) => nodes.map((node) => `${id}: ${node.html}`))).toEqual([])
}

test('a person marks a spot, answers, and takes the answer back', async ({ page }) => {
  await page.goto(SURVEY)
  await expect(page.getByRole('heading', { name: 'Hitze am Turbinenplatz' })).toBeVisible()
  await accessible(page)
  await page.getByRole('button', { name: 'Los geht’s' }).click()
  await accessible(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await accessible(page)

  await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  await expect(page.getByText('Bitte beantworte diese Frage.')).toBeVisible()
  await answer(page)
  await send(page)
  await expect(page.getByText(/Deine Antwort ist gespeichert/)).toBeVisible()
  await accessible(page)
  await page.getByRole('button', { name: 'Fertig' }).click()

  await page.getByRole('button', { name: 'Deine Stelle' }).click()
  await expect(page.getByText('Zmittag ässe')).toBeVisible()
  await expect(page.getByText('heiss', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Antwort zurückziehen' }).click()
  await page.getByRole('button', { name: 'Antwort zurückziehen' }).last().click()
  await expect(page.getByText('Deine Antwort ist gelöscht.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Deine Stelle' })).toHaveCount(0)
})

test('[A15] an answer given without internet is sent once the connection is back', async ({
  page,
  context,
}) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await context.setOffline(true)
  await send(page)
  await expect(page.getByText(/auf diesem Gerät gesichert/)).toBeVisible()
  const saved = page.waitForResponse((reply) => reply.request().method() === 'PUT' && reply.ok())
  await context.setOffline(false)
  await saved
})

test('[A15] an answer survives closing the page before it could be sent', async ({ page, context }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await context.setOffline(true)
  await send(page)
  await expect(page.getByText(/auf diesem Gerät gesichert/)).toBeVisible()
  await page.close()
  await context.setOffline(false)
  const later = await context.newPage()
  const saved = later.waitForResponse((reply) => reply.request().method() === 'PUT' && reply.ok())
  await later.goto(SURVEY)
  await saved
})

test('[A15] a photo waits with its answer until the connection is back', async ({ page, context }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await goTo(page, 'Was prägt diese Stelle?')
  const picture = {
    name: 'IMG_1.jpg',
    mimeType: 'image/jpeg',
    buffer: await page.screenshot({ type: 'jpeg' }),
  }
  await page.getByLabel('Foto machen').setInputFiles({ ...picture, buffer: Buffer.from('no picture') })
  await expect(page.getByText(/Dieses Bild kann nicht gelesen werden/)).toBeVisible()
  await accessible(page)
  await page.getByLabel('Foto machen').setInputFiles(picture)
  await expect(page.getByRole('img', { name: 'Foto' })).toBeVisible()
  await accessible(page)
  await context.setOffline(true)
  await send(page)
  await expect(page.getByText(/auf diesem Gerät gesichert/)).toBeVisible()
  await page.close()
  await context.setOffline(false)
  const later = await context.newPage()
  const photo = later.waitForResponse((reply) => reply.url().includes('/files/') && reply.ok())
  const saved = later.waitForResponse((reply) => reply.request().method() === 'PUT' && reply.ok())
  await later.goto(SURVEY)
  await photo
  const { answers } = (await saved).request().postDataJSON() as { answers: { question: string }[] }
  expect(answers.find(({ question }) => question === 'view')).toMatchObject({
    value: { photo: expect.stringMatching(/^[0-9a-f-]{36}$/) as unknown as string, lost: false },
  })
})

test('[A15] a recording can be heard, and waits with its answer until the connection is back', async ({
  page,
  context,
}) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await goTo(page, 'Was hörst du hier?')
  await page.getByRole('button', { name: 'Aufnehmen' }).click()
  await expect(page.getByRole('timer')).toHaveText('0:01 / 2:00')
  await accessible(page)
  await page.getByRole('button', { name: 'Aufnahme beenden' }).click()
  const player = page.locator('audio')
  await expect(player).toHaveAccessibleName('Sprachmemo')
  // The browser has read it, so our own rules let it.
  await expect.poll(() => player.evaluate((audio: HTMLAudioElement) => audio.readyState)).toBeGreaterThan(0)
  await accessible(page)
  await context.setOffline(true)
  await send(page)
  await expect(page.getByText(/auf diesem Gerät gesichert/)).toBeVisible()
  const sound = page.waitForResponse((reply) => reply.url().includes('/files/') && reply.ok())
  const saved = page.waitForResponse((reply) => reply.request().method() === 'PUT' && reply.ok())
  await context.setOffline(false)
  await sound
  const { answers } = (await saved).request().postDataJSON() as { answers: { question: string }[] }
  expect(answers.find(({ question }) => question === 'say')).toMatchObject({
    value: { voice: expect.stringMatching(/^[0-9a-f-]{36}$/) as unknown as string, lost: false },
  })
})

/** Goes through all questions and says which ones they are. */
async function questions(page: Page, next: string) {
  const found: (string | null)[] = []
  const question = page.locator('[id^=question-]')
  const button = page.getByRole('button', { name: next, exact: true })
  await page.getByRole('slider').press('End')
  for (;;) {
    found.push(await question.getAttribute('id'))
    if (!(await button.isVisible())) return found
    await button.click()
  }
}

test('[A2] the questions stay the same after a reload and in another language', async ({ page }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  const first = await questions(page, 'Weiter')
  await page.reload()
  await page.getByRole('combobox', { name: 'Sprache' }).selectOption('en')
  await page.getByRole('button', { name: 'Mark a spot' }).click()
  await page.locator('.place').click()
  await page.getByRole('button', { name: 'Yes, continue' }).click()
  // No consent is asked for again: it is still the same visit.
  await expect(page.getByRole('group', { name: 'How comfortable do you feel here?' })).toBeVisible()
  expect(first).toHaveLength(7)
  expect(await questions(page, 'Next')).toEqual(first)
})

test('[A16] a slider shows no handle until one taps it, and takes the spot under the finger', async ({
  page,
}) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  const slider = page.getByRole('slider')
  const rail = page.locator('.ws-slider')
  await expect(rail).toHaveAttribute('data-handle', 'false')
  await expect(slider).toHaveAttribute('aria-valuetext', '–')
  const box = await slider.boundingBox()
  if (!box) throw new Error('no slider')
  // Beside the middle, where the browser believes its handle to be.
  await slider.click({ position: { x: box.width / 2 - 25, y: box.height / 2 } })
  await expect(rail).toHaveAttribute('data-handle', 'true')
  const expected = 50 - (25 / (box.width - 76)) * 100
  expect(Math.abs(Number(await slider.inputValue()) - expected)).toBeLessThan(1)
})

test('unsaved answers are not thrown away without asking', async ({ page }) => {
  await open(page, `${SURVEY}/brunnen`)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'Weiter ausfüllen' }).last().click()
  await expect(page.getByRole('textbox', { name: 'Bitte angeben' })).toHaveValue('Zmittag ässe')
})

test('[A14] a spot outside the area is refused at once', async ({ page }) => {
  await open(page)
  await page.getByRole('button', { name: 'Ort markieren' }).click()
  await page.locator('.place').click({ position: { x: 6, y: 300 } })
  await expect(page.getByText('Diese Stelle liegt ausserhalb des Gebiets.')).toBeVisible()
  await expect(page.getByRole('dialog')).toHaveCount(0)
})

test('[A17] a shared tablet remembers nothing', async ({ page }) => {
  await page.clock.install()
  await open(page, '/kiosk/turbinenplatz/brunnen')
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  const reloaded = page.waitForEvent('load')
  await page.clock.fastForward(61_000)
  await reloaded
  await expect(page.getByRole('button', { name: 'Los geht’s' })).toBeVisible()
  const stored = await page.evaluate(() => localStorage.length + sessionStorage.length)
  expect(stored).toBe(0)
})

test('[U8] a shared tablet goes from one person to the next', async ({ page }) => {
  await open(page, '/kiosk/turbinenplatz/brunnen')
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await send(page)
  // The map has such a button too, already while the answer is being sent.
  const thanks = page.getByRole('dialog', { name: 'Danke!' })
  await thanks.getByRole('button', { name: 'Nächste Person' }).click()
  await page.getByRole('button', { name: 'Los geht’s' }).click()
  await expect(page.getByRole('heading', { name: 'Schau dich um und markiere eine Stelle.' })).toBeVisible()
  await markSpot(page)
  // Everybody is asked for consent anew.
  await expect(page.getByRole('button', { name: 'Einverstanden, weiter' })).toBeVisible()
})

test('[D7] the credit for the map data is always shown', async ({ page }) => {
  await open(page)
  await expect(page.getByText('Umriss von Hand gezeichnet')).toBeVisible()
})

test('an unknown address says so', async ({ page }) => {
  await page.goto('/s/gibt-es-nicht')
  await expect(page.getByText('Unter dieser Adresse gibt es keine Umfrage.')).toBeVisible()
})
