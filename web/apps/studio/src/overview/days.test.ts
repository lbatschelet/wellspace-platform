import { afterEach, expect, it, vi } from 'vitest'

import { MOST_DAYS, spans, swissToday } from './days'

const day = (on: string, answers: number) => ({ day: on, begun: 5, sent: 5, answers })

afterEach(() => {
  vi.useRealTimers()
})

it('[V11] shows every day from the first answer on, also those without any', () => {
  const days = [day('2027-06-27', 0), day('2027-06-29', 4), day('2027-07-01', 2)]
  expect(spans(days, '2027-07-02')).toEqual([
    { first: '2027-06-29', last: '2027-06-29', answers: 4 },
    { first: '2027-06-30', last: '2027-06-30', answers: 0 },
    { first: '2027-07-01', last: '2027-07-01', answers: 2 },
    { first: '2027-07-02', last: '2027-07-02', answers: 0 },
  ])
  expect(spans([day('2027-06-27', 0)], '2027-07-02')).toEqual([])
})

it('keeps what came in after midnight while the page thinks it is still yesterday', () => {
  const days = [day('2027-07-01', 1), day('2027-07-02', 3)]
  expect(spans(days, '2027-07-01').map(({ first, answers }) => [first, answers])).toEqual([
    ['2027-07-01', 1],
    ['2027-07-02', 3],
  ])
})

it('puts long times together by week, from Monday to Sunday', () => {
  // 62 days from the first to the last of them, then one more.
  expect(spans([day('2027-06-02', 1)], '2027-08-02')).toHaveLength(MOST_DAYS)
  const days = [day('2027-06-02', 1), day('2027-06-06', 2), day('2027-06-07', 4), day('2027-08-03', 8)]
  const weeks = spans(days, '2027-08-03')
  expect(weeks).toHaveLength(10)
  expect(weeks.slice(0, 2)).toEqual([
    { first: '2027-05-31', last: '2027-06-06', answers: 3 },
    { first: '2027-06-07', last: '2027-06-13', answers: 4 },
  ])
  // The current week ends today.
  expect(weeks.at(-1)).toEqual({ first: '2027-08-02', last: '2027-08-03', answers: 8 })
  expect(spans([day('2027-06-06', 1)], '2027-08-15')[0]).toMatchObject({ first: '2027-05-31' })
  expect(spans([day('2027-06-07', 1)], '2027-08-15')[0]).toMatchObject({ first: '2027-06-07' })
})

it('begins a day when it begins in Switzerland', () => {
  vi.useFakeTimers({ now: new Date('2027-07-01T22:30:00Z') })
  expect(swissToday()).toBe('2027-07-02')
})
