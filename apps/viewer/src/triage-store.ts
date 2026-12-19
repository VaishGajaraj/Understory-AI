/**
 * Keep an analyst's triage marks in this browser, per report, so a reload
 * does not throw away an afternoon's confirms and rejects.
 *
 * Marks never leave the browser: promoting one into the label library is
 * still a reviewed pull request against packages/understory-labels. They are
 * keyed by the report's path and the detector that wrote it, and only ids the
 * loaded report still has are read back, so marks from another run never
 * attach to a different detection that happens to share an id.
 */

import { TRIAGE_STATUSES, type TriageOverrides, type TriageStatus } from './triage'
import type { BenchmarkReport } from './types'

/** The part of Web Storage used here, so tests can pass a plain object. */
export interface MarkStorage {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem(key: string): void
}

const PREFIX = 'understory:triage:v1'

/**
 * The storage key for one run's marks, or null when the run cannot be told
 * apart from a later one written to the same path: then marks are not kept,
 * since detection ids repeat between runs and would land on other alerts.
 */
export function marksKey(
  reportPath: string,
  report: BenchmarkReport,
  lastModified: string | null,
): string | null {
  const run = report.generatedAt ?? (lastModified ? `file ${lastModified}` : null)
  if (run === null) return null
  return [PREFIX, reportPath, `${report.detector}@${report.detectorVersion}`, run].join('|')
}

/** `marks` with one detection's mark set, or taken off when `status` is null. */
export function withMark(
  marks: TriageOverrides,
  id: string,
  status: TriageStatus | null,
): TriageOverrides {
  const out = { ...marks }
  if (status === null) delete out[id]
  else out[id] = status
  return out
}

/**
 * The saved marks for ids the report still has. Anything unreadable (storage
 * blocked, bad JSON, an unknown status) reads as no mark rather than an error:
 * the marks are a convenience, never data the page depends on.
 */
export function loadMarks(
  storage: MarkStorage | null,
  key: string | null,
  ids: ReadonlySet<string>,
): TriageOverrides {
  if (!storage || key === null) return {}
  let raw: string | null
  try {
    raw = storage.getItem(key)
  } catch {
    return {}
  }
  if (!raw) return {}
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    return {}
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return {}
  const out: TriageOverrides = {}
  for (const [id, status] of Object.entries(parsed)) {
    if (ids.has(id) && (TRIAGE_STATUSES as unknown[]).includes(status)) {
      out[id] = status as TriageStatus
    }
  }
  return out
}

/** Save the marks; an empty set removes the entry. Returns false if storage refused. */
export function saveMarks(
  storage: MarkStorage | null,
  key: string | null,
  marks: TriageOverrides,
): boolean {
  if (!storage || key === null) return false
  try {
    if (Object.keys(marks).length === 0) storage.removeItem(key)
    else storage.setItem(key, JSON.stringify(marks))
    return true
  } catch {
    return false
  }
}

/** The browser's local storage, or null where it is blocked (some private modes). */
export function browserStorage(): MarkStorage | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage
  } catch {
    return null
  }
}
