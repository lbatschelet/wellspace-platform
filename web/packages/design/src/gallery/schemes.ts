import { SCHEMES, type SchemeName } from '..'

const NAMES: Record<SchemeName, string> = {
  lake: 'Lake',
  forest: 'Forest',
  sun: 'Sun',
  brick: 'Brick',
  plum: 'Plum',
  blossom: 'Blossom',
  ice: 'Ice',
  night: 'Night',
}

export const NAMED_SCHEMES = (Object.keys(SCHEMES) as SchemeName[]).map((name) => ({
  ...SCHEMES[name],
  label: NAMES[name],
}))
