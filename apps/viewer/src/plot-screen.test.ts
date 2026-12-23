import { describe, expect, test } from 'bun:test'

import { DataError } from './data'
import { sameOriginPath } from './data'
import { stepId } from './dom'
import {
  STATUS_ORDER,
  type ScreenedPlot,
  flagsBand,
  nextStep,
  parseScreen,
  plotQueue,
  queueCount,
  renderPlotSheet,
  renderScreenQueue,
  safeUrl,
  stepFor,
  toneCounts,
  toneOf,
} from './plot-screen'
import { initialPlot, plotSearch, screenSummary, siblingOutputs } from './screen-app'
import { plotFeatures, screenBounds } from './screen-map'

// Shape-only test objects in the screener's output format (no real plots).
function feature(id: string, status: string, extra: Record<string, unknown> = {}) {
  return {
    type: 'Feature',
    id,
    geometry: { type: 'Point', coordinates: [-55.5, -7.5] },
    properties: {
      plot: id,
      geometry: 'Point',
      'area ha': null,
      site: 'amazon-para',
      status,
      'radar cells': 1,
      'watched forest cells': 1,
      'flagged cells': 0,
      'first 2020 alert': null,
      'clear Sentinel-2 look by 31 December 2020': null,
      'Hansen loss after 2020': false,
      'Hansen loss 2001-2019 ha': 0,
      'Hansen loss 2020 ha': 0,
      'Hansen loss 2021 ha': 0,
      'Hansen loss 2022-2023 ha': 0,
      ...extra,
    },
  }
}

function outside(id: string) {
  return {
    type: 'Feature',
    id,
    geometry: { type: 'Point', coordinates: [10, 50] },
    properties: {
      plot: id,
      geometry: 'Point',
      'area ha': null,
      site: null,
      status: 'outside the screened tiles',
      'Hansen loss 2001-2019 ha': null,
      'Hansen loss 2020 ha': null,
      'Hansen loss 2021 ha': null,
      'Hansen loss 2022-2023 ha': null,
    },
  }
}

const collection = (features: unknown[]) => ({
  type: 'FeatureCollection',
  properties: { sources: { forest_loss: { name: 'Hansen GFC', url: 'https://example.org' } } },
  features,
})

describe('parseScreen', () => {
  test('reads screened and unscreened plots', () => {
    const screen = parseScreen(
      collection([feature('a', 'no change seen in 2020'), outside('b')]),
      'x.geojson',
    )
    expect(screen.plots.map((p) => p.id)).toEqual(['a', 'b'])
    expect(screen.plots[0]?.loss?.['2021']).toBe(0)
    expect(screen.plots[1]?.loss).toBeNull()
    expect(screen.sources[0]?.name).toBe('Hansen GFC')
  })

  test('names the plot and field when one is missing', () => {
    const { site: _site, ...props } = feature('a', 'change seen in 2020').properties
    const bad = { ...feature('a', 'change seen in 2020'), properties: props }
    expect(() => parseScreen(collection([bad]), 'x')).toThrow('plot a: missing field "site"')
  })

  test('rejects unknown statuses and duplicate ids', () => {
    expect(() => parseScreen(collection([feature('a', 'fine')]), 'x')).toThrow(DataError)
    expect(() =>
      parseScreen(
        collection([feature('a', 'change seen in 2020'), feature('a', 'change seen in 2020')]),
        'x',
      ),
    ).toThrow('appears twice')
  })
})

describe('queue and tones', () => {
  const screen = parseScreen(
    collection([
      feature('10', 'no change seen in 2020'),
      feature('2', 'loss after 2020, change seen in 2020: check'),
      feature('1', 'change seen in 2020, no clear 2020 image: radar only'),
      outside('3'),
    ]),
    'x',
  )

  test('every status has a tone and a next step', () => {
    for (const status of STATUS_ORDER) {
      expect(toneOf(status)).toBeDefined()
      expect(nextStep(status).length).toBeGreaterThan(10)
    }
  })

  test('counts by tone and lists the most urgent first', () => {
    expect(toneCounts(screen.plots)).toEqual({
      all: 4,
      check: 1,
      radar: 1,
      change: 0,
      clear: 1,
      mapOnly: 0,
      none: 1,
    })
    expect(plotQueue(screen.plots, 'all').map((p) => p.id)).toEqual(['2', '1', '10', '3'])
    expect(plotQueue(screen.plots, 'clear').map((p) => p.id)).toEqual(['10'])
  })

  test('summary names what needs a reviewer', () => {
    expect(screenSummary(screen)).toBe('4 plots · 1 to check first · 1 radar only · 1 not screened')
  })

  test('renders the queue with filters and the sheet with escaped ids', () => {
    const queue = renderScreenQueue(screen.plots, 'all', '2').value
    expect(queue).toContain('data-tone="check"')
    expect(queue).toContain('is-selected')
    const sheet = renderPlotSheet(screen.plots[1] ?? null, screen.sources).value
    expect(sheet).toContain('Plot 2')
    expect(sheet).toContain('Hansen loss inside the plot')
    expect(renderPlotSheet(null, []).value).toContain('Select a plot')
    const evil = parseScreen(collection([feature('<b>x</b>', 'change seen in 2020')]), 'x')
    expect(renderPlotSheet(evil.plots[0] ?? null, []).value).not.toContain('<b>x</b>')
  })
})

describe('finding and moving between plots', () => {
  const screen = parseScreen(
    collection([
      feature('farm-10', 'no change seen in 2020'),
      feature('Farm-2', 'loss after 2020, change seen in 2020: check'),
      feature('plot-1', 'change seen in 2020, no clear 2020 image: radar only'),
    ]),
    'x',
  )

  test('a search narrows the list by id, in any case, within the status filter', () => {
    expect(plotQueue(screen.plots, 'all', 'FARM').map((p) => p.id)).toEqual(['Farm-2', 'farm-10'])
    expect(plotQueue(screen.plots, 'clear', 'farm').map((p) => p.id)).toEqual(['farm-10'])
    expect(plotQueue(screen.plots, 'all', '  ').map((p) => p.id)).toHaveLength(3)
    expect(plotQueue(screen.plots, 'all', 'nope')).toEqual([])
  })

  test('the count says when the list is narrowed', () => {
    expect(queueCount(3, 3)).toBe('3 plots')
    expect(queueCount(1, 3)).toBe('1 of 3 plots')
    expect(queueCount(1, 1)).toBe('1 plot')
    const html = renderScreenQueue(screen.plots, 'all', null, 'zzz').value
    expect(html).toContain('0 of 3 plots')
    expect(html).toContain('No plot id contains &quot;zzz&quot; here.')
    expect(renderScreenQueue(screen.plots, 'all', 'plot-1').value).toContain('aria-current="true"')
  })

  test('arrow keys move one plot and stop at the ends', () => {
    const queue = plotQueue(screen.plots, 'all').map((p) => p.id)
    expect(queue).toEqual(['Farm-2', 'plot-1', 'farm-10'])
    expect(stepId(queue, 'Farm-2', 1)).toBe('plot-1')
    expect(stepId(queue, 'Farm-2', -1)).toBe('Farm-2')
    expect(stepId(queue, 'farm-10', 1)).toBe('farm-10')
    expect(stepId(queue, null, 1)).toBe('Farm-2')
    expect(stepId(queue, 'gone', -1)).toBe('Farm-2')
    expect(stepId([], 'Farm-2', 1)).toBeNull()
  })

  test('a link with ?plot= opens on that plot, and an unknown one is ignored', () => {
    expect(initialPlot(screen, '?screen=/s/plots.geojson&plot=farm-10')).toBe('farm-10')
    expect(initialPlot(screen, '?plot=missing')).toBe('Farm-2')
    expect(initialPlot(screen, '')).toBe('Farm-2')
  })

  test('the CSV and printable report sit beside the plot file', () => {
    expect(siblingOutputs('/data/scratch/screen/plots.geojson?v=2')).toEqual({
      csv: '/data/scratch/screen/plots.csv',
      report: '/data/scratch/screen/plots.html',
    })
  })
})

describe('map helpers', () => {
  const screen = parseScreen(collection([feature('a', 'change seen in 2020'), outside('b')]), 'x')

  test('features carry colour and selection', () => {
    const out = plotFeatures(screen.plots, 'a')
    expect(out.features[0]?.properties?.selected).toBe(true)
    expect(out.features[1]?.properties?.selected).toBe(false)
  })

  test('bounds pad a single point', () => {
    const [w, s, e, n] = screenBounds([screen.plots[0] as never])
    expect(e - w).toBeGreaterThan(0)
    expect(n - s).toBeGreaterThan(0)
  })
})

describe('safety and strictness', () => {
  test('only http(s) source links become links', () => {
    expect(safeUrl('https://example.org/a')).toBe('https://example.org/a')
    expect(safeUrl('javascript:alert(1)')).toBeNull()
    expect(safeUrl(undefined)).toBeNull()
    const screen = parseScreen(
      {
        ...collection([feature('a', 'change seen in 2020')]),
        properties: { sources: { x: { name: 'Bad', url: 'javascript:alert(1)' } } },
      },
      'x',
    )
    const sheet = renderPlotSheet(screen.plots[0] ?? null, screen.sources).value
    expect(sheet).not.toContain('javascript:')
    expect(sheet).toContain('Bad')
  })

  test('?screen= must stay on this server', () => {
    const origin = 'http://127.0.0.1:5173'
    expect(sameOriginPath('/data/scratch/screen/plots.geojson', origin)).toBe(
      '/data/scratch/screen/plots.geojson',
    )
    expect(sameOriginPath('https://elsewhere.example/plots.geojson', origin)).toBeNull()
    expect(sameOriginPath('//elsewhere.example/plots.geojson', origin)).toBeNull()
  })

  test('a screened status needs its facts', () => {
    const { 'radar cells': _r, ...props } = feature('a', 'no change seen in 2020').properties
    const bad = { ...feature('a', 'no change seen in 2020'), properties: props }
    expect(() => parseScreen(collection([bad]), 'x')).toThrow('missing field "radar cells"')
    const nullLoss = feature('b', 'no change seen in 2020', { 'Hansen loss 2020 ha': null })
    expect(() => parseScreen(collection([nullLoss]), 'x')).toThrow('Hansen loss 2020 ha')
  })

  test('no watched forest is its own group, not "not screened"', () => {
    const screen = parseScreen(collection([feature('a', 'no watched forest in the plot')]), 'x')
    expect(toneCounts(screen.plots).mapOnly).toBe(1)
    expect(screenSummary(screen)).toBe('1 plot · 1 loss map only')
  })
})

describe('next step', () => {
  test('a loss-map check on ground the radar does not watch says so', () => {
    const screen = parseScreen(
      collection([
        feature('a', 'Hansen loss in 2020 or later, no radar change: check', {
          'watched forest cells': 0,
        }),
        feature('b', 'Hansen loss in 2020 or later, no radar change: check'),
      ]),
      'x',
    )
    expect(stepFor(screen.plots[0] as never)).toContain('does not watch this plot')
    expect(stepFor(screen.plots[1] as never)).toContain('disagree')
  })
})

describe('review fixes', () => {
  test('a repaired outline is read and shown on the sheet', () => {
    const json = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          id: 'bow',
          geometry: {
            type: 'Polygon',
            coordinates: [
              [
                [0, 0],
                [1, 1],
                [1, 0],
                [0, 1],
                [0, 0],
              ],
            ],
          },
          properties: {
            plot: 'bow',
            status: 'outside the screened tiles',
            site: null,
            geometry: 'MultiPolygon',
            'area ha': 1.2,
            'outline repaired': true,
          },
        },
      ],
    }
    const { plots, sources } = parseScreen(json, 'test')
    expect(plots[0]?.outlineRepaired).toBe(true)
    expect(String(renderPlotSheet(plots[0] ?? null, sources))).toContain('Outline repaired')
  })

  test('2020 loss is flagged only when it made a no-radar plot a check', () => {
    const base = { loss: null } as unknown as ScreenedPlot
    const noRadar = {
      ...base,
      status: 'Hansen loss in 2020 or later, no radar change: check',
    } as ScreenedPlot
    const radarCheck = {
      ...base,
      status: 'loss after 2020, change seen in 2020: check',
    } as ScreenedPlot
    expect(flagsBand(noRadar, '2020')).toBe(true)
    expect(flagsBand(radarCheck, '2020')).toBe(false)
    expect(flagsBand(radarCheck, '2021')).toBe(true)
    expect(flagsBand(noRadar, '2001-2019')).toBe(false)
  })
})

describe('plotSearch', () => {
  const opened = '?screen=/data/scratch/screen/plots.geojson'

  test('opening the page without a plot leaves the address on all plots', () => {
    expect(plotSearch(opened, 'P-001', false)).toBe(opened)
  })

  test('a chosen plot is written into the address, keeping the other parameters', () => {
    const search = plotSearch(opened, 'P-002', true)
    const params = new URLSearchParams(search)
    expect(params.get('plot')).toBe('P-002')
    expect(params.get('screen')).toBe('/data/scratch/screen/plots.geojson')
  })

  test('a plot the file does not have is dropped from the address', () => {
    const search = plotSearch(`${opened}&plot=OLD-ID`, 'P-001', false)
    expect(new URLSearchParams(search).has('plot')).toBe(false)
    expect(new URLSearchParams(search).get('screen')).toBe('/data/scratch/screen/plots.geojson')
  })

  test('a later choice replaces the plot, and no selection removes it', () => {
    expect(new URLSearchParams(plotSearch(`${opened}&plot=P-001`, 'P-003', true)).get('plot')).toBe(
      'P-003',
    )
    expect(new URLSearchParams(plotSearch(`${opened}&plot=P-001`, null, true)).has('plot')).toBe(
      false,
    )
  })
})
