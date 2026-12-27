import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'

export const SURVEY = '/s/turbinenplatz'

export async function open(page: Page, address = SURVEY) {
  await page.goto(address)
  await page.getByRole('button', { name: 'Los geht’s' }).click()
}

/** Marks the middle of the place and agrees to take part. */
export async function markSpot(page: Page) {
  await page.getByRole('button', { name: 'Ort markieren' }).click()
  const place = await page.locator('.place').boundingBox()
  if (!place) throw new Error('no place')
  await page.mouse.click(place.x + place.width / 2, place.y + place.height / 2)
  await page.getByRole('button', { name: 'Ja, weiter' }).click()
}

/** Goes on to the question, past those that nobody has to answer. */
export async function goTo(page: Page, question: string) {
  const group = page.getByRole('group', { name: question })
  while (!(await group.isVisible())) await page.getByRole('button', { name: 'Weiter', exact: true }).click()
}

/** Answers the first four questions and stays at the last of them. */
export async function answer(page: Page) {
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
export async function send(page: Page) {
  const button = page.getByRole('button', { name: 'Absenden' })
  while (!(await button.isVisible())) await page.getByRole('button', { name: 'Weiter', exact: true }).click()
  await button.click()
}

export async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.flatMap(({ id, nodes }) => nodes.map((node) => `${id}: ${node.html}`))).toEqual([])
}
