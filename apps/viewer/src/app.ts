/**
 * The shell: header tabs, footer, export, and the state that the two views
 * render from. Small enough that a re-render on every state change is the
 * right answer — no framework, no virtual DOM.
 */

import { renderInspector, renderLegend, renderMapCaption, renderQueue } from './alerts-view'
import { DataError, type LoadedBenchmark, loadBenchmark, sourcesFromQuery } from './data'
import { type Raw, html, keyDelta, setHtml, stepId } from './dom'
import { downloadAlerts } from './export'
import { type DetectionMap, createDetectionMap } from './map'
import { renderReport } from './report-view'
import { bootstrapScreen } from './screen-app'
import {
  type QueueFilter,
  type QueueSort,
  type TriageOverrides,
  type TriageRow,
  type TriageStatus,
  buildRows,
  detectionWindow,
  filterCounts,
  queueFor,
  statusFromMatch,
} from './triage'
import { browserStorage, loadMarks, marksKey, nextMark, saveMarks, withMark } from './triage-store'

type View = 'alerts' | 'report'

interface State {
  view: View
  selectedId: string | null
  filter: QueueFilter
  sort: QueueSort
  labelsVisible: boolean
  overrides: TriageOverrides
}

export async function bootstrap(root: HTMLElement): Promise<void> {
  const screen = new URLSearchParams(window.location.search).get('screen')
  if (screen) {
    await bootstrapScreen(root, screen)
    return
  }
  let loaded: LoadedBenchmark
  try {
    loaded = await loadBenchmark(sourcesFromQuery(window.location.search, window.location.origin))
  } catch (error) {
    setHtml(root, fatal(error))
    return
  }
  mount(root, loaded)
}

function fatal(error: unknown): Raw {
  const message = error instanceof Error ? error.message : String(error)
  return html`
    <div class="fatal">
      <div class="fatal-title">CANNOT LOAD BENCHMARK OUTPUT</div>
      <div class="fatal-message">${message}</div>
      <div class="fatal-hint">
        The viewer only renders files the pipeline wrote. Produce them with
        <code>make toy-bench</code> (writes <code>benchmarks/toy/reports/toy.json</code> and
        <code>toy-alerts.geojson</code>), or point the viewer elsewhere with
        <code>?report=…&amp;labels=…</code>.
        ${error instanceof DataError ? '' : 'This was not a data error — see the console.'}
      </div>
    </div>
  `
}

function mount(root: HTMLElement, loaded: LoadedBenchmark): void {
  const { report } = loaded
  const storage = browserStorage()
  const marks = marksKey(loaded.resolved.report, report, loaded.reportLastModified)
  const ids = new Set(report.detections.map((d) => d.id))
  // Whether the browser will keep marks for this run: no storage, or no way to
  // tell this run from a later one at the same path, means it will not.
  let marksKept = storage !== null && marks !== null
  // True when a clear could not remove the kept marks, so a reload would restore them.
  let clearFailed = false
  const state: State = {
    view: 'alerts',
    selectedId: null,
    filter: 'all',
    sort: 'score',
    labelsVisible: true,
    overrides: loadMarks(storage, marks, ids) ?? {},
  }

  setHtml(root, shell(loaded))
  const queueEl = required(root, '[data-queue]')
  const inspectorEl = required(root, '[data-inspector]')
  const legendEl = required(root, '[data-legend]')
  const captionEl = required(root, '[data-caption]')
  const reportEl = required(root, '[data-report-view]')
  const alertsEl = required(root, '[data-alerts-view]')
  const mapEl = required(root, '[data-map]')

  const rowsFor = (overrides: TriageOverrides): TriageRow[] =>
    buildRows(report.detections, loaded.labels, report.tolerances, overrides)

  let rows = rowsFor(state.overrides)
  state.selectedId = queueFor(rows, state.filter, state.sort)[0]?.detection.id ?? null

  let map: DetectionMap | null = null

  function render(): void {
    rows = rowsFor(state.overrides)
    const queue = queueFor(rows, state.filter, state.sort)
    setHtml(
      queueEl,
      renderQueue({
        queue,
        counts: filterCounts(rows),
        filter: state.filter,
        sort: state.sort,
        selectedId: state.selectedId,
        marks: Object.keys(state.overrides).length,
        marksKept,
        clearFailed,
      }),
    )
    const selected = rows.find((row) => row.detection.id === state.selectedId) ?? null
    setHtml(inspectorEl, renderInspector(selected, report.tolerances))
    setHtml(legendEl, renderLegend(state.labelsVisible, loaded.labels.length))
    setHtml(captionEl, renderMapCaption(report.benchmark, loaded.aoi !== null))
    setHtml(reportEl, renderReport(loaded))

    alertsEl.style.display = state.view === 'alerts' ? 'flex' : 'none'
    reportEl.style.display = state.view === 'report' ? 'block' : 'none'
    for (const tab of root.querySelectorAll('[data-view]')) {
      tab.classList.toggle('is-active', tab.getAttribute('data-view') === state.view)
    }

    map?.update({
      rows,
      labels: loaded.labels,
      selectedId: state.selectedId,
      labelsVisible: state.labelsVisible,
    })
  }

  /** Mark the selected detection, or take the mark off if it already has it. */
  function toggleMark(status: TriageStatus): void {
    const id = state.selectedId
    if (!id) return
    const before = queueFor(rows, state.filter, state.sort).map((row) => row.detection.id)
    const at = before.indexOf(id)
    // Start from what storage holds now, so another tab's marks are not overwritten.
    const stored = (marksKept ? loadMarks(storage, marks, ids) : null) ?? state.overrides
    // A mark equal to the status the row already inherits from its label would
    // add nothing; pressing it takes any mark off instead, as for its own mark.
    const inherited = statusFromMatch(rows.find((row) => row.detection.id === id)?.match ?? null)
    state.overrides = withMark(stored, id, nextMark(stored[id], status, inherited))
    marksKept = saveMarks(storage, marks, state.overrides)
    if (marksKept) clearFailed = false
    rows = rowsFor(state.overrides)
    // A mark can move the row out of a filtered list; keep the place in the list.
    const after = queueFor(rows, state.filter, state.sort).map((row) => row.detection.id)
    if (at >= 0 && !after.includes(id)) {
      state.selectedId = after[Math.min(at, after.length - 1)] ?? null
    }
    renderKeepingFocus()
  }

  // Another tab marking the same run updates this one.
  // Skipped while this tab's own saves fail: its unsaved marks would be lost.
  window.addEventListener('storage', (event) => {
    if (marks === null || event.key !== marks || !marksKept) return
    const stored = loadMarks(storage, marks, ids)
    if (stored === null) return
    state.overrides = stored
    rows = rowsFor(state.overrides)
    keepSelectionInQueue()
    renderKeepingFocus()
  })

  /** A filter change keeps the selection only if the new list still shows it. */
  function keepSelectionInQueue(): void {
    const queue = queueFor(rows, state.filter, state.sort)
    if (!queue.some((row) => row.detection.id === state.selectedId)) {
      state.selectedId = queue[0]?.detection.id ?? null
    }
  }

  /**
   * render() replaces the list, so a focused row or filter chip would drop focus
   * to the page; put it back on the same chip, or on the selected row.
   */
  function renderKeepingFocus(): void {
    const active = document.activeElement
    const inQueue = queueEl.contains(active)
    const chip = inQueue ? active?.getAttribute('data-filter') : null
    render()
    const row = queueEl.querySelector<HTMLElement>('.queue-row.is-selected')
    row?.scrollIntoView({ block: 'nearest' })
    if (!inQueue) return
    const again = chip ? queueEl.querySelector<HTMLElement>(`[data-filter="${chip}"]`) : row
    again?.focus({ preventScroll: true })
  }

  // c and x mark the selected alert from anywhere on the alerts view but a text
  // field; the Report tab ignores the keys.
  document.addEventListener('keydown', (event) => {
    if (state.view !== 'alerts') return
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
    const target = event.target
    const typing =
      target instanceof HTMLInputElement ||
      target instanceof HTMLTextAreaElement ||
      target instanceof HTMLSelectElement ||
      (target instanceof HTMLElement && target.isContentEditable)
    if (typing) return
    const key = event.key.toLowerCase()
    if (key === 'c' || key === 'x') {
      event.preventDefault()
      // A held key would flip the mark on and off with each repeat.
      if (!event.repeat) toggleMark(key === 'c' ? 'confirmed' : 'rejected')
      return
    }
    // Arrows move through the queue only from the queue or the bare page; the
    // map pans with them and the inspector scrolls.
    const onPage = target === document.body || target === document.documentElement
    if (!onPage && !(target instanceof Node && queueEl.contains(target))) return
    const delta = keyDelta(event.key, false)
    if (delta === 0) return
    event.preventDefault()
    const queueIds = queueFor(rows, state.filter, state.sort).map((row) => row.detection.id)
    state.selectedId = stepId(queueIds, state.selectedId, delta)
    renderKeepingFocus()
  })

  root.addEventListener('click', (event) => {
    const target = event.target
    if (!(target instanceof Element)) return

    const view = target.closest('[data-view]')?.getAttribute('data-view')
    if (view === 'alerts' || view === 'report') {
      state.view = view
      render()
      // MapLibre sizes itself to a hidden pane as 0x0; tell it to look again.
      if (view === 'alerts') map?.resize()
      return
    }

    const selectId = target.closest('[data-select]')?.getAttribute('data-select')
    if (selectId) {
      state.selectedId = selectId
      renderKeepingFocus()
      return
    }

    const filter = target.closest('[data-filter]')?.getAttribute('data-filter')
    if (filter) {
      state.filter = filter as QueueFilter
      keepSelectionInQueue()
      renderKeepingFocus()
      return
    }

    if (target.closest('[data-clear-marks]')) {
      const n = Object.keys(state.overrides).length
      if (!window.confirm(`Remove all ${n} ${n === 1 ? 'mark' : 'marks'} for this run?`)) return
      state.overrides = {}
      marksKept = saveMarks(storage, marks, state.overrides)
      clearFailed = !marksKept && storage !== null && marks !== null
      rows = rowsFor(state.overrides)
      keepSelectionInQueue()
      renderKeepingFocus()
      return
    }

    if (target.closest('[data-cycle-sort]')) {
      state.sort = state.sort === 'score' ? 'recent' : 'score'
      render()
      return
    }

    if (target.closest('[data-toggle-labels]')) {
      state.labelsVisible = !state.labelsVisible
      render()
      return
    }

    const triage = target.closest('[data-triage]')?.getAttribute('data-triage')
    if (triage) {
      toggleMark(triage as TriageStatus)
      return
    }

    if (target.closest('[data-export]')) {
      downloadAlerts(rows, report)
    }
  })

  render()

  map = createDetectionMap(
    {
      container: mapEl,
      aoi: loaded.aoi,
      onSelect: (id) => {
        // A detection picked on the map is shown in the list too.
        if (!queueFor(rows, state.filter, state.sort).some((row) => row.detection.id === id)) {
          state.filter = 'all'
        }
        state.selectedId = id
        renderKeepingFocus()
      },
    },
    {
      rows,
      labels: loaded.labels,
      selectedId: state.selectedId,
      labelsVisible: state.labelsVisible,
    },
  )
}

function required(root: ParentNode, selector: string): HTMLElement {
  const found = root.querySelector(selector)
  if (!(found instanceof HTMLElement)) throw new Error(`viewer shell is missing ${selector}`)
  return found
}

/**
 * `?labels=` is free-form, so the collection on screen may not be the one the
 * run was scored against. data.crossCheckLabels refuses the collections it can
 * prove wrong; what it cannot prove belongs on screen, above both tabs, rather
 * than in a comment — the Alerts tab saying "no matching label" while the
 * Report tab prints a true positive is exactly the failure this names.
 */
export function labelCheckStrip(loaded: LoadedBenchmark): Raw {
  const check = loaded.labelCheck
  return html`
    <div class="load-note">
      <span class="load-note-key">labels ⚖</span>
      <span>
        ${loaded.resolved.labels} agrees with the report on ${check.agreed.join(' · ')}.
        ${check.limits}
      </span>
    </div>
  `
}

function shell(loaded: LoadedBenchmark): Raw {
  const { report } = loaded
  const window_ = detectionWindow(report.detections)
  const range = window_ ? `${window_.start} → ${window_.end}` : 'no detections in this run'
  const stack = report.killCriteria.synthetic
    ? 'synthetic coherence stack'
    : 'NISAR L-band · 12-day repeat'
  return html`
    <div class="app">
      <header class="header">
        <div class="brand">
          <div class="brand-mark">U</div>
          <div class="brand-name">Understory</div>
          <div class="chip-mono">${report.benchmark}</div>
        </div>
        <nav class="tabs">
          <button class="tab is-active" data-view="alerts" type="button">Alerts</button>
          <button class="tab" data-view="report" type="button">Benchmark report</button>
        </nav>
        <div class="spacer"></div>
        <div class="header-meta">${range} · ${stack}</div>
        <button class="export-btn" data-export type="button">↓ Export alerts.geojson</button>
      </header>

      ${labelCheckStrip(loaded)}

      <div class="alerts" data-alerts-view>
        <aside class="queue" data-queue></aside>
        <main class="map-pane">
          <div class="map-canvas" data-map></div>
          <div class="map-caption" data-caption></div>
          <div class="map-legend" data-legend></div>
        </main>
        <aside class="inspector" data-inspector></aside>
      </div>

      <div class="report" data-report-view style="display:none"></div>

      <footer class="footer">
        <span>methodology v${report.methodologyVersion}</span>
        <span>labels v${report.labelsVersion} · CC-BY 4.0</span>
        <span>detector ${report.detector} ${report.detectorVersion}</span>
        <div class="spacer"></div>
        <span class="footer-source">${loaded.resolved.report}</span>
        <span class="footer-warn">⚠ pre-calibration NISAR stream</span>
      </footer>
    </div>
  `
}
