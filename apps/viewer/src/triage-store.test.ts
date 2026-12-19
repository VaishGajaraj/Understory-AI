import { describe, expect, test } from 'bun:test'

import { keyDelta, stepId } from './dom'
import {
  type MarkStorage,
  loadMarks,
  marksKey,
  nextMark,
  saveMarks,
  withMark,
} from './triage-store'
import type { BenchmarkReport } from './types'

function memory(): MarkStorage & { data: Map<string, string> } {
  const data = new Map<string, string>()
  return {
    data,
    get length() {
      return data.size
    },
    key: (i) => [...data.keys()][i] ?? null,
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => {
      data.set(k, v)
    },
    removeItem: (k) => {
      data.delete(k)
    },
  }
}

const report = {
  detector: 'v0-filters',
  detectorVersion: '0.1.0',
  generatedAt: '2026-12-16T01:13:38+00:00',
} as BenchmarkReport

describe('kept triage marks', () => {
  const key = marksKey('/benchmarks/toy/reports/toy.json', report, null) ?? 'missing'
  const ids = new Set(['a', 'b'])

  test('a mark saved for a report reads back for it', () => {
    const store = memory()
    expect(saveMarks(store, key, { a: 'confirmed', b: 'rejected' })).toBe(true)
    expect(loadMarks(store, key, ids)).toEqual({ a: 'confirmed', b: 'rejected' })
  })

  test('marks are kept apart by report, detector and run', () => {
    const path = '/benchmarks/toy/reports/toy.json'
    expect(marksKey('/r/other.json', report, null)).not.toBe(key)
    expect(marksKey(path, { ...report, detectorVersion: '0.2.0' }, null)).not.toBe(key)
    expect(marksKey(path, { ...report, generatedAt: '2026-12-17T00:00:00Z' }, null)).not.toBe(key)
  })

  test('a run with no timestamp is told apart by its file date, or keeps no marks', () => {
    const path = '/r/old.json'
    const old = { ...report, generatedAt: null }
    const monday = marksKey(path, old, 'Mon, 14 Dec 2026 10:00:00 GMT')
    const tuesday = marksKey(path, old, 'Tue, 15 Dec 2026 10:00:00 GMT')
    expect(monday).not.toBeNull()
    expect(monday).not.toBe(tuesday)
    expect(marksKey(path, old, null)).toBeNull()
    const store = memory()
    expect(saveMarks(store, null, { a: 'confirmed' })).toBe(false)
    expect(loadMarks(store, null, ids)).toEqual({})
  })

  test('a mark is set, replaced or taken off without touching the others', () => {
    const start = { a: 'confirmed' as const }
    expect(withMark(start, 'b', 'rejected')).toEqual({ a: 'confirmed', b: 'rejected' })
    expect(withMark(start, 'a', 'rejected')).toEqual({ a: 'rejected' })
    expect(withMark(start, 'a', null)).toEqual({})
    expect(start).toEqual({ a: 'confirmed' })
  })

  test('ids the report no longer has and unknown statuses are dropped', () => {
    const store = memory()
    store.setItem(key, JSON.stringify({ a: 'confirmed', gone: 'rejected', b: 'maybe' }))
    expect(loadMarks(store, key, ids)).toEqual({ a: 'confirmed' })
  })

  test('clearing every mark removes the entry', () => {
    const store = memory()
    saveMarks(store, key, { a: 'confirmed' })
    saveMarks(store, key, {})
    expect(store.data.size).toBe(0)
  })

  test('blocked storage or bad JSON reads as no marks, never an error', () => {
    const blocked: MarkStorage = {
      length: 0,
      key: () => null,
      getItem: () => {
        throw new Error('denied')
      },
      setItem: () => {
        throw new Error('full')
      },
      removeItem: () => {},
    }
    expect(loadMarks(blocked, key, ids)).toBeNull()
    expect(saveMarks(blocked, key, { a: 'confirmed' })).toBe(false)
    expect(loadMarks(null, key, ids)).toEqual({})
    const store = memory()
    expect(loadMarks(store, key, ids)).toEqual({})
    store.setItem(key, '{not json')
    expect(loadMarks(store, key, ids)).toBeNull()
    store.setItem(key, '["a"]')
    expect(loadMarks(store, key, ids)).toBeNull()
  })

  test('saving drops earlier runs of the same report and nothing else', () => {
    const store = memory()
    const path = '/benchmarks/toy/reports/toy.json'
    const older = marksKey(path, { ...report, generatedAt: '2026-12-01T00:00:00Z' }, null)
    const otherReport = marksKey('/r/other.json', report, null)
    const otherDetector = marksKey(path, { ...report, detectorVersion: '0.2.0' }, null)
    for (const k of [older, otherReport, otherDetector]) if (k) store.setItem(k, '{"a":"rejected"}')
    store.setItem('unrelated', 'x')
    saveMarks(store, key, { a: 'confirmed' })
    expect(older && store.data.has(older)).toBe(false)
    expect([...store.data.keys()].sort()).toEqual(
      [key, otherReport, otherDetector, 'unrelated'].sort() as string[],
    )
  })
})

describe('moving through a list', () => {
  test('steps stop at the ends and start at the top', () => {
    expect(stepId(['a', 'b', 'c'], 'a', 1)).toBe('b')
    expect(stepId(['a', 'b', 'c'], 'c', 1)).toBe('c')
    expect(stepId(['a', 'b', 'c'], 'a', -1)).toBe('a')
    expect(stepId(['a', 'b'], null, -1)).toBe('a')
    expect(stepId(['a', 'b'], 'gone', 1)).toBe('a')
    expect(stepId([], 'a', 1)).toBeNull()
  })

  test('j and k move only when not typing; arrows always', () => {
    expect(keyDelta('ArrowDown', true)).toBe(1)
    expect(keyDelta('ArrowUp', false)).toBe(-1)
    expect(keyDelta('j', false)).toBe(1)
    expect(keyDelta('k', false)).toBe(-1)
    expect(keyDelta('j', true)).toBe(0)
    expect(keyDelta('x', false)).toBe(0)
  })
})

describe('nextMark', () => {
  test('a press equal to the inherited label status adds no mark', () => {
    expect(nextMark(undefined, 'confirmed', 'confirmed')).toBeNull()
  })
  test('the same press takes an own mark off, and the inherited one undoes an override', () => {
    expect(nextMark('rejected', 'rejected', 'candidate')).toBeNull()
    expect(nextMark('rejected', 'confirmed', 'confirmed')).toBeNull()
  })
  test('any other press sets the mark', () => {
    expect(nextMark(undefined, 'rejected', 'confirmed')).toBe('rejected')
    expect(nextMark('confirmed', 'rejected', 'candidate')).toBe('rejected')
  })
})
