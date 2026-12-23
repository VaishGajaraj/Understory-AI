import { describe, expect, test } from 'bun:test'

import type { Geometry } from 'geojson'
import { fitBounds } from './map'
import type { TriageRow } from './triage'
import type { DisturbanceEvent } from './types'

const point = (lon: number, lat: number): Geometry => ({ type: 'Point', coordinates: [lon, lat] })
const row = { detection: { id: 'd1', geometry: point(-55.5, -7.5) } } as TriageRow
const farLabel = { id: 'l1', geometry: point(101.5, 0.5) } as DisturbanceEvent
const data = { labels: [farLabel], selectedId: null, labelsVisible: true }

describe('fitBounds', () => {
  test('labels far from the run do not pull the first view away from the detections', () => {
    const [west, , east] = fitBounds(null, { ...data, rows: [row] })
    expect(west).toBeGreaterThan(-56)
    expect(east).toBeLessThan(-55)
  })

  test('with no detections the labels set the view', () => {
    const [west] = fitBounds(null, { ...data, rows: [] })
    expect(west).toBeGreaterThan(101)
  })
})
