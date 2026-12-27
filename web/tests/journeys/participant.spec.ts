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
  // Not with setOffline: in Safari's engine, that also blocks the photo that is already on the phone.
  await context.route('/api/**', (route) => route.abort())
  await send(page)
  await expect(page.getByText(/auf diesem Gerät gesichert/)).toBeVisible()
  await page.close()
  await context.unroute('/api/**')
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
  expect(first).toHaveLength(10)
  expect(await questions(page, 'Next')).toEqual(first)
})

test('[A16] a slider shows no handle until one taps it, and follows the finger', async ({ page }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  const slider = page.getByRole('slider')
  const handle = page.locator('.ws-slider-handle')
  const middle = async () => {
    const at = await handle.boundingBox()
    return at ? at.x + at.width / 2 : 0
  }
  await expect(handle).toHaveCount(0)
  // Neither colours nor a mark suggest an answer.
  const drawn = await page
    .locator('.ws-slider-track')
    .evaluate((track) => [
      getComputedStyle(track).backgroundImage,
      getComputedStyle(track, '::before').content,
      getComputedStyle(track, '::after').content,
    ])
  expect(drawn).toEqual(['none', 'none', 'none'])
  await expect(page.getByText('Tippe auf die Skala')).toBeVisible()
  await expect(slider).toHaveAttribute('aria-valuetext', '–')
  const box = await slider.boundingBox()
  if (!box) throw new Error('no slider')
  // Beside the middle, where the browser believes its handle to be.
  await slider.click({ position: { x: box.width / 2 - 25, y: box.height / 2 } })
  await expect(handle).toBeVisible()
  await expect(page.getByText('Tippe auf die Skala')).toBeHidden()
  const step = (box.width - 76) / 20
  await expect(slider).toHaveValue(String(5 * Math.round(10 - 25 / step)))
  // The handle stays under the finger between two steps, and settles on one of them.
  const between = box.x + 38 + 15.4 * step
  await page.mouse.move(await middle(), box.y + box.height / 2)
  await page.mouse.down()
  await page.mouse.move(between, box.y + box.height / 2, { steps: 5 })
  expect(Math.abs((await middle()) - between)).toBeLessThan(1)
  await page.mouse.up()
  await expect(slider).toHaveValue('75')
  await expect.poll(async () => Math.round((await middle()) - (box.x + 38 + 15 * step))).toBe(0)
})

test('statements of a question block come one by one and keep their answers', async ({ page }) => {
  await open(page)
  await markSpot(page)
  await page.getByRole('button', { name: 'Einverstanden, weiter' }).click()
  await answer(page)
  await goTo(page, 'Wie klingt es hier?')
  const statement = page.getByRole('group', { name: /^Die Geräusche sind/ })
  const given: Record<string, string> = {}
  for (const step of ['wenig', 'sehr', 'Weiss nicht']) {
    await expect(statement).toHaveCount(1)
    await accessible(page)
    await expect(page.getByRole('radio', { checked: true })).toHaveCount(0)
    await page.getByRole('radio', { name: step, exact: true }).check()
    given[(await statement.locator('legend').textContent()) ?? ''] = step
    await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  }
  expect(Object.keys(given)).toHaveLength(3)
  await page.getByRole('button', { name: 'Zurück' }).click()
  await expect(page.getByRole('radio', { name: 'Weiss nicht' })).toBeChecked()
  await send(page)
  await page.getByRole('button', { name: 'Fertig' }).click()
  await page.getByRole('button', { name: 'Deine Stelle' }).click()
  for (const [name, step] of Object.entries(given)) {
    await expect(page.getByText(`${name}: ${step}`)).toBeVisible()
  }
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
