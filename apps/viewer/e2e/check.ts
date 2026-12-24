/**
 * Opens the map page and the plot page in a real browser and uses them as a
 * person would: click, type, press keys, reload, download. Prints one line per
 * step and exits 1 if any failed. See .claude/skills/verify-viewer/SKILL.md.
 *
 *   bun run e2e/check.ts [--page map|plots]
 *
 * Expected values are read from the data files, never typed in here, so the
 * check follows the data and cannot drift from it.
 */

import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs'
import { join, resolve } from 'node:path'
import type { Feature, FeatureCollection, Geometry } from 'geojson'
import { type Browser, type Locator, type Page, chromium } from 'playwright-core'

import { LOSS_BANDS, type ScreenedPlot, parseScreen } from '../src/plot-screen'
import { screenBounds } from '../src/screen-map'
import { bboxOf } from '../src/triage'

const REPO = resolve(import.meta.dir, '../../..')
const EVIDENCE = join(REPO, 'data/scratch/viewer-check/evidence')
const PORT = Number(process.env.PORT ?? 5199)
const BASE = `http://127.0.0.1:${PORT}`

// Made-up scenes from the test benchmarks: they exercise the page, and nothing
// they show is a finding. No real NISAR run exists yet to use instead.
const REPORT = '/benchmarks/synthetic-reference/reports/opera-s1.json'
const ALERTS = '/benchmarks/synthetic-reference/reports/reference-opera-s1-alerts.geojson'
const LABELS = '/benchmarks/synthetic-reference/data/labels.geojson'
const TOY = '/benchmarks/toy/reports/toy.json'
// Real places and real satellite answers (scripts/make_viewer_check_plots.py).
const PLOTS = '/apps/viewer/e2e/plots/plots.geojson'

const MAP_URL = `${BASE}/?report=${REPORT}&labels=${LABELS}`
const PLOTS_URL = `${BASE}/?screen=${PLOTS}`

const NETWORK = /AJAXError|Failed to load resource|Failed to fetch|ERR_/

const readJson = (path: string) => JSON.parse(readFileSync(join(REPO, path), 'utf8'))

// --- harness ---------------------------------------------------------------

const results: { name: string; error: string | null }[] = []

function expect(ok: boolean, message: string): asserts ok {
  if (!ok) throw new Error(message)
}

function same(actual: unknown, wanted: unknown, what: string): void {
  const [a, w] = [JSON.stringify(actual), JSON.stringify(wanted)]
  expect(a === w, `${what}: wanted ${w}, got ${a}`)
}

/** Retry until `probe` stops throwing: the page settles on its own time. */
async function until(probe: () => Promise<void>, ms = 10_000): Promise<void> {
  const deadline = Date.now() + ms
  for (;;) {
    try {
      return await probe()
    } catch (error) {
      if (Date.now() > deadline) throw error
      await Bun.sleep(150)
    }
  }
}

/**
 * One step on a page of its own, so a failure cannot spoil the next. Fails on
 * any script error the page raised, even when what is on screen looks right.
 */
async function step(
  browser: Browser,
  name: string,
  url: string,
  run: (page: Page) => Promise<void>,
): Promise<void> {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    acceptDownloads: true,
  })
  const page = await context.newPage()
  page.setDefaultTimeout(10_000)
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    // The satellite pictures and fonts come from other servers, which may be down.
    const elsewhere = !message.location().url.startsWith(BASE) || /AJAXError/.test(message.text())
    if (message.type() === 'error' && !(elsewhere && NETWORK.test(message.text()))) {
      errors.push(message.text())
    }
  })
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-')
  let failure: string | null = null
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded' })
    await run(page)
    same(errors, [], 'script errors on the page')
  } catch (error) {
    failure = error instanceof Error ? error.message : String(error)
  }
  await page.screenshot({ path: join(EVIDENCE, `${slug}.png`) }).catch(() => {})
  await context.close()
  results.push({ name, error: failure })
  console.log(`${failure === null ? 'PASS' : 'FAIL'}  ${name}`)
  if (failure !== null) console.log(`      ${failure.split('\n').join('\n      ')}`)
}

// --- the map ---------------------------------------------------------------

type Box = [number, number, number, number]
type Spot = { x: number; y: number }

const mercatorY = (lat: number) =>
  (1 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / Math.PI) / 2
const mercatorX = (lon: number) => (lon + 180) / 360

/** Where a place is on screen when the map is fitted to `box`. */
async function spotOf(
  page: Page,
  [lon, lat]: [number, number],
  [west, south, east, north]: Box,
  padding: number,
  maxZoom = 22,
): Promise<Spot> {
  const pane = await page.locator('[data-map]').boundingBox()
  expect(pane !== null, 'the map has no size on the page')
  const [x0, x1, y0, y1] = [mercatorX(west), mercatorX(east), mercatorY(north), mercatorY(south)]
  const scale = Math.min(
    (pane.width - 2 * padding) / (x1 - x0),
    (pane.height - 2 * padding) / (y1 - y0),
    512 * 2 ** maxZoom,
  )
  const spot = {
    x: pane.x + pane.width / 2 + (mercatorX(lon) - (x0 + x1) / 2) * scale,
    y: pane.y + pane.height / 2 + (mercatorY(lat) - (y0 + y1) / 2) * scale,
  }
  expect(
    spot.x > pane.x && spot.x < pane.x + pane.width && spot.y > pane.y,
    `${lon}, ${lat} is off the map pane`,
  )
  return spot
}

/** Wait until the mouse over `spot` turns into a hand: something clickable is drawn there. */
async function hoverShape(page: Page, spot: Spot): Promise<void> {
  const canvas = page.locator('[data-map] canvas')
  await until(async () => {
    await page.mouse.move(spot.x + 60, spot.y + 60)
    await page.mouse.move(spot.x, spot.y)
    await Bun.sleep(80)
    const cursor = await canvas.evaluate((el) => (el as HTMLElement).style.cursor)
    expect(cursor === 'pointer', 'nothing clickable is drawn on the map at the expected place')
  }, 25_000)
}

async function clickShape(page: Page, spot: Spot): Promise<void> {
  await hoverShape(page, spot)
  await page.mouse.click(spot.x, spot.y)
}

const middle = (geometry: Geometry): [number, number] => {
  const box = bboxOf([geometry])
  if (!box) throw new Error('a shape in the data file has no outline')
  return [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]
}

// The words in the page's source: the stylesheet draws some of them in capitals.
const texts = (rows: Locator) => rows.allTextContents().then((all) => all.map((t) => t.trim()))
const textOf = async (one: Locator) => ((await one.textContent()) ?? '').trim()

// --- map page --------------------------------------------------------------

async function checkMapPage(browser: Browser): Promise<void> {
  type Alert = { id: string; score: number; first_seen: string; geometry: Geometry }
  const alertsInRun = readJson(REPORT).detections as Alert[]
  const alerts = readJson(ALERTS) as FeatureCollection
  const newer = (a: Alert, b: Alert) => b.first_seen.localeCompare(a.first_seen)
  const higher = (a: Alert, b: Alert) => b.score - a.score
  const listed = (...by: ((a: Alert, b: Alert) => number)[]) =>
    [...alertsInRun]
      .sort((a, b) => by.reduce((order, next) => order || next(a, b), 0))
      .map((alert) => alert.id)
  const byScore = listed(higher, newer)
  const byDate = listed(newer, higher)
  const row = '.queue-row'
  const rowIds = (page: Page) => texts(page.locator(`${row} .row-id`))
  const openId = (page: Page) => textOf(page.locator('.inspector-id'))
  const open = (name: string, run: (page: Page) => Promise<void>, url = MAP_URL) =>
    step(browser, name, url, run)

  await open(
    'map page: the default address loads the toy benchmark',
    async (page) => {
      const toy = readJson(TOY)
      await page.locator(row).first().waitFor()
      same(
        await rowIds(page),
        toy.detections.map((d: { id: string }) => d.id),
        'alerts listed',
      )
      same(await page.locator('.chip-mono').innerText(), toy.benchmark, 'benchmark name')
    },
    `${BASE}/`,
  )

  await open('map page: lists every alert, highest score first', async (page) => {
    await page.locator(row).first().waitFor()
    same(await rowIds(page), byScore, 'alerts listed')
    same(await openId(page), byScore[0], 'alert opened')
  })

  await open('map page: the sort button lists the newest first', async (page) => {
    expect(byDate.join() !== byScore.join(), 'both orders are the same, so this proves nothing')
    await page.locator('[data-cycle-sort]').click()
    same(await rowIds(page), byDate, 'alerts by date')
    await page.locator('[data-cycle-sort]').click()
    same(await rowIds(page), byScore, 'alerts by score')
  })

  await open('map page: arrow keys move through the list', async (page) => {
    await page.locator(row).first().waitFor()
    await page.keyboard.press('ArrowDown')
    same(await openId(page), byScore[1], 'after down')
    await page.keyboard.press('ArrowUp')
    same(await openId(page), byScore[0], 'after up')
  })

  await open('map page: clicking an alert on the map opens it', async (page) => {
    const box = bboxOf(alertsInRun.map((d) => d.geometry)) as Box
    const pad = 0.004
    const view: Box = [box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad]
    const target = alertsInRun.find((d) => d.id === byScore[2])
    expect(target !== undefined, 'the third alert has no shape')
    await clickShape(page, await spotOf(page, middle(target.geometry), view, 36))
    await until(async () => same(await openId(page), target.id, 'alert opened'))
  })

  await open('map page: a mark survives a reload, and clear removes it', async (page) => {
    const status = page.locator('.inspector-title .pill')
    const before = await textOf(status)
    const press = before === 'rejected' ? 'confirmed' : 'rejected'
    await page.locator(`[data-triage="${press}"]`).click()
    same(await textOf(status), press, 'status after the click')
    await page.reload()
    same(await textOf(status), press, 'status after a reload')
    page.once('dialog', (dialog) => dialog.accept())
    await page.locator('[data-clear-marks]').click()
    same(await textOf(status), before, 'status after clear')
    await page.reload()
    same(await textOf(status), before, 'status after clear and a reload')
  })

  await open('map page: the c and x keys mark the open alert', async (page) => {
    const status = page.locator('.inspector-title .pill')
    await status.waitFor()
    await page.keyboard.press('x')
    same(await textOf(status), 'rejected', 'status after x')
    await page.keyboard.press('c')
    same(await textOf(status), 'confirmed', 'status after c')
  })

  await open('map page: each filter lists what its count says', async (page) => {
    for (const filter of ['candidate', 'confirmed', 'rejected', 'all']) {
      const chip = page.locator(`[data-filter="${filter}"]`)
      await chip.click()
      const count = Number((await chip.innerText()).trim().split(/\s+/).pop())
      same(await page.locator(row).count(), count, `${filter} rows`)
      const wrong = (await texts(page.locator(`${row} .pill`))).filter((t) => !t.startsWith(filter))
      if (filter !== 'all') same(wrong, [], `rows that are not ${filter}`)
    }
    same(await page.locator(row).count(), byScore.length, 'all rows')
  })

  await open('map page: the report tab shows the report, and the map comes back', async (page) => {
    await page.locator('[data-view="report"]').click()
    const shown = page.locator('[data-report-view]')
    const text = await shown.innerText()
    expect(text.includes('NONE (SYNTHETIC DATA)'), 'the made-up scenes are not marked as such')
    await page.locator('[data-view="alerts"]').click()
    await page.locator(row).first().waitFor()
    expect(!(await shown.isVisible()), 'the report still covers the map')
    const canvas = await page.locator('[data-map] canvas').boundingBox()
    expect((canvas?.width ?? 0) > 300, 'the map did not get its size back')
  })

  await open('map page: export downloads the alerts in the file', async (page) => {
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.locator('[data-export]').click(),
    ])
    const saved = JSON.parse(readFileSync(await download.path(), 'utf8')) as FeatureCollection
    const pick = (f: Feature) => [f.properties?.id, f.properties?.score, f.geometry]
    same(saved.features.map(pick), alerts.features.map(pick), 'exported alerts')
  })

  await open(
    'map page: a missing report is an error that names the file',
    async (page) => {
      const text = await page.locator('.fatal').innerText()
      expect(text.includes('/no-such-report.json'), `the error does not name the file: ${text}`)
    },
    `${BASE}/?report=/no-such-report.json`,
  )
}

// --- plot page -------------------------------------------------------------

async function checkPlotPage(browser: Browser): Promise<void> {
  const { plots } = parseScreen(readJson(PLOTS), PLOTS)
  const ids = plots.map((p) => p.id).sort()
  const all = screenBounds(plots)
  const byId = (id: string) => plots.find((p) => p.id === id) as ScreenedPlot
  const row = '.queue-row'
  const rowIds = (page: Page) => texts(page.locator(`${row} .row-id`))
  const title = (page: Page) => textOf(page.locator('.inspector-title'))
  const inAddress = (page: Page) => new URL(page.url()).searchParams.get('plot')
  const search = (page: Page) => page.locator('[data-plot-search]')
  const open = (name: string, run: (page: Page) => Promise<void>, url = PLOTS_URL) =>
    step(browser, name, url, run)

  await open('plot page: lists every plot and names none in the address', async (page) => {
    await page.locator(row).first().waitFor()
    same((await rowIds(page)).sort(), ids, 'plots listed')
    await Bun.sleep(600)
    same(inAddress(page), null, 'plot in the address before one is picked')
  })

  await open('plot page: each sheet shows what the file says', async (page) => {
    for (const plot of plots) {
      await page.locator(`[data-plot="${plot.id}"]`).click()
      same(await title(page), `Plot ${plot.id}`, 'sheet')
      same(await textOf(page.locator('.status-pill')), plot.status, `${plot.id} status`)
      const shown = await texts(page.locator('.loss-value'))
      const wanted = LOSS_BANDS.flatMap((b) => (plot.loss ? `${plot.loss[b].toFixed(2)} ha` : []))
      same(shown, wanted, `${plot.id} loss`)
    }
  })

  await open('plot page: clicking a point on the map opens it and moves there', async (page) => {
    const point = plots.find((p) => p.geometry.type === 'Point') as ScreenedPlot
    await clickShape(page, await spotOf(page, middle(point.geometry), all, 36, 15))
    await until(async () => same(await title(page), `Plot ${point.id}`, 'sheet'))
    await until(async () => same(inAddress(page), point.id, 'plot in the address'))
    const near = screenBounds([point])
    await Bun.sleep(2500)
    await hoverShape(page, await spotOf(page, middle(point.geometry), near, 80, 15))
  })

  const outline = plots.find((p) => p.geometry.type !== 'Point') as ScreenedPlot
  await open(
    'plot page: a link opens on its plot, and its outline can be clicked',
    async (page) => {
      same(await title(page), `Plot ${outline.id}`, 'sheet')
      // A search that hides the plot: clicking it on the map must bring the list back.
      await search(page).fill('no such plot')
      same(await page.locator(row).count(), 0, 'rows for a search that matches nothing')
      const view = screenBounds([outline])
      await clickShape(page, await spotOf(page, middle(outline.geometry), view, 80, 15))
      await until(async () => same(await page.locator(row).count(), plots.length, 'rows'))
      same(await title(page), `Plot ${outline.id}`, 'sheet')
    },
    `${PLOTS_URL}&plot=${outline.id}`,
  )

  await open('plot page: search narrows the list and the address follows', async (page) => {
    const only = byId(ids[ids.length - 1] as string)
    await search(page).pressSequentially(only.id.toUpperCase())
    same(await rowIds(page), [only.id], 'plots listed')
    await until(async () => same(inAddress(page), only.id, 'plot in the address'))
    await page.reload()
    same(await title(page), `Plot ${only.id}`, 'sheet after a reload')
  })

  await open('plot page: arrow keys move through the list', async (page) => {
    await page.locator(row).first().waitFor()
    const listed = await rowIds(page)
    for (const id of listed.slice(1)) {
      await page.keyboard.press('ArrowDown')
      same(await title(page), `Plot ${id}`, 'after down')
    }
    const last = page.locator(`${row}.is-selected`)
    expect(await last.isVisible(), 'the selected row is not visible')
    await page.keyboard.press('ArrowUp')
    same(await title(page), `Plot ${listed.at(-2)}`, 'after up')
  })

  await open('plot page: each filter lists what its count says', async (page) => {
    await page.locator(row).first().waitFor()
    let listed = 0
    for (const chip of await page.locator('[data-tone]:not([data-tone="all"]):enabled').all()) {
      const tone = await chip.getAttribute('data-tone')
      const button = page.locator(`[data-tone="${tone}"]`)
      await button.click()
      const count = Number(await button.locator('.tone-n').innerText())
      same(await page.locator(row).count(), count, `${tone} rows`)
      listed += count
    }
    same(listed, plots.length, 'plots across the filters')
  })

  await open('plot page: the report and CSV links work', async (page) => {
    const csv = page.getByRole('link', { name: 'Download CSV' })
    await csv.waitFor()
    const [download] = await Promise.all([page.waitForEvent('download'), csv.click()])
    same(
      readFileSync(await download.path(), 'utf8'),
      readFileSync(join(REPO, 'apps/viewer/e2e/plots/plots.csv'), 'utf8'),
      'downloaded CSV',
    )
    const [popup] = await Promise.all([
      page.waitForEvent('popup'),
      page.getByRole('link', { name: 'Printable report' }).click(),
    ])
    const text = await popup.locator('body').innerText()
    const missing = ids.filter((id) => !text.includes(id))
    same(missing, [], 'plots missing from the printable report')
  })

  for (const [name, screen, wanted] of [
    ['a missing file', '/no-such-plots.geojson', 'HTTP 404'],
    ['a file that is not a plot screen', TOY, 'not a GeoJSON FeatureCollection'],
    ['a file on another server', 'https://example.com/plots.geojson', 'must be a path on this'],
  ] as const) {
    await open(
      `plot page: ${name} is an error, not an empty page`,
      async (page) => {
        const text = await page.locator('.fatal').innerText()
        expect(text.includes(wanted), `the error does not say "${wanted}": ${text}`)
      },
      `${BASE}/?screen=${screen}`,
    )
  }
}

// --- run -------------------------------------------------------------------

for (const file of [REPORT, ALERTS, LABELS, TOY, PLOTS]) {
  if (!existsSync(join(REPO, file))) {
    console.error(`missing ${file}: run \`make toy-bench reference-bench\` first`)
    process.exit(2)
  }
}
const only = process.argv.includes('--page') ? process.argv.at(-1) : null
if (only !== null && only !== 'map' && only !== 'plots') {
  console.error('usage: bun run e2e/check.ts [--page map|plots]')
  process.exit(2)
}

rmSync(EVIDENCE, { recursive: true, force: true })
mkdirSync(EVIDENCE, { recursive: true })

const server = Bun.spawn(['bun', 'run', 'dev-server.ts'], {
  cwd: join(REPO, 'apps/viewer'),
  env: { ...process.env, PORT: String(PORT) },
  stdout: Bun.file(join(EVIDENCE, 'server.log')),
  stderr: 'inherit',
})
let browser: Browser | null = null
try {
  // The first request builds the page, so "ready" means the page itself answers.
  await until(async () => {
    expect(server.exitCode === null, `the dev server stopped; is port ${PORT} taken?`)
    expect((await fetch(BASE)).ok, 'the dev server is not answering')
  }, 30_000)
  browser = await chromium.launch({
    channel: 'chrome',
    // The map draws with WebGL; a machine with no graphics card needs this.
    args: ['--enable-unsafe-swiftshader'],
  })
  if (only !== 'plots') await checkMapPage(browser)
  if (only !== 'map') await checkPlotPage(browser)
} finally {
  await browser?.close()
  server.kill()
}

const failed = results.filter((r) => r.error !== null)
console.log(`\n${results.length - failed.length} of ${results.length} steps passed`)
console.log(`pictures of every step: ${EVIDENCE}`)
process.exit(failed.length === 0 ? 0 : 1)
