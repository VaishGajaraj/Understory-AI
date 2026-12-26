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
    step: 'plot page: clicking a point on the map opens it and moves there',
  },
  {
    what: 'plot points are never drawn',
    file: 'screen-map.ts',
    from: "['literal', ['Point', 'MultiPoint']]",
    to: "['literal', ['MultiPoint']]",
    step: 'plot page: clicking a point on the map opens it and moves there',
  },
  {
    what: 'saved marks are forgotten on reload',
    file: 'app.ts',
    from: 'overrides: loadMarks(storage, marks, ids) ?? {}',
    to: 'overrides: {}',
    step: 'map page: a mark survives a reload, and clear removes it',
  },
  {
    what: 'the x key does nothing',
    file: 'app.ts',
    from: "if (key === 'c' || key === 'x') {",
    to: "if (key === 'c') {",
    step: 'map page: the c and x keys mark the open alert',
  },
  {
    what: 'the plot list does not follow the selected plot',
    file: 'screen-app.ts',
    from: "row?.scrollIntoView({ block: 'nearest' })",
    to: '',
    step: 'plot page: arrow keys move through the list',
  },
  {
    what: 'the alerts map opens far from the alerts',
    file: 'map.ts',
    from: 'return [west - pad, south - pad, east + pad, north + pad]',
    to: 'return [west + 1, south + 1, east + 1.1, north + 1.1]',
    step: 'map page: clicking an alert on the map opens it',
  },
  {
    what: 'the phone layout never switches on',
    file: 'app.css',
    from: '@media (max-width: 860px)',
    to: '@media (max-width: 86px)',
    step: 'map page: on a phone the map comes first and still works',
  },
  {
    what: 'the report keeps its wide rows on a phone',
    file: 'app.css',
    from: '  .criterion,\n  .two-col {',
    to: '  .two-col {',
    step: 'map page: on a phone every verdict in the report can be read',
  },
]

const VIEWER = join(import.meta.dir, '..')

const status = Bun.spawnSync(['git', 'status', '--porcelain', '--', 'src'], { cwd: VIEWER })
const dirty = status.stdout.toString()
if (status.exitCode !== 0 || dirty) {
  console.error(`commit or stash these first, since this edits them:\n${dirty || status.stderr}`)
  process.exit(2)
}

function check(step: string): { exitCode: number; output: string } {
  const run = Bun.spawnSync(['bun', 'run', 'e2e/check.ts', '--only', step], {
    cwd: VIEWER,
    stderr: 'inherit',
  })
  return { exitCode: run.exitCode, output: run.stdout.toString() }
}

// A step that already fails would look like a break that was caught.
for (const step of new Set(BREAKS.map((b) => b.step))) {
  const { exitCode, output } = check(step)
  if (exitCode !== 0) {
    console.error(`this step fails before anything is broken:\n${output}`)
    process.exit(2)
  }
}

let missed = 0
for (const { what, file, from, to, step } of BREAKS) {
  const path = join(SRC, file)
  const original = readFileSync(path, 'utf8')
  if (original.split(from).length !== 2) {
    console.error(`${file} no longer has exactly one "${from}"; update e2e/prove.ts`)
    process.exit(2)
  }
  let result: ReturnType<typeof check>
  try {
    writeFileSync(path, original.replace(from, to))
    result = check(step)
  } finally {
    writeFileSync(path, original)
  }
  const { exitCode, output } = result
  const caught = exitCode === 1 && output.includes(`FAIL  ${step}`)
  if (!caught) missed += 1
  console.log(`${caught ? 'CAUGHT' : 'MISSED'}  ${what}`)
  if (!caught) console.log(output)
}
process.exit(missed === 0 ? 0 : 1)
