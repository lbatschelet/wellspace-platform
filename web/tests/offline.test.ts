import { expect, it } from 'vitest'

it('keeps tests away from the internet', async () => {
  const refused = await fetch('https://192.0.2.1/').then(
    () => null,
    (error: unknown) => (error as Error).cause,
  )
  expect(refused).toMatchObject({ message: 'Tests must not use the internet: 192.0.2.1' })
})
