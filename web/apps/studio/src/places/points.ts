export const FIELDS = [
  { key: 'x', label: 'Model X' },
  { key: 'y', label: 'Model Y' },
  { key: 'z', label: 'Model Z' },
  { key: 'e', label: 'East' },
  { key: 'n', label: 'North' },
  { key: 'h', label: 'Height' },
] as const

export type PointTexts = Record<(typeof FIELDS)[number]['key'], string>

export const EMPTY_POINT: PointTexts = { x: '', y: '', z: '', e: '', n: '', h: '' }

export interface ReferencePoint {
  model: [number, number, number]
  position: { e: number; n: number; h: number }
}

/** Reads numbers the way people write them: 2’681’400.5, 2 681 400,5. */
export function readNumber(text: string): number {
  const plain = text.replaceAll(/['’\s]/g, '').replace(',', '.')
  return plain === '' ? NaN : Number(plain)
}

/** The points, once every field holds a number. Null before that. */
export function complete(points: readonly PointTexts[]): ReferencePoint[] | null {
  const read = points.map((point) => FIELDS.map(({ key }) => readNumber(point[key])))
  if (read.flat().some((number) => !Number.isFinite(number))) return null
  return read.map(([x = 0, y = 0, z = 0, e = 0, n = 0, h = 0]) => ({
    model: [x, y, z],
    position: { e, n, h },
  }))
}
