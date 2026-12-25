// The survey app must open quickly on a phone with a slow connection: at most 0.4 MB.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { gzipSync } from 'node:zlib'

const LIMIT = 400_000
const assets = join(import.meta.dirname, '../apps/survey/dist/assets')
const bytes = readdirSync(assets)
  .filter((name) => /\.(js|css|woff2)$/.test(name))
  // Fonts are compressed already.
  .map(
    (name) =>
      (name.endsWith('.woff2') ? readFileSync : (path) => gzipSync(readFileSync(path)))(join(assets, name))
        .length,
  )
  .reduce((sum, size) => sum + size, 0)

console.log(`Survey app: ${Math.round(bytes / 1000)} of ${LIMIT / 1000} kB`)
if (bytes > LIMIT) process.exit(1)
