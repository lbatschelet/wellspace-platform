import type { DayNumbers } from '@wellspace/api'

/** One bar: what came in from one day to another, both as in 2027-07-01 and both included. */
export interface Span {
  first: string
  last: string
  answers: number
}

/** More days than this cannot be told apart on a phone, so they are put together by week. */
export const MOST_DAYS = 62
const WEEK = 7

const later = (day: string, by: number): string => {
  const date = new Date(day)
  date.setUTCDate(date.getUTCDate() + by)
  return date.toISOString().slice(0, 10)
}

/** Today in Switzerland, where every day of a survey begins and ends. */
export const swissToday = (): string => new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Zurich' })

/**
 * Every day from the first answer until this one, or until the last answer if that came later. Also those on
 * which nothing came. Long times by the week.
 */
export function spans(days: readonly DayNumbers[], today: string): Span[] {
  const given = days.filter(({ answers }) => answers > 0)
  const start = given[0]?.day
  if (start === undefined) return []
  const until = given.reduce((end, { day }) => (day > end ? day : end), today)
  const byWeek = later(start, MOST_DAYS) <= until
  const length = byWeek ? WEEK : 1
  const monday = later(start, -((new Date(start).getUTCDay() + WEEK - 1) % WEEK))
  const found: Span[] = []
  for (let first = byWeek ? monday : start; first <= until; first = later(first, length)) {
    const end = later(first, length - 1)
    const last = end < until ? end : until
    const within = given.filter(({ day }) => day >= first && day <= last)
    found.push({ first, last, answers: within.reduce((sum, { answers }) => sum + answers, 0) })
  }
  return found
}
