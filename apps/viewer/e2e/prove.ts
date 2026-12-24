/**
 * Shows that check.ts can fail. Breaks the viewer on purpose, one way at a
 * time, and requires the named step to fail each time. The source is put back
 * after each break, and nothing runs if it has uncommitted changes.
 *
 *   bun run e2e/prove.ts
 */

import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const SRC = join(import.meta.dir, '../src')

const BREAKS = [
  {
    what: 'plots on the map ignore clicks',
    file: 'screen-map.ts',
    from: "if (typeof id === 'string') onSelect(id)",
    to: "if (typeof id === 'number') onSelect(id)",
    page: 'plots',
    step: 'plot page: clicking a point on the map opens it and moves there',
  },
  {
    what: 'plot points are never drawn',
    file: 'screen-map.ts',
    from: "['literal', ['Point', 'MultiPoint']]",
    to: "['literal', ['MultiPoint']]",
    page: 'plots',
    step: 'plot page: clicking a point on the map opens it and moves there',
  },
  {
    what: 'saved marks are forgotten on reload',
    file: 'app.ts',
    from: 'overrides: loadMarks(storage, marks, ids) ?? {}',
    to: 'overrides: {}',
    page: 'map',
    step: 'map page: a mark survives a reload, and clear removes it',
  },
  {
    what: 'the alerts map opens far from the alerts',
    file: 'map.ts',
    from: 'return [west - pad, south - pad, east + pad, north + pad]',
    to: 'return [west + 1, south + 1, east + 1.1, north + 1.1]',
    page: 'map',
    step: 'map page: clicking an alert on the map opens it',
  },
]

const dirty = Bun.spawnSync(['git', 'status', '--porcelain', '--', SRC]).stdout.toString()
if (dirty) {
  console.error(`commit or stash these first, since this edits them:\n${dirty}`)
  process.exit(2)
}

let missed = 0
for (const { what, file, from, to, page, step } of BREAKS) {
  const path = join(SRC, file)
  const original = readFileSync(path, 'utf8')
  if (original.split(from).length !== 2) {
    console.error(`${file} no longer has exactly one "${from}"; update e2e/prove.ts`)
    process.exit(2)
  }
  let output: string
  let exitCode: number
  try {
    writeFileSync(path, original.replace(from, to))
    const run = Bun.spawnSync(['bun', 'run', 'e2e/check.ts', '--page', page], {
      cwd: join(import.meta.dir, '..'),
      stderr: 'inherit',
    })
    output = run.stdout.toString()
    exitCode = run.exitCode
  } finally {
    writeFileSync(path, original)
  }
  const caught = exitCode === 1 && output.includes(`FAIL  ${step}`)
  if (!caught) missed += 1
  console.log(`${caught ? 'CAUGHT' : 'MISSED'}  ${what}`)
  if (!caught) console.log(output)
}
process.exit(missed === 0 ? 0 : 1)
