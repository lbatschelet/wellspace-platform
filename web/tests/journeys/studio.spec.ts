import AxeBuilder from '@axe-core/playwright'
import type { Page } from '@playwright/test'

import { type Device, expect, newDevice, test } from './device'

test.use({ locale: 'en-GB' })

async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.flatMap(({ id, nodes }) => nodes.map((node) => `${id}: ${node.html}`))).toEqual([])
}

async function signIn(page: Page, device: Device | null) {
  await page.goto('/studio')
  if (device) await page.getByRole('button', { name: 'Sign in with a passkey' }).click()
  await expect(page.getByRole('heading', { name: 'Your projects' })).toBeVisible()
}

async function chooseLook(page: Page) {
  await page.getByRole('link', { name: 'Settings' }).click()
  await page.getByRole('radio', { name: 'Forest' }).check()
  await page.getByRole('button', { name: 'Use these colours' }).click()
  await expect(page.getByRole('button', { name: 'Use these colours' })).toBeDisabled()
  await page.getByLabel(/Beginning of the name/).fill('Limmat')
  await page.getByRole('button', { name: 'Use', exact: true }).click()
  await expect(page.locator('.ws-project-name em')).toHaveText('Limmat')
  await accessible(page)
}

async function drawPlace(page: Page) {
  await page.getByRole('link', { name: 'Places' }).click()
  await expect(page.getByRole('heading', { name: 'Places', exact: true })).toBeVisible()
  await page.getByLabel('Name', { exact: true }).fill('Limmatplatz')
  await page.getByRole('button', { name: 'Create place' }).click()
  await page.getByText('Outline only').click()
  const map = page.getByRole('application', { name: 'Map for drawing the area' })
  const zoomIn = page.getByRole('button', { name: 'Closer' })
  for (let step = 0; step < 4; step++) await zoomIn.click()
  for (const position of [
    { x: 200, y: 100 },
    { x: 500, y: 120 },
    { x: 480, y: 330 },
    { x: 210, y: 320 },
  ])
    await map.click({ position })
  await page.getByLabel('Credit').fill('Journey')
  await accessible(page)
  await page.getByRole('button', { name: 'Create this place' }).click()
  await expect(page.getByText('Ready')).toBeVisible()
  await page.getByRole('button', { name: 'Look at version 1' }).click()
  await expect(page.locator('.spot-map svg')).toBeVisible()
  await accessible(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click()
  await page.getByRole('button', { name: 'Rename' }).click()
  await page.getByLabel('New name').fill('Limmatplatz West')
  await page.getByRole('dialog').getByRole('button', { name: 'Rename' }).click()
  await expect(page.getByRole('heading', { name: 'Limmatplatz West' })).toBeVisible()
}

async function addQuestion(page: Page, type: string, label: string) {
  await page.getByRole('button', { name: type, exact: true }).click()
  await page.getByRole('dialog').getByLabel('Question').fill(label)
  await page.getByRole('button', { name: 'Add question' }).click()
}

async function writeSurvey(page: Page) {
  await page.getByRole('link', { name: 'Surveys' }).click()
  await page.getByLabel('Title').fill('Hitze am Limmatplatz')
  await page.getByRole('button', { name: 'Create survey' }).click()
  await expect(page.getByText('Before you can publish')).toBeVisible()
  await page.getByRole('button', { name: 'Place', exact: true }).click()
  await expect(page.getByLabel('Where people leave their answers')).toBeVisible()
  await page.getByText('Texts', { exact: true }).click()

  const info = page.getByRole('textbox', { name: /^Information/ })
  await info.fill('Worum geht es hier?')
  await info.press('Home')
  const tools = page.getByRole('group', { name: 'Format “Information”' })
  await tools.getByRole('button', { name: 'Bold' }).click()
  await info.press('End')
  await info.pressSequentially('\n\nMehr dazu')
  await tools.getByRole('button', { name: 'Link' }).click()
  await page.getByLabel('Web address').fill('www.stadt-zuerich.ch/hitze')
  await accessible(page)
  await page.getByRole('button', { name: 'Done' }).click()
  await expect(info).toHaveValue('**Worum** geht es hier?\n\nMehr [dazu](https://www.stadt-zuerich.ch/hitze)')
  await expect(page.getByRole('link', { name: 'dazu' })).toBeVisible()
  await accessible(page)
  await page.getByText('Questions', { exact: true }).click()
  await addQuestion(page, 'Slider', 'Wie wohl fühlst du dich?')
  await page
    .getByRole('dialog')
    .getByLabel(/left end/i)
    .fill('unwohl')
  await page
    .getByRole('dialog')
    .getByLabel(/right end/i)
    .fill('wohl')
  await accessible(page)
  await page.getByRole('button', { name: 'Done' }).click()

  await page.getByText('Place and display').click()
  await page.getByLabel('Where people leave their answers').selectOption('Limmatplatz West')

  await page.getByText('Stations', { exact: true }).click()
  await page.getByLabel('Name of a new station').fill('Brunnen')
  await page.getByRole('button', { name: 'Add station' }).click()
  await page.getByRole('button', { name: 'Set the position' }).click()
  await page.locator('.spot-map svg').click()
  await page.getByRole('button', { name: 'Use this spot and view' }).click()
  await accessible(page)
}

/** The next survey begins as a copy of the first, and gets a second language. */
async function copyAndTranslate(page: Page) {
  await page.getByRole('link', { name: 'Surveys' }).click()
  await page.getByRole('button', { name: 'Copy survey' }).click()
  await expect(page.getByRole('heading', { name: 'Hitze am Limmatplatz (copy)' })).toBeVisible()
  await expect(page.getByText('Nobody can see this survey yet.')).toBeVisible()
  await page.getByText('French', { exact: true }).click()
  await page.getByRole('button', { name: 'Save' }).click()
  await page.getByRole('button', { name: 'Wie wohl fühlst du dich?' }).click()
  await expect(page.getByLabel('Question (de)')).toHaveValue('Wie wohl fühlst du dich?')
  await page.getByLabel('Question (fr)').fill('Comment te sens-tu ici ?')
  await accessible(page)
  await page.getByRole('button', { name: 'Copy question' }).click()
  await expect(page.getByLabel('Question (de)')).toHaveValue('Wie wohl fühlst du dich? (copy)')
}

/** In German, although the studio is in English: only this project says it differently. */
async function changeButton(page: Page) {
  await page.getByRole('link', { name: 'App texts' }).click()
  await page.getByRole('combobox', { name: 'Language you are writing in' }).selectOption('de')
  await page.getByLabel('Mark a spot', { exact: true }).fill('Stelle wählen')
  await accessible(page)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('Everything is saved.')).toBeVisible()
}

test('someone who is invited gets in with a passkey, and later with a link', async ({
  page,
  browser,
  device,
}) => {
  await signIn(page, device)
  await page.getByLabel('Email').fill('bo@example.org')
  await page.getByRole('button', { name: 'Create link' }).click()
  const invitation = await page.getByLabel('Invitation link').inputValue()

  const context = await browser.newContext({ locale: 'en-GB' })
  const bo = await context.newPage()
  await newDevice(bo)
  await bo.goto(invitation)
  await bo.getByLabel('Your name').fill('Bo')
  await accessible(bo)
  await bo.getByRole('button', { name: 'Create passkey and join' }).click()
  await expect(bo.getByRole('heading', { name: 'Your projects' })).toBeVisible()
  await bo.getByRole('link', { name: 'Bo', exact: true }).click()
  await expect(bo.getByText(/not used since/)).toBeVisible()
  await accessible(bo)
  // The same device again: it says that it has a passkey for this account.
  await bo.getByRole('button', { name: 'Add a passkey' }).click()
  await expect(bo.getByText('There is already a passkey for this account here.')).toBeVisible()

  await page.getByRole('link', { name: 'See all accounts' }).click()
  const row = page.getByRole('row', { name: /bo@example\.org/ })
  await row.getByRole('button', { name: 'New link' }).click()
  const link = await page.getByLabel('Link for Bo').inputValue()
  await accessible(page)

  const other = await (await browser.newContext({ locale: 'en-GB' })).newPage()
  await newDevice(other)
  await other.goto(link)
  await accessible(other)
  await other.getByRole('button', { name: 'Create passkey' }).click()
  await expect(other.getByRole('heading', { name: 'Your projects' })).toBeVisible()
  // The device that was lost is out, also where it was still signed in.
  await bo.reload()
  await bo.getByRole('button', { name: 'Sign in with a passkey' }).click()
  await expect(bo.getByText('This passkey does not open an account here.')).toBeVisible()
})

test('an owner makes a place and a survey, someone answers, the owner reviews and downloads', async ({
  page,
  browser,
  device,
}) => {
  await signIn(page, device)
  await accessible(page)
  await page.getByLabel('Name', { exact: true }).fill('Limmatplatz study')
  await page.getByRole('button', { name: 'Create project' }).click()
  await chooseLook(page)
  await changeButton(page)
  await drawPlace(page)
  await writeSurvey(page)
  await page.getByRole('button', { name: 'Publish' }).click()
  await expect(page.getByText(/Participants see version 1/)).toBeVisible()
  await expect(page.getByText('Everything is saved.')).toBeVisible()
  await page.getByRole('link', { name: 'Links and QR codes' }).click()
  await accessible(page)
  const station = await page.getByRole('link', { name: /\/s\/.*\/brunnen/ }).getAttribute('href')
  await page.emulateMedia({ media: 'print' })
  await expect(page.getByRole('heading', { name: 'Brunnen' })).toBeVisible()
  for (const name of ['Without a station', 'Limmatplatz study'])
    await expect(page.getByText(name)).toBeHidden()
  await page.emulateMedia({ media: null })

  const phone = await browser.newPage({ locale: 'de-CH' })
  await phone.goto(station ?? '')
  await phone.getByRole('button', { name: 'Los geht’s' }).click()
  await expect(phone.locator('.screen')).toHaveCSS('--field', '#0e4a3b')
  await phone.getByRole('button', { name: 'Stelle wählen' }).click()
  await phone.locator('.place').click()
  await phone.getByRole('button', { name: 'Ja, weiter' }).click()
  await phone.getByRole('slider', { name: 'Wie wohl fühlst du dich?' }).press('End')
  await phone.getByRole('button', { name: 'Absenden' }).click()
  await expect(phone.getByText(/Danke/)).toBeVisible()

  await page.getByRole('link', { name: 'Surveys' }).click()
  await page.getByRole('link', { name: 'Overview' }).click()
  await expect(page.getByText(/^Most on .*: 1 answers$/)).toBeVisible()
  await page.getByText('All days as a table').click()
  await accessible(page)
  await page.getByRole('link', { name: 'Brunnen' }).click()
  await expect(page.getByText('100')).toBeVisible()
  await accessible(page)
  await page.getByRole('searchbox', { name: 'Search in the answers' }).fill('nothing like this')
  await expect(page.getByText('No answer fits the search and the filters.')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search in the answers' }).fill('brunnen')
  await page.getByRole('checkbox', { name: /Choose the answer/ }).check()
  await page.getByRole('button', { name: 'Approve', exact: true }).click()
  await expect(page.getByRole('cell', { name: 'Approved' })).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download' }).click()
  expect((await download).suggestedFilename()).toMatch(/\.zip$/)
  await copyAndTranslate(page)
})

test('unsaved work is not lost by a wrong click', async ({ page, device }) => {
  await signIn(page, device)
  await page.getByRole('link', { name: 'Hitze in Zürich' }).click()
  await page.getByRole('link', { name: 'Edit survey' }).click()
  await page.getByRole('textbox', { name: 'Title (de)' }).fill('Something else')
  await page.getByRole('link', { name: 'Places' }).click()
  await page.getByRole('button', { name: 'Stay here' }).last().click()
  await expect(page.getByRole('textbox', { name: 'Title (de)' })).toHaveValue('Something else')
})

test('every page of a project fits on a phone', async ({ page, device }) => {
  await signIn(page, device)
  await page.setViewportSize({ width: 360, height: 740 })
  await page.getByRole('link', { name: 'Hitze in Zürich' }).click()
  const fits = async (heading: string) => {
    await expect(page.getByRole('heading', { name: heading, exact: true, level: 1 })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth), heading).toBeLessThanOrEqual(360)
  }
  await fits('Surveys')
  await page.getByRole('link', { name: 'Overview' }).click()
  await fits('Hitze am Turbinenplatz')
  await page.getByRole('link', { name: 'Edit survey' }).click()
  await fits('Hitze am Turbinenplatz')
  await page.getByText('Stations', { exact: true }).click()
  await fits('Hitze am Turbinenplatz')
  await page.getByRole('link', { name: 'Links and QR codes' }).click()
  await fits('Hitze am Turbinenplatz')
  await page.getByRole('link', { name: 'Overview' }).click()
  await page.getByRole('link', { name: 'See answers' }).click()
  await fits('Answers')
  for (const name of ['Places', 'App texts', 'People', 'Changes', 'Settings']) {
    await page.getByRole('link', { name, exact: true }).click()
    await fits(name)
  }
})

test('two people cannot overwrite each other', async ({ page, context, device }) => {
  await signIn(page, device)
  await page.getByRole('link', { name: 'Hitze in Zürich' }).click()
  await page.getByRole('link', { name: 'Edit survey' }).click()
  const info = (of: Page) => of.getByRole('textbox', { name: /^Information/ })
  await info(page).fill('Mine')
  const other = await context.newPage()
  await other.goto(page.url())
  await info(other).fill('Theirs')
  await other.getByRole('button', { name: 'Save' }).click()
  await expect(other.getByText('Everything is saved.')).toBeVisible()
  await page.getByRole('button', { name: 'Save' }).click()
  await page.getByRole('button', { name: /load the other version/ }).click()
  await expect(info(page)).toHaveValue('Theirs')
})

test.describe('in German', () => {
  test.use({ locale: 'de-CH' })

  test('the studio speaks German, also when something is wrong, and remembers a choice', async ({
    page,
    device,
  }) => {
    await page.goto('/studio')
    await expect(page.locator('html')).toHaveAttribute('lang', 'de')
    const signIn = page.getByRole('button', { name: 'Mit Passkey anmelden' })
    await device?.confirm(false)
    await signIn.click()
    await expect(
      page.getByText('Es wurde kein Passkey bestätigt. Bitte versuche es noch einmal.'),
    ).toBeVisible()
    await accessible(page)
    await device?.confirm(true)
    await signIn.click()
    await expect(page.getByRole('heading', { name: 'Deine Projekte' })).toBeVisible()
    await accessible(page)
    await page.getByLabel('Sprache des Studios').selectOption('English')
    await expect(page.getByRole('heading', { name: 'Your projects' })).toBeVisible()
    await page.reload()
    await expect(page.getByRole('heading', { name: 'Your projects' })).toBeVisible()
  })
})
