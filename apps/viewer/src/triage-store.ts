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
  readonly length: number
  key(index: number): string | null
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
 * The saved marks for ids the report still has: {} when nothing is stored,
 * null when the entry could not be read (storage blocked, bad JSON). A caller
 * about to save must not treat null as "no marks", or one bad read would
 * overwrite every mark. An unknown status or id is dropped.
 */
export function loadMarks(
  storage: MarkStorage | null,
  key: string | null,
  ids: ReadonlySet<string>,
): TriageOverrides | null {
  if (!storage || key === null) return {}
  let raw: string | null
  try {
    raw = storage.getItem(key)
  } catch {
    return null
  }
  if (!raw) return {}
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    return null
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return null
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
  } catch {
    return false
  }
  dropEarlierRuns(storage, key)
  return true
}

/**
 * Remove kept marks of other runs of the same report and detector, so daily
 * runs viewed over months do not fill the browser's storage. Best effort.
 */
function dropEarlierRuns(storage: MarkStorage, key: string): void {
  const sameReport = key.slice(0, key.lastIndexOf('|') + 1)
  try {
    const stale: string[] = []
    for (let i = 0; i < storage.length; i += 1) {
      const other = storage.key(i)
      if (other && other !== key && other.startsWith(sameReport)) stale.push(other)
    }
    for (const other of stale) storage.removeItem(other)
  } catch {
    // Keeping a stale entry is harmless; failing the save over it is not.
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

/**
 * The mark a press of ``status`` leaves on a detection: none when the press
 * repeats its own mark, otherwise ``status``. A press that agrees with the
 * label's status is still kept: marks are stored per run, not per label set,
 * so a review must not depend on which labels happen to be loaded.
 */
export function nextMark(
  current: TriageStatus | undefined,
  status: TriageStatus,
): TriageStatus | null {
  return current === status ? null : status
}
