import { describe, expect, test } from 'bun:test'

import { keyDelta, stepId } from './dom'
import { type MarkStorage, loadMarks, marksKey, saveMarks } from './triage-store'
import type { BenchmarkReport } from './types'

function memory(): MarkStorage & { data: Map<string, string> } {
  const data = new Map<string, string>()
  return {
    data,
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
  const key = marksKey('/benchmarks/toy/reports/toy.json', report)
  const ids = new Set(['a', 'b'])

  test('a mark saved for a report reads back for it', () => {
    const store = memory()
    expect(saveMarks(store, key, { a: 'confirmed', b: 'rejected' })).toBe(true)
    expect(loadMarks(store, key, ids)).toEqual({ a: 'confirmed', b: 'rejected' })
  })

  test('marks are kept apart by report, detector and run', () => {
    expect(marksKey('/r/other.json', report)).not.toBe(key)
    expect(
      marksKey('/benchmarks/toy/reports/toy.json', { ...report, detectorVersion: '0.2.0' }),
    ).not.toBe(key)
    expect(
      marksKey('/benchmarks/toy/reports/toy.json', {
        ...report,
        generatedAt: '2026-12-17T00:00:00Z',
      }),
    ).not.toBe(key)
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
      getItem: () => {
        throw new Error('denied')
      },
      setItem: () => {
        throw new Error('full')
      },
      removeItem: () => {},
    }
    expect(loadMarks(blocked, key, ids)).toEqual({})
    expect(saveMarks(blocked, key, { a: 'confirmed' })).toBe(false)
    expect(loadMarks(null, key, ids)).toEqual({})
    const store = memory()
    store.setItem(key, '{not json')
    expect(loadMarks(store, key, ids)).toEqual({})
    store.setItem(key, '["a"]')
    expect(loadMarks(store, key, ids)).toEqual({})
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
