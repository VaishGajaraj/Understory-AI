/**
 * Opens the map page and the plot page in a real browser and uses them as a
 * person would: click, type, press keys, reload, download. Prints one line per
 * step and exits 1 if any failed. See .claude/skills/verify-viewer/SKILL.md.
 *
 *   bun run e2e/check.ts [--only <words from a step's name>]
 *
 * Expected values are read from the data files, never typed in here, so the
 * check follows the data and cannot drift from it.
 */

import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs'
import { join, resolve } from 'node:path'
import type { Feature, FeatureCollection, Geometry } from 'geojson'
import { type Browser, type Locator, type Page, chromium } from 'playwright-core'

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

const only = process.argv.includes('--only') ? (process.argv.at(-1) as string) : ''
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
  if (!name.includes(only)) return
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    acceptDownloads: true,
  })
  // Fonts and satellite pictures come from other servers. The map draws nothing until
  // each picture has arrived or failed, so a slow server would fail a working page.
  await context.route(
    (requested) => requested.origin !== BASE,
    (route) => route.abort(),
  )
  const page = await context.newPage()
  page.setDefaultTimeout(10_000)
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    // A file that did not arrive is not a script error: some steps ask for a missing
    // one, and requests to other servers are refused above.
    if (message.type() === 'error' && !NETWORK.test(message.text())) errors.push(message.text())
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
    spot.x > pane.x &&
      spot.x < pane.x + pane.width &&
      spot.y > pane.y &&
      spot.y < pane.y + pane.height,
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

/** The view a page should open on: every shape, plus the margin the page adds. */
function viewOf(geometries: Geometry[], marginOf: (box: Box) => number): Box {
  const box = bboxOf(geometries)
  if (!box) throw new Error('the data file has no shapes')
  const margin = marginOf(box)
  return [box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin]
}

const middle = (geometry: Geometry): [number, number] => {
  const box = bboxOf([geometry])
  if (!box) throw new Error('a shape in the data file has no outline')
  return [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]
}

// The words in the page's source: the stylesheet draws some of them in capitals.
const texts = (rows: Locator) => rows.allTextContents().then((all) => all.map((t) => t.trim()))
const textOf = async (one: Locator) => ((await one.textContent()) ?? '').trim()

// --- phone size ------------------------------------------------------------

const PHONE = { width: 390, height: 844 }

/** Open the same address again at a phone's size, as a phone would. */
async function onPhone(page: Page): Promise<void> {
  await page.setViewportSize(PHONE)
  await page.reload()
}

/** Nothing sticks out sideways, so the page never has to be dragged left or right. */
async function fitsAcross(page: Page): Promise<void> {
  const width = await page.evaluate(() => document.documentElement.scrollWidth)
  expect(width <= PHONE.width, `the page is ${width} px wide on a ${PHONE.width} px screen`)
}

/** The map has the full width and most of the height, with the list and details below it. */
async function mapOnTop(page: Page): Promise<void> {
  const boxes = await Promise.all(
    ['.map-pane', '.queue', '.inspector'].map((part) => page.locator(part).boundingBox()),
  )
  const [map, list, details] = boxes
  expect(!!map && !!list && !!details, 'the map, the list or the details have no size')
  same(map.width, PHONE.width, 'width of the map')
  expect(map.height >= PHONE.height / 2, `the map is only ${map.height} px high`)
  expect(list.y >= map.y + map.height - 1, 'the list is not below the map')
  expect(details.y >= list.y + list.height - 1, 'the details are not below the list')
}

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
    const view = viewOf(
      alertsInRun.map((d) => d.geometry),
      () => 0.004,
    )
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
    // Start with the key that changes the status, or a dead key could pass.
    const keys: [string, string][] = [
      ['c', 'confirmed'],
      ['x', 'rejected'],
    ]
    if ((await textOf(status)) === 'confirmed') keys.reverse()
    for (const [key, wanted] of keys) {
      await page.keyboard.press(key)
      same(await textOf(status), wanted, `status after ${key}`)
    }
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
    await until(async () => {
      const canvas = await page.locator('[data-map] canvas').boundingBox()
      const pane = await page.locator('[data-map]').boundingBox()
      expect(canvas !== null && pane !== null, 'the map has no size on the page')
      // The map is drawn in whole pixels, so it can be a fraction smaller.
      expect(
        Math.abs(canvas.width - pane.width) < 1 && Math.abs(canvas.height - pane.height) < 1,
        `the map is ${canvas.width} by ${canvas.height} in a ${pane.width} by ${pane.height} space`,
      )
    })
  })

  await open('map page: on a phone the map comes first and still works', async (page) => {
    await onPhone(page)
    await page.locator(row).first().waitFor()
    await fitsAcross(page)
    await mapOnTop(page)
    const view = viewOf(
      alertsInRun.map((d) => d.geometry),
      () => 0.004,
    )
    const target = alertsInRun.find((d) => d.id === byScore[2])
    expect(target !== undefined, 'the third alert has no shape')
    await clickShape(page, await spotOf(page, middle(target.geometry), view, 36))
    await until(async () => same(await openId(page), target.id, 'alert opened'))
  })

  await open('map page: on a phone every verdict in the report can be read', async (page) => {
    await onPhone(page)
    await page.locator('[data-view="report"]').click()
    const verdicts = page.locator('.criterion-status')
    await verdicts.first().waitFor()
    await fitsAcross(page)
    // Rows cut off by the box around them are still "visible" to the browser, so measure.
    for (const part of await page.locator('.criterion-status, .metric-value').all()) {
      const box = await part.boundingBox()
      expect(box !== null, 'part of the report has no size')
      expect(
        box.x >= 0 && box.x + box.width <= PHONE.width,
        `"${await textOf(part)}" runs from ${box.x} to ${box.x + box.width} px`,
      )
    }
    const last = page.locator('.run-verdict')
    await last.scrollIntoViewIfNeeded()
    const box = await last.boundingBox()
    expect(
      box !== null && box.x >= 0 && box.x + box.width <= PHONE.width,
      'the last column of the run table cannot be scrolled into view',
    )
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
  type Plot = { id: string; status: string; geometry: Geometry; loss: string[] }
  const plots = (readJson(PLOTS) as FeatureCollection).features.map((feature): Plot => {
    const facts = feature.properties as Record<string, unknown>
    const loss = ['2001-2019', '2020', '2021', '2022-2025'].flatMap((years) => {
      const ha = facts[`Hansen loss ${years} ha`]
      return typeof ha === 'number' ? `${ha.toFixed(2)} ha` : []
    })
    return {
      id: String(facts.plot),
      status: String(facts.status),
      geometry: feature.geometry,
      loss,
    }
  })
  const ids = plots.map((p) => p.id).sort()
  const viewOn = (shown: Plot[]) =>
    viewOf(
      shown.map((p) => p.geometry),
      ([west, south, east, north]) => Math.max(0.002, (east - west) * 0.05, (north - south) * 0.05),
    )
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
      same(shown, plot.loss, `${plot.id} loss`)
    }
  })

  await open('plot page: clicking a point on the map opens it and moves there', async (page) => {
    const point = plots.find((p) => p.geometry.type === 'Point') as Plot
    await clickShape(page, await spotOf(page, middle(point.geometry), viewOn(plots), 36, 15))
    await until(async () => same(await title(page), `Plot ${point.id}`, 'sheet'))
    await until(async () => same(inAddress(page), point.id, 'plot in the address'))
    const near = viewOn([point])
    await Bun.sleep(2500)
    await hoverShape(page, await spotOf(page, middle(point.geometry), near, 80, 15))
  })

  const outline = plots.find((p) => p.geometry.type !== 'Point') as Plot
  await open(
    'plot page: a link opens on its plot, and its outline can be clicked',
    async (page) => {
      same(await title(page), `Plot ${outline.id}`, 'sheet')
      // A search that hides the plot: clicking it on the map must bring the list back.
      await search(page).fill('no such plot')
      same(await page.locator(row).count(), 0, 'rows for a search that matches nothing')
      const view = viewOn([outline])
      await clickShape(page, await spotOf(page, middle(outline.geometry), view, 80, 15))
      await until(async () => same(await page.locator(row).count(), plots.length, 'rows'))
      same(await title(page), `Plot ${outline.id}`, 'sheet')
    },
    `${PLOTS_URL}&plot=${outline.id}`,
  )

  await open('plot page: search narrows the list and the address follows', async (page) => {
    const last = ids[ids.length - 1] as string
    await search(page).pressSequentially(last.toUpperCase())
    same(await rowIds(page), [last], 'plots listed')
    await until(async () => same(inAddress(page), last, 'plot in the address'))
    await page.reload()
    same(await title(page), `Plot ${last}`, 'sheet after a reload')
  })

  await open('plot page: arrow keys move through the list', async (page) => {
    // Too short for the whole list, so the page has to scroll to the selected row.
    await page.setViewportSize({ width: 1440, height: 520 })
    await page.locator(row).first().waitFor()
    const listed = await rowIds(page)
    for (const id of listed.slice(1)) {
      await page.keyboard.press('ArrowDown')
      same(await title(page), `Plot ${id}`, 'after down')
    }
    const list = await page.locator('.queue-list').boundingBox()
    const selected = await page.locator(`${row}.is-selected`).boundingBox()
    expect(list !== null && selected !== null, 'the list or its selected row has no size')
    expect(
      selected.y >= list.y - 1 && selected.y + selected.height <= list.y + list.height + 1,
      'the selected row is scrolled out of sight',
    )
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

  await open('plot page: on a phone the map comes first and still works', async (page) => {
    await onPhone(page)
    await page.locator(row).first().waitFor()
    await fitsAcross(page)
    await mapOnTop(page)
    const point = plots.find((p) => p.geometry.type === 'Point') as Plot
    await clickShape(page, await spotOf(page, middle(point.geometry), viewOn(plots), 36, 15))
    await until(async () => same(await title(page), `Plot ${point.id}`, 'sheet'))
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
if (await fetch(BASE).catch(() => null)) {
  console.error(`port ${PORT} is in use, so this would check someone else's copy; set another PORT`)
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
    expect(server.exitCode === null, 'the dev server stopped')
    expect((await fetch(BASE)).ok, 'the dev server is not answering')
  }, 30_000)
  browser = await chromium.launch({
    channel: 'chrome',
    // The map draws with WebGL; a machine with no graphics card needs this.
    args: ['--enable-unsafe-swiftshader'],
  })
  await checkMapPage(browser)
  await checkPlotPage(browser)
} finally {
  await browser?.close()
  server.kill()
  // Wait, so the next run does not find this one's port still taken.
  await server.exited
}

if (results.length === 0) {
  console.error(`no step has "${only}" in its name`)
  process.exit(2)
}
const failed = results.filter((r) => r.error !== null)
console.log(`\n${results.length - failed.length} of ${results.length} steps passed`)
console.log(`pictures of every step: ${EVIDENCE}`)
process.exit(failed.length === 0 ? 0 : 1)
