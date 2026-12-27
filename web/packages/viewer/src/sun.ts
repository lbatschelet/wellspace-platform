import type { Position } from './types'

/** Angles in degrees. `azimuth` counts clockwise from north of the Swiss grid. */
export interface Sun {
  height: number
  azimuth: number
}

const NOON_2000 = Date.UTC(2000, 0, 1, 12)
const DAY_MS = 86_400_000
const DAYS_PER_CENTURY = 36_525
/** Of the earth's axis, in degrees. */
const TILT = 23.4365
const BERN = { e: 2_600_000, n: 1_200_000, longitude: 7.4396, latitude: 46.9524 }
const THOUSAND_KM = 1_000_000

const sin = (degrees: number) => Math.sin((degrees * Math.PI) / 180)
const cos = (degrees: number) => Math.cos((degrees * Math.PI) / 180)
const inDegrees = (radians: number) => (radians * 180) / Math.PI

/**
 * Where the sun stands, seen from a spot in Switzerland. The download uses the same formulas with a few smaller terms,
 * see server/src/wellspace/places/sun.py. The picture can do without them: the sun is ten times as wide as what they add.
 */
export function sunAt(spot: Pick<Position, 'e' | 'n'>, moment: Date): Sun {
  const { longitude, latitude } = toDegrees(spot)
  const days = (moment.getTime() - NOON_2000) / DAY_MS
  const { declination, rightAscension } = inTheSky(days / DAYS_PER_CENTURY)
  const hour = 280.46061837 + 360.98564736629 * days + longitude - rightAscension
  const height = Math.asin(sin(latitude) * sin(declination) + cos(latitude) * cos(declination) * cos(hour))
  const azimuth = Math.atan2(
    -sin(hour) * cos(declination),
    sin(declination) * cos(latitude) - sin(latitude) * cos(hour) * cos(declination),
  )
  const apart = (longitude - BERN.longitude) * sin(latitude)
  return { height: inDegrees(height), azimuth: (inDegrees(azimuth) - apart + 360) % 360 }
}

function inTheSky(centuries: number) {
  // The earth's path is an ellipse, so the sun runs ahead of its mean place or behind it.
  const ahead = 1.9146 * sin(357.5291 + 35999.0503 * centuries)
  const longitude = 280.4608 + 36000.7698 * centuries + ahead
  return {
    declination: inDegrees(Math.asin(sin(TILT) * sin(longitude))),
    rightAscension: inDegrees(Math.atan2(cos(TILT) * sin(longitude), cos(longitude))),
  }
}

function toDegrees(spot: Pick<Position, 'e' | 'n'>) {
  const [e, n] = [(spot.e - BERN.e) / THOUSAND_KM, (spot.n - BERN.n) / THOUSAND_KM]
  return {
    longitude: BERN.longitude + 13.136 * e,
    latitude: BERN.latitude + 8.995 * n,
  }
}
