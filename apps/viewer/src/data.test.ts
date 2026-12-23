import { describe, expect, test } from 'bun:test'

import {
  DEFAULT_SOURCES,
  DataError,
  crossCheckLabels,
  loadBenchmark,
  parseAlerts,
  parseAoi,
  parseLabels,
  parseReport,
  sameOriginPath,
  sha256Hex,
  siblingPath,
  sourcesFromQuery,
} from './data'
import { renderReport, runWhen } from './report-view'
import { centroid } from './triage'

/**
 * Shaped after a real `make toy-bench` run (benchmarks/toy/reports/toy.json):
 * same field names, same nesting, geometry trimmed to four corners.
 */
const TOY_GEOMETRY = {
  type: 'Polygon',
  coordinates: [
    [
      [-54.9904, -7.0098],
      [-54.9804, -7.0098],
      [-54.9804, -6.9998],
      [-54.9904, -6.9998],
      [-54.9904, -7.0098],
    ],
  ],
}

function toyReport(): Record<string, unknown> {
  return {
    benchmark: 'toy',
    detector: 'v0-filters',
    detector_version: '0.1.0',
    labels_version: '0.1.0',
    methodology_version: '0.1.0',
    tolerances: {
      max_centroid_distance_m: 500.0,
      temporal_window_days: 36,
    },
    n_events: 1,
    n_detections: 1,
    true_positives: 1,
    false_positives: 0,
    false_negatives: 0,
    event_precision: 1.0,
    event_recall: 1.0,
    f1: 1.0,
    median_detection_latency_days: 22.0,
    median_lead_over_optical_days: 25.0,
    n_events_with_optical_record: 1,
    recall_by_area_ha: { '20+': 1.0 },
    calibration: {
      bins: { '0.8-1.0': { mean_score: 0.875, confirm_rate: 1.0, n: 1 } },
      expected_calibration_error: 0.125,
    },
    kill_criteria: {
      criteria: [
        {
          name: 'precision',
          threshold: '>= 70%',
          observed: '100% (1/1)',
          status: 'PASS',
          note: 'recall 100% synthetic data — scaffolding, not a claim',
        },
        {
          name: 'min-detectable-size',
          threshold: 'events <= 2 ha detectable',
          observed: 'no labeled events at or below the threshold size',
          status: 'INSUFFICIENT_DATA',
          note: 'needs controlled-disturbance ground truth (eastern-woodland benchmark)',
        },
      ],
      synthetic: true,
    },
    detections: [
      {
        id: 'v0-filters-toy-001',
        geometry: TOY_GEOMETRY,
        first_seen: '2026-02-23T00:00:00',
        last_seen: '2026-03-07T00:00:00',
        score: 0.875,
        persistence_passes: 3,
        area_ha: 24.7,
      },
    ],
  }
}

function toyAlerts(): Record<string, unknown> {
  return {
    type: 'FeatureCollection',
    properties: {
      benchmark: 'toy',
      detector: 'v0-filters 0.1.0',
      methodology_version: '0.1.0',
    },
    features: [
      {
        type: 'Feature',
        geometry: TOY_GEOMETRY,
        properties: {
          id: 'v0-filters-toy-001',
          score: 0.875,
          first_seen: '2026-02-23T00:00:00',
          last_seen: '2026-03-07T00:00:00',
          persistence_passes: 3,
          area_ha: 24.7,
        },
      },
    ],
  }
}

function toyLabels(): Record<string, unknown> {
  return {
    type: 'FeatureCollection',
    description: 'Synthetic fixture events for the toy benchmark and CI.',
    features: [
      {
        type: 'Feature',
        geometry: TOY_GEOMETRY,
        properties: {
          id: 'toy-road-001',
          schema_version: '0.1.0',
          date_window: { start: '2026-02-01', end: '2026-02-13' },
          event_class: 'access-road',
          status: 'confirmed',
          biome: 'toy',
          evidence_source: 'synthetic fixture — generated, not observed',
          area_ha: 24.0,
          optical_alert_date: '2026-03-20',
          notes: '~2 km diagonal linear feature injected into the toy coherence stack',
        },
      },
    ],
  }
}

function fetcherFor(files: Record<string, unknown>): (url: string) => Promise<Response> {
  return async (url: string) => {
    const body = files[url]
    if (body === undefined) return new Response('not found', { status: 404 })
    return new Response(JSON.stringify(body), {
      headers: {
        'content-type': 'application/json',
        'last-modified': 'Tue, 21 Jul 2026 01:12:00 GMT',
      },
    })
  }
}

describe('parseReport', () => {
  test('maps the whole report to camelCase', () => {
    const report = parseReport(toyReport(), 'toy.json')
    expect(report.benchmark).toBe('toy')
    expect(report.detectorVersion).toBe('0.1.0')
    expect(report.tolerances).toEqual({
      maxCentroidDistanceM: 500,
      temporalWindowDays: 36,
    })
    expect(report.truePositives).toBe(1)
    expect(report.medianLeadOverOpticalDays).toBe(25)
    expect(report.nEventsWithOpticalRecord).toBe(1)
    expect(report.recallByAreaHa).toEqual([{ bin: '20+', recall: 1 }])
    expect(report.calibration.expectedCalibrationError).toBe(0.125)
    expect(report.calibration.bins).toEqual([
      { bin: '0.8-1.0', meanScore: 0.875, confirmRate: 1, n: 1 },
    ])
    expect(report.detections[0]?.persistencePasses).toBe(3)
    expect(report.detections[0]?.areaHa).toBe(24.7)
  })

  test('recomputes the verdict the same way Python does', () => {
    const alive = parseReport(toyReport(), 'toy.json')
    expect(alive.killCriteria.alive).toBe(true)
    expect(alive.killCriteria.synthetic).toBe(true)

    const raw = toyReport()
    const killed = structuredClone(raw) as Record<string, Record<string, unknown[]>>
    ;(killed.kill_criteria?.criteria?.[0] as Record<string, unknown>).status = 'FAIL'
    expect(parseReport(killed, 'toy.json').killCriteria.alive).toBe(false)
  })

  test('linearity and coherence series stay absent when the pipeline omits them', () => {
    const report = parseReport(toyReport(), 'toy.json')
    expect(report.detections[0]?.linearity).toBeUndefined()
    expect(report.detections[0]?.coherenceSeries).toBeUndefined()
  })

  test('reads linearity and a coherence series when a detector does emit them', () => {
    const raw = toyReport()
    const detections = raw.detections as Record<string, unknown>[]
    const first = detections[0] as Record<string, unknown>
    first.linearity = 0.78
    first.coherence_series = [
      { date: '2026-01-08', coherence: 0.63 },
      { date: '2026-01-20', coherence: 0.31 },
    ]
    const report = parseReport(raw, 'toy.json')
    expect(report.detections[0]?.linearity).toBe(0.78)
    expect(report.detections[0]?.coherenceSeries).toHaveLength(2)
  })

  test('a missing required field is a loud failure, not a default', () => {
    const raw = toyReport()
    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.event_precision
    expect(() => parseReport(raw, 'reports/toy.json')).toThrow(DataError)
    expect(() => parseReport(raw, 'reports/toy.json')).toThrow(
      /reports\/toy\.json: event_precision/,
    )
  })

  test('an unmeasured metric must be null, not missing', () => {
    const raw = toyReport()
    raw.median_lead_over_optical_days = null
    expect(parseReport(raw, 'toy.json').medianLeadOverOpticalDays).toBeNull()

    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.median_lead_over_optical_days
    expect(() => parseReport(raw, 'toy.json')).toThrow(/write null when unmeasured/)
  })

  test('an unknown kill-criterion status is rejected', () => {
    const raw = toyReport()
    const criteria = (raw.kill_criteria as { criteria: Record<string, unknown>[] }).criteria
    const first = criteria[0]
    if (first) first.status = 'PROBABLY_FINE'
    expect(() => parseReport(raw, 'toy.json')).toThrow(/status is "PROBABLY_FINE"/)
  })

  test('a report without detections is rejected', () => {
    const raw = toyReport()
    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.detections
    expect(() => parseReport(raw, 'toy.json')).toThrow(/"detections" must be an array/)
  })
})

describe('parseAlerts', () => {
  test('keeps the on-disk property names', () => {
    const { features, properties } = parseAlerts(toyAlerts(), 'toy-alerts.geojson')
    expect(properties.detector).toBe('v0-filters 0.1.0')
    expect(features[0]?.properties.first_seen).toBe('2026-02-23T00:00:00')
    expect(features[0]?.properties.area_ha).toBe(24.7)
  })

  test('a non-collection is rejected', () => {
    expect(() => parseAlerts({ type: 'Feature' }, 'toy-alerts.geojson')).toThrow(
      /expected a GeoJSON FeatureCollection/,
    )
  })

  test('a property failure names a path that exists in the file', () => {
    const raw = toyAlerts() as { features: { properties: Record<string, unknown> }[] }
    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.features[0]?.properties.score
    expect(() => parseAlerts(raw, 'toy-alerts.geojson')).toThrow(
      /toy-alerts\.geojson: features\[0\]\.properties\.score must be a number/,
    )
  })
})

describe('crossCheckLabels', () => {
  const report = parseReport(toyReport(), 'toy.json')
  const labels = parseLabels(toyLabels(), 'labels.geojson')

  test('the collection the run was scored against passes, and says what it proved', () => {
    const check = crossCheckLabels(report, labels, 'toy.json', 'labels.geojson')
    expect(check.agreed).toEqual([
      '1 confirmed event(s)',
      '1 with an optical alert date',
      'area bins 20+',
    ])
    expect(check.limits).toContain('a different collection with the same counts would pass')
  })

  test('a collection with a different confirmed-event count is refused', () => {
    const extra = parseLabels(
      {
        ...toyLabels(),
        features: [
          ...(toyLabels().features as unknown[]),
          {
            type: 'Feature',
            geometry: TOY_GEOMETRY,
            properties: {
              id: 'toy-road-002',
              schema_version: '0.1.0',
              date_window: { start: '2026-02-01', end: '2026-02-13' },
              event_class: 'clearing',
              status: 'confirmed',
              biome: 'toy',
              evidence_source: 'synthetic fixture',
              area_ha: 3.0,
            },
          },
        ],
      },
      'other-labels.geojson',
    )
    expect(() => crossCheckLabels(report, extra, 'toy.json', 'other-labels.geojson')).toThrow(
      DataError,
    )
    expect(() => crossCheckLabels(report, extra, 'toy.json', 'other-labels.geojson')).toThrow(
      /the report scored 1 confirmed event\(s\), this collection has 2/,
    )
    // The extra event lands in the 2-5 bin, which the report has no recall for.
    expect(() => crossCheckLabels(report, extra, 'toy.json', 'other-labels.geojson')).toThrow(
      /this collection populates \[2-5, 20\+\]/,
    )
  })

  test('a collection with a different optical-record count is refused', () => {
    const noOptical = parseLabels(
      (() => {
        const raw = toyLabels() as { features: { properties: Record<string, unknown> }[] }
        // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
        delete raw.features[0]?.properties.optical_alert_date
        return raw
      })(),
      'labels.geojson',
    )
    expect(() => crossCheckLabels(report, noOptical, 'toy.json', 'labels.geojson')).toThrow(
      /the report scored 1 confirmed event\(s\) with an optical alert date, this collection has 0/,
    )
  })

  test('rejected labels are not counted — only confirmed ones were scored', () => {
    const withRejected = [
      ...labels,
      { ...labels[0], id: 'toy-rain-001', status: 'rejected' as const, areaHa: undefined },
    ].filter((label): label is (typeof labels)[number] => label !== undefined)
    expect(() => crossCheckLabels(report, withRejected, 'toy.json', 'labels.geojson')).not.toThrow()
  })
})

describe('crossCheckLabels with the run record', () => {
  const sha = async (json: unknown) => sha256Hex(new TextEncoder().encode(JSON.stringify(json)))
  const withRun = (run: Record<string, unknown>) =>
    parseReport({ ...toyReport(), run: { report_schema_version: '2', ...run } }, 'toy.json')
  const lateLabel = {
    type: 'Feature',
    geometry: TOY_GEOMETRY,
    properties: {
      id: 'toy-road-1999',
      schema_version: '0.1.0',
      date_window: { start: '2019-01-01', end: '2019-02-01' },
      event_class: 'clearing',
      status: 'confirmed',
      biome: 'toy',
      evidence_source: 'test case: a label from before the run',
      area_ha: 3.0,
    },
  }
  const widerLabels = () => ({
    ...toyLabels(),
    features: [...(toyLabels().features as unknown[]), lateLabel],
  })
  const scope = {
    in_file: 2,
    outside_area: 0,
    outside_dates: 1,
    in_scope: 1,
    confirmed_in_scope: 1,
  }

  test('a file whose SHA-256 matches the run record passes on that alone', async () => {
    const files = {
      '/reports/toy.json': {
        ...toyReport(),
        run: {
          report_schema_version: '2',
          input_sha256: { labels: await sha(widerLabels()) },
          labels_in_scope: scope,
        },
      },
      '/reports/toy-alerts.geojson': toyAlerts(),
      '/labels.geojson': widerLabels(),
    }
    const loaded = await loadBenchmark(
      { report: '/reports/toy.json', labels: '/labels.geojson' },
      fetcherFor(files),
    )
    expect(loaded.labelCheck.agreed).toEqual([
      'the exact file the run read (its SHA-256 matches)',
      'the run left out 1 label(s) outside its area or dates (0 by area, 1 by date)',
    ])
    expect(loaded.labelCheck.limits).toBe('')
  })

  test('a file whose SHA-256 differs from the run record is refused', async () => {
    const files = {
      '/reports/toy.json': {
        ...toyReport(),
        run: { report_schema_version: '2', input_sha256: { labels: await sha(toyLabels()) } },
      },
      '/reports/toy-alerts.geojson': toyAlerts(),
      '/labels.geojson': widerLabels(),
    }
    await expect(
      loadBenchmark({ report: '/reports/toy.json', labels: '/labels.geojson' }, fetcherFor(files)),
    ).rejects.toThrow(/its SHA-256 differs from the one the run recorded/)
  })

  test('without a hash, labels the run left out do not count against the file', () => {
    const report = withRun({ labels_in_scope: scope })
    const labels = parseLabels(widerLabels(), 'labels.geojson')
    const check = crossCheckLabels(report, labels, 'toy.json', 'labels.geojson')
    expect(check.agreed[0]).toBe('2 label(s) in the file')
    expect(check.limits).toContain('report records no fingerprint')
  })

  test('without a hash, a file with a different total than the run read is refused', () => {
    const report = withRun({ labels_in_scope: { ...scope, in_file: 3, outside_dates: 2 } })
    const labels = parseLabels(widerLabels(), 'labels.geojson')
    expect(() => crossCheckLabels(report, labels, 'toy.json', 'labels.geojson')).toThrow(
      /the run read 3 label\(s\) from its file, this collection has 2/,
    )
  })

  test('without a hash, a file that cannot hold what the run scored is refused', () => {
    // Same total and enough confirmed labels, but not the dated 5-20 ha one the run scored.
    const report = withRun({ labels_in_scope: scope })
    const swapped = widerLabels() as { features: { properties: Record<string, unknown> }[] }
    const first = swapped.features[0]
    if (first) {
      first.properties = { ...first.properties, area_ha: 3.0 }
      // biome-ignore lint/performance/noDelete: the field has to be absent, not undefined
      delete first.properties.optical_alert_date
    }
    const labels = parseLabels(swapped, 'other.geojson')
    expect(() => crossCheckLabels(report, labels, 'toy.json', 'other.geojson')).toThrow(
      /optical alert date, this collection has only 0; the report has recall for area bin/,
    )
  })

  test('without a hash, an extra unscored label is refused when the run left none out', () => {
    const report = withRun({
      labels_in_scope: { ...scope, in_file: 1, outside_dates: 0 },
    })
    const extra = widerLabels() as { features: { properties: Record<string, unknown> }[] }
    const last = extra.features[1]
    if (last) last.properties = { ...last.properties, status: 'rejected' }
    const labels = parseLabels(extra, 'other.geojson')
    expect(() => crossCheckLabels(report, labels, 'toy.json', 'other.geojson')).toThrow(
      /the run read 1 label\(s\) from its file, this collection has 2/,
    )
  })

  test('a download that breaks off names the file', async () => {
    const broken = async (url: string) =>
      new Response(
        new ReadableStream({
          start: (controller) => controller.error(new TypeError('network error')),
        }),
        { headers: { 'x-url': url } },
      )
    await expect(
      loadBenchmark({ report: '/reports/toy.json', labels: '/labels.geojson' }, broken),
    ).rejects.toThrow(/\/reports\/toy\.json: the download broke off/)
  })

  test('with a hash the browser could not compute, the count check still runs', () => {
    const report = withRun({ input_sha256: { labels: '0'.repeat(64) } })
    const labels = parseLabels(toyLabels(), 'labels.geojson')
    const check = crossCheckLabels(report, labels, 'toy.json', 'labels.geojson', null)
    expect(check.agreed).toContain('1 confirmed event(s)')
    expect(check.limits).toContain('could not hash the file')
  })

  test('a scope tally that does not add up is refused', () => {
    expect(() => withRun({ labels_in_scope: { ...scope, in_file: 5 } })).toThrow(
      /run\.labels_in_scope does not add up/,
    )
  })
})

describe('parseLabels', () => {
  /** The toy collection with the first feature's properties overridden. */
  function labelProperties(over: Record<string, unknown>): Record<string, unknown> {
    const raw = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    const first = raw.features[0]
    if (first) Object.assign(first.properties, over)
    return raw
  }

  test('maps every field of the label schema', () => {
    const labels = parseLabels(toyLabels(), 'toy-fixtures.geojson')
    expect(labels).toHaveLength(1)
    expect(labels[0]?.id).toBe('toy-road-001')
    expect(labels[0]?.eventClass).toBe('access-road')
    expect(labels[0]?.dateWindow).toEqual({ start: '2026-02-01', end: '2026-02-13' })
    expect(labels[0]?.opticalAlertDate).toBe('2026-03-20')
    expect(labels[0]?.locationPrecision).toBe('exact')
  })

  test('an off-schema event class is rejected', () => {
    const raw = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    const first = raw.features[0]
    if (first) first.properties.event_class = 'deforestation'
    expect(() => parseLabels(raw, 'toy-fixtures.geojson')).toThrow(/not in the schema/)
  })

  test('a label with no geometry is rejected', () => {
    const raw = toyLabels() as { features: Record<string, unknown>[] }
    const first = raw.features[0]
    if (first) first.geometry = { type: 'Polygon' }
    expect(() => parseLabels(raw, 'toy-fixtures.geojson')).toThrow(
      /coordinates must be a non-empty array/,
    )
  })

  test('a schema version the viewer does not mirror is refused, not mapped', () => {
    expect(() =>
      parseLabels(labelProperties({ schema_version: '0.2.0' }), 'labels.geojson'),
    ).toThrow(/schema_version is "0\.2\.0", and this viewer reads 0\.1\.0/)
    expect(() =>
      parseLabels(labelProperties({ schema_version: '0.2.0' }), 'labels.geojson'),
    ).toThrow(/types\.ts/)
  })

  test('a label with no schema_version is rejected — the schema requires one', () => {
    const raw = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.features[0]?.properties.schema_version
    expect(() => parseLabels(raw, 'labels.geojson')).toThrow(
      /features\[0\]\.properties\.schema_version must be a string/,
    )
  })

  test('an optional field of the wrong type is refused, not silently dropped', () => {
    // Dropping it would print "no optical alert date" in the inspector while
    // the report still counts the label in n_events_with_optical_record.
    expect(() =>
      parseLabels(labelProperties({ optical_alert_date: 20260320 }), 'l.geojson'),
    ).toThrow(
      /features\[0\]\.properties\.optical_alert_date must be a string when present, got number/,
    )
    expect(() => parseLabels(labelProperties({ notes: ['a', 'b'] }), 'l.geojson')).toThrow(
      /features\[0\]\.properties\.notes must be a string when present, got array/,
    )
  })

  test('an unset optional field stays absent whether it is null or missing', () => {
    expect(
      parseLabels(labelProperties({ optical_alert_date: null }), 'l.geojson')[0]?.opticalAlertDate,
    ).toBeUndefined()
    expect(parseLabels(toyLabels(), 'l.geojson')[0]?.notes).toBe(
      '~2 km diagonal linear feature injected into the toy coherence stack',
    )
  })

  test('a property failure names a path that exists in the file', () => {
    const raw = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    // biome-ignore lint/performance/noDelete: exercising a genuinely absent key
    delete raw.features[0]?.properties.biome
    expect(() => parseLabels(raw, 'labels.geojson')).toThrow(
      /labels\.geojson: features\[0\]\.properties\.biome must be a string/,
    )
  })
})

describe('parseAoi', () => {
  test('accepts a bare geometry, a Feature, or a FeatureCollection', () => {
    expect(parseAoi(TOY_GEOMETRY, 'aoi.json').type).toBe('Polygon')
    expect(parseAoi({ type: 'Feature', geometry: TOY_GEOMETRY }, 'aoi.json').type).toBe('Polygon')
    expect(
      parseAoi(
        { type: 'FeatureCollection', features: [{ type: 'Feature', geometry: TOY_GEOMETRY }] },
        'aoi.json',
      ).type,
    ).toBe('Polygon')
  })

  test('an empty collection is rejected', () => {
    expect(() => parseAoi({ type: 'FeatureCollection', features: [] }, 'aoi.json')).toThrow(
      /no features/,
    )
  })
})

describe('sources', () => {
  test('defaults to the toy benchmark', () => {
    expect(sourcesFromQuery('')).toMatchObject({
      report: DEFAULT_SOURCES.report,
      labels: DEFAULT_SOURCES.labels,
    })
  })

  test('query parameters override every source', () => {
    const sources = sourcesFromQuery(
      '?report=/r/amazon.json&alerts=/r/a.geojson&labels=/l.geojson&aoi=/aoi.json',
    )
    expect(sources).toEqual({
      report: '/r/amazon.json',
      alerts: '/r/a.geojson',
      labels: '/l.geojson',
      aoi: '/aoi.json',
    })
  })

  test('alerts default to the sibling path the pipeline writes', () => {
    expect(siblingPath('/benchmarks/toy/reports/toy.json', 'toy-alerts.geojson')).toBe(
      '/benchmarks/toy/reports/toy-alerts.geojson',
    )
  })
})

describe('loadBenchmark', () => {
  const files = {
    '/reports/toy.json': toyReport(),
    '/reports/toy-alerts.geojson': toyAlerts(),
    '/labels.geojson': toyLabels(),
  }

  test('loads report, sibling alerts and labels', async () => {
    const loaded = await loadBenchmark(
      { report: '/reports/toy.json', labels: '/labels.geojson' },
      fetcherFor(files),
    )
    expect(loaded.report.benchmark).toBe('toy')
    expect(loaded.alerts).toHaveLength(1)
    expect(loaded.labels).toHaveLength(1)
    expect(loaded.aoi).toBeNull()
    expect(loaded.resolved.alerts).toBe('/reports/toy-alerts.geojson')
    expect(loaded.reportLastModified).toBe('Tue, 21 Jul 2026 01:12:00 GMT')
    expect(loaded.labelCheck.agreed).toContain('1 confirmed event(s)')
  })

  test('a label collection the run was never scored against is refused', async () => {
    const wrong = { ...files }
    const labels = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    const first = labels.features[0]
    if (first) first.properties.status = 'candidate'
    wrong['/labels.geojson'] = labels
    const promise = loadBenchmark(
      { report: '/reports/toy.json', labels: '/labels.geojson' },
      fetcherFor(wrong),
    )
    await expect(promise).rejects.toThrow(
      /\/labels\.geojson is not the label collection \/reports\/toy\.json was scored against/,
    )
    await expect(promise).rejects.toThrow(/Pass \?labels= the collection the run used/)
  })

  test('a missing file names the file and the fix', async () => {
    const promise = loadBenchmark(
      { report: '/reports/missing.json', labels: '/labels.geojson' },
      fetcherFor(files),
    )
    await expect(promise).rejects.toThrow(/\/reports\/missing\.json: HTTP 404/)
    await expect(promise).rejects.toThrow(/make toy-bench/)
  })

  test('report and alerts from different runs are refused', async () => {
    const mismatched = { ...files }
    const alerts = toyAlerts() as { features: { properties: Record<string, unknown> }[] }
    const first = alerts.features[0]
    if (first) first.properties.id = 'v0-filters-toy-999'
    mismatched['/reports/toy-alerts.geojson'] = alerts
    await expect(
      loadBenchmark(
        { report: '/reports/toy.json', labels: '/labels.geojson' },
        fetcherFor(mismatched),
      ),
    ).rejects.toThrow(/describe different runs/)
  })
})

describe('report run block', () => {
  const run = { report_schema_version: '2', generated_at: '2026-12-16T01:13:38.921669+00:00' }

  test('reads the run time and schema version the pipeline writes', () => {
    const report = parseReport({ ...toyReport(), run }, 'toy.json')
    expect(report.generatedAt).toBe(run.generated_at)
    expect(report.reportSchemaVersion).toBe('2')
  })

  test('a report from before the run block existed reads as not recorded', () => {
    const report = parseReport(toyReport(), 'toy.json')
    expect(report.generatedAt).toBeNull()
    expect(report.reportSchemaVersion).toBeNull()
  })

  test('a schema version this viewer does not read is refused', () => {
    expect(() =>
      parseReport({ ...toyReport(), run: { ...run, report_schema_version: '3' } }, 'toy.json'),
    ).toThrow(/report_schema_version is "3"/)
  })

  test('a run time that is not ISO with a zone is refused', () => {
    for (const bad of [
      'yesterday',
      '12/19/2026',
      'Sat, 19 Dec 2026 10:00:00 GMT',
      '2026-12-19T10:00:00',
    ]) {
      expect(() =>
        parseReport({ ...toyReport(), run: { ...run, generated_at: bad } }, 'toy.json'),
      ).toThrow(/not an ISO timestamp with a time zone/)
    }
  })

  test('the page names the run time first, then the file date, then says unknown', () => {
    const base = {
      reportLastModified: 'Tue, 21 Jul 2026 01:12:00 GMT',
    } as unknown as Parameters<typeof runWhen>[0]
    const withRun = { ...base, report: parseReport({ ...toyReport(), run }, 'toy.json') }
    expect(runWhen(withRun)).toBe('run 2026-12-16 01:13:38 UTC')
    const offset = {
      ...base,
      report: parseReport(
        { ...toyReport(), run: { ...run, generated_at: '2026-12-19T10:00:00-05:00' } },
        'toy.json',
      ),
    }
    expect(runWhen(offset)).toBe('run 2026-12-19 15:00:00 UTC')
    const noRun = { ...base, report: parseReport(toyReport(), 'toy.json') }
    expect(runWhen(noRun)).toBe('report file dated Tue, 21 Jul 2026 01:12:00 GMT')
    expect(runWhen({ ...noRun, reportLastModified: null })).toBe('run time not recorded')
  })
})

describe('geometry, dates and ids are checked before anything draws', () => {
  function withDetection(patch: Record<string, unknown>): Record<string, unknown> {
    const raw = toyReport()
    const [first] = raw.detections as Record<string, unknown>[]
    raw.detections = [{ ...first, ...patch }]
    return raw
  }

  test('an empty geometry is kept, as the Python matcher keeps it, with no centroid', () => {
    const report = parseReport(
      withDetection({ geometry: { type: 'MultiPolygon', coordinates: [] } }),
      'r.json',
    )
    const [detection] = report.detections
    expect(detection && centroid(detection.geometry).every(Number.isNaN)).toBe(true)
    expect(() =>
      parseReport(withDetection({ geometry: { type: 'Polygon', coordinates: [[]] } }), 'r.json'),
    ).toThrow(/coordinates\[0\] must be a non-empty array/)
    expect(() =>
      parseReport(withDetection({ geometry: { type: 'Point', coordinates: [] } }), 'r.json'),
    ).toThrow(/must be a position/)
  })

  test('a mis-nested polygon is refused with the bad position path', () => {
    const geometry = { type: 'Polygon', coordinates: [[-54.99, -7.01]] }
    expect(() => parseReport(withDetection({ geometry }), 'r.json')).toThrow(
      /coordinates\[0\]\[0\] must be a position/,
    )
  })

  test('an unknown geometry type is refused', () => {
    const geometry = { type: 'Circle', coordinates: [0, 0] }
    expect(() => parseReport(withDetection({ geometry }), 'r.json')).toThrow(
      /"Circle", not a GeoJSON geometry type/,
    )
  })

  test('a geometry collection is checked part by part', () => {
    const good = parseReport(
      withDetection({ geometry: { type: 'GeometryCollection', geometries: [TOY_GEOMETRY] } }),
      'r.json',
    )
    expect(good.detections).toHaveLength(1)
    expect(() =>
      parseReport(
        withDetection({ geometry: { type: 'GeometryCollection', geometries: {} } }),
        'r.json',
      ),
    ).toThrow(/geometries must be an array/)
    expect(() =>
      parseReport(
        withDetection({
          geometry: {
            type: 'GeometryCollection',
            geometries: [{ type: 'Point', coordinates: [] }],
          },
        }),
        'r.json',
      ),
    ).toThrow(/geometries\[0\]\.coordinates must be a position/)
  })

  test('a malformed date is a data error, not a blank page later', () => {
    expect(() => parseReport(withDetection({ first_seen: '23/02/2026' }), 'r.json')).toThrow(
      /detections\[0\]\.first_seen is "23\/02\/2026", not an ISO date/,
    )
    for (const bad of ['2026-02-30', '2026-04-31T00:00:00', '2020-03-15Tgarbage', '2026-1-05']) {
      expect(() => parseReport(withDetection({ last_seen: bad }), 'r.json')).toThrow(DataError)
    }
    for (const good of ['2024-02-29', '2026-02-23T00:00:00', '2026-02-23T00:00:00.5+01:00']) {
      expect(parseReport(withDetection({ last_seen: good }), 'r.json').detections).toHaveLength(1)
    }
    const labels = toyLabels() as { features: { properties: Record<string, unknown> }[] }
    const first = labels.features[0]
    if (first) first.properties.optical_alert_date = 'March'
    expect(() => parseLabels(labels, 'l.geojson')).toThrow(/optical_alert_date is "March"/)
  })

  test('a duplicate id is refused in the report, the alerts and the labels', () => {
    const report = toyReport()
    const [d] = report.detections as unknown[]
    report.detections = [d, d]
    expect(() => parseReport(report, 'r.json')).toThrow(
      /"v0-filters-toy-001" appears more than once/,
    )

    const alerts = toyAlerts() as { features: unknown[] }
    alerts.features = [alerts.features[0], alerts.features[0]]
    expect(() => parseAlerts(alerts, 'a.geojson')).toThrow(/appears more than once/)

    const labels = toyLabels() as { features: unknown[] }
    labels.features = [labels.features[0], labels.features[0]]
    expect(() => parseLabels(labels, 'l.geojson')).toThrow(/"toy-road-001" appears more than once/)
  })

  test('an area bin the harness never writes is refused, not drawn as n/a', () => {
    expect(() =>
      parseReport({ ...toyReport(), recall_by_area_ha: { '20-50': 1.0 } }, 'r.json'),
    ).toThrow(/bin "20-50"/)
  })

  test('the scaffold verdict on synthetic data is read', () => {
    const raw = toyReport()
    const kill = raw.kill_criteria as { criteria: Record<string, unknown>[] }
    const [first] = kill.criteria
    if (first) {
      first.status = 'SYNTHETIC'
      first.scaffold_status = 'PASS'
    }
    const report = parseReport(raw, 'r.json')
    expect(report.killCriteria.criteria[0]?.scaffoldStatus).toBe('PASS')
    expect(report.killCriteria.criteria[1]?.scaffoldStatus).toBeNull()
    if (first) first.scaffold_status = 'SYNTHETIC'
    expect(() => parseReport(raw, 'r.json')).toThrow(/scaffold_status is "SYNTHETIC"/)
    if (first) {
      first.status = 'PASS'
      first.scaffold_status = 'FAIL'
    }
    expect(() => parseReport(raw, 'r.json')).toThrow(/belongs only on SYNTHETIC/)
  })
})

describe('sources stay on this server', () => {
  const origin = 'http://localhost:5173'

  test('an empty parameter falls back to the default', () => {
    expect(sourcesFromQuery('?report=&labels=%20&alerts=', origin)).toEqual({
      report: DEFAULT_SOURCES.report,
      labels: DEFAULT_SOURCES.labels,
      alerts: undefined,
      aoi: undefined,
    })
  })

  test('a path on this server is kept', () => {
    expect(sourcesFromQuery('?report=/r/amazon.json&aoi=aoi.json', origin)).toMatchObject({
      report: '/r/amazon.json',
      aoi: '/aoi.json',
    })
  })

  test('another server is refused for every source', () => {
    for (const key of ['report', 'labels', 'alerts', 'aoi']) {
      expect(() => sourcesFromQuery(`?${key}=https://elsewhere.example/x.json`, origin)).toThrow(
        new RegExp(`\\?${key}= must be a path on this server`),
      )
      expect(() => sourcesFromQuery(`?${key}=//elsewhere.example/x.json`, origin)).toThrow(
        DataError,
      )
    }
    expect(sameOriginPath('/a.json', origin)).toBe('/a.json')
  })
})

describe('report verdict wording', () => {
  function loadedFrom(raw: Record<string, unknown>) {
    return {
      report: parseReport(raw, 'r.json'),
      reportLastModified: null,
      resolved: { report: 'r.json', alerts: 'a.geojson', labels: 'l.geojson', aoi: null },
    } as unknown as Parameters<typeof renderReport>[0]
  }

  test('a synthetic run makes no pass-like claim in the verdict note', () => {
    const text = String(renderReport(loadedFrom(toyReport())))
    expect(text).not.toContain('No kill condition met')
    expect(text).toContain('NONE (SYNTHETIC DATA)')
  })

  test('real-data counts use the right plural', () => {
    const raw = toyReport()
    const kill = raw.kill_criteria as { criteria: Record<string, unknown>[]; synthetic: boolean }
    kill.synthetic = false
    for (const c of kill.criteria) c.status = 'FAIL'
    expect(String(renderReport(loadedFrom(raw)))).toContain('2 kill conditions met')
    const [first] = kill.criteria
    if (first) first.status = 'PASS'
    expect(String(renderReport(loadedFrom(raw)))).toContain('1 kill condition met')
  })
})

describe('lead sample size', () => {
  test('reads n_lead_samples, and an older report without it reads as null', () => {
    expect(parseReport({ ...toyReport(), n_lead_samples: 1 }, 'r.json').nLeadSamples).toBe(1)
    expect(parseReport(toyReport(), 'r.json').nLeadSamples).toBeNull()
  })
})
