/**
 * The plot-screen page: `?screen=<path to plots.geojson>`. A header, the
 * plot list with status filters, the map, and the selected plot's sheet.
 */

import { DataError, sameOriginPath, siblingPath } from './data'
import { type Raw, html, keyDelta, setHtml, stepId } from './dom'
import {
  type PlotScreen,
  type ToneFilter,
  parseScreen,
  plotQueue,
  renderPlotSheet,
  renderScreenQueue,
  toneCounts,
} from './plot-screen'
import { type ScreenMap, createScreenMap } from './screen-map'

export async function bootstrapScreen(root: HTMLElement, requested: string): Promise<void> {
  let screen: PlotScreen
  // Only a path on this server: a screen file from elsewhere could carry links
  // the reviewer did not expect.
  const source = sameOriginPath(requested, window.location.origin)
  if (!source) {
    setHtml(root, screenFatal(new DataError('?screen= must be a path on this server'), requested))
    return
  }
  try {
    const response = await fetch(source)
    if (!response.ok) throw new DataError(`${source}: HTTP ${response.status}`)
    screen = parseScreen(await response.json(), source)
  } catch (error) {
    setHtml(root, screenFatal(error, source))
    return
  }
  mountScreen(root, screen, source)
}

function screenFatal(error: unknown, source: string): Raw {
  const message = error instanceof Error ? error.message : String(error)
  return html`
    <div class="fatal">
      <div class="fatal-title">CANNOT LOAD PLOT SCREEN</div>
      <div class="fatal-message">${message}</div>
      <div class="fatal-hint">
        The viewer only renders files the screener wrote. Produce one with
        <code>uv run understory-screen-plots plots.geojson --out data/scratch/screen</code>
        and open <code>?screen=/data/scratch/screen/plots.geojson</code>. Tried:
        <code>${source}</code>.
      </div>
    </div>
  `
}

export function screenSummary(screen: PlotScreen): string {
  const counts = toneCounts(screen.plots)
  const parts = [`${counts.all} ${counts.all === 1 ? 'plot' : 'plots'}`]
  if (counts.check) parts.push(`${counts.check} to check first`)
  if (counts.radar) parts.push(`${counts.radar} radar only`)
  if (counts.mapOnly) parts.push(`${counts.mapOnly} loss map only`)
  if (counts.none) parts.push(`${counts.none} not screened`)
  return parts.join(' · ')
}

/**
 * The plot named by `?plot=` when the file has it, else the first in the list,
 * so a link to one plot opens on that plot.
 */
export function initialPlot(screen: PlotScreen, search: string): string | null {
  const wanted = new URLSearchParams(search).get('plot')
  if (wanted && screen.plots.some((p) => p.id === wanted)) return wanted
  return plotQueue(screen.plots, 'all')[0]?.id ?? null
}

/** The screener's other outputs, written beside plots.geojson. */
export function siblingOutputs(source: string): { csv: string; report: string } {
  const path = source.split('?')[0] ?? source
  return { csv: siblingPath(path, 'plots.csv'), report: siblingPath(path, 'plots.html') }
}

function mountScreen(root: HTMLElement, screen: PlotScreen, source: string): void {
  let filter: ToneFilter = 'all'
  let query = ''
  let selectedId: string | null = initialPlot(screen, window.location.search)
  // Read before the first render writes the selection into the address.
  const linked = new URLSearchParams(window.location.search).get('plot') === selectedId
  // The address names a plot only once someone has picked one (or the link
  // already did). Opening the page shows every plot, and a reload or a shared
  // link should too, not zoom to whichever plot happened to be listed first.
  let chosen = linked
  const outputs = siblingOutputs(source)

  setHtml(
    root,
    html`
      <div class="app">
        <header class="header">
          <div class="brand">
            <div class="brand-mark">U</div>
            <div class="brand-name">Understory</div>
            <div class="chip-mono">plot screen</div>
          </div>
          <div class="spacer"></div>
          <div class="header-meta">${screenSummary(screen)}</div>
          <nav class="screen-links" aria-label="Screener outputs">
            <a href="${outputs.report}" target="_blank" rel="noopener" hidden data-output>Printable report</a>
            <a href="${outputs.csv}" download hidden data-output>Download CSV</a>
          </nav>
        </header>
        <div class="load-note">
          <span class="load-note-key">reading</span>
          <span>
            Statuses are a second opinion for a reviewer, not a compliance decision. Radar:
            Sentinel-1 2020 coherence; loss: Hansen Global Forest Change; images: Sentinel-2 L2A.
          </span>
        </div>
        <div class="alerts">
          <aside class="queue">
            <label class="screen-search">
              <span class="visually-hidden">Find a plot by id</span>
              <input type="search" placeholder="Find a plot id" autocomplete="off" data-plot-search />
            </label>
            <div class="screen-queue" data-queue></div>
            <div class="screen-keys">↑ ↓ move between plots</div>
          </aside>
          <main class="map-pane"><div class="map-canvas" data-map></div></main>
          <aside class="inspector" data-inspector></aside>
        </div>
        <footer class="footer">
          <span>EUDR cut-off 31 December 2020</span>
          <div class="spacer"></div>
          <span class="footer-source">${source}</span>
        </footer>
      </div>
    `,
  )
  const queueEl = root.querySelector<HTMLElement>('[data-queue]')
  const inspectorEl = root.querySelector<HTMLElement>('[data-inspector]')
  const mapEl = root.querySelector<HTMLElement>('[data-map]')
  if (!queueEl || !inspectorEl || !mapEl) throw new Error('plot screen shell is incomplete')

  let map: ScreenMap | null = null
  function render(): void {
    if (!queueEl || !inspectorEl) return
    setHtml(queueEl, renderScreenQueue(screen.plots, filter, selectedId, query))
    const plot = screen.plots.find((p) => p.id === selectedId) ?? null
    setHtml(inspectorEl, renderPlotSheet(plot, screen.sources))
    settle()
  }

  // Moving the map and rewriting the address wait until the selection rests,
  // so holding an arrow key does not queue a fly-to and a history write per plot.
  let settling: ReturnType<typeof setTimeout> | undefined
  function settle(): void {
    clearTimeout(settling)
    settling = setTimeout(() => {
      map?.update(selectedId)
      rememberPlot(selectedId, chosen)
    }, 150)
  }

  /**
   * Re-render, then put focus back where it was: render() replaces the list,
   * so a focused row or filter button would otherwise drop focus to the page.
   */
  function renderKeepingFocus(focusSelectedRow: boolean): void {
    const active = document.activeElement
    const inQueue = queueEl?.contains(active) ?? false
    const tone = inQueue ? active?.getAttribute('data-tone') : null
    render()
    const row = queueEl?.querySelector<HTMLElement>('.queue-row.is-selected')
    row?.scrollIntoView({ block: 'nearest' })
    if (!inQueue) return
    const again = tone
      ? queueEl?.querySelector<HTMLElement>(`[data-tone="${tone}"]`)
      : focusSelectedRow
        ? row
        : null
    again?.focus({ preventScroll: true })
  }

  function select(id: string | null): void {
    selectedId = id
    chosen = true
    renderKeepingFocus(true)
  }

  /**
   * Keep the current list's selection valid after the filter or search changes.
   * A search that matches nothing keeps the selection (``keepWhenEmpty``), so
   * clearing it returns to the plot that was open; a filter does not.
   */
  function keepSelectionInQueue(keepWhenEmpty = false): void {
    const queue = plotQueue(screen.plots, filter, query)
    if (keepWhenEmpty && queue.length === 0) return
    if (queue.some((p) => p.id === selectedId)) {
      // Searching down to one plot is picking it, even if it was already open.
      if (query && queue.length === 1) chosen = true
      return
    }
    // The page moves to another plot, so the address has to follow it.
    selectedId = queue[0]?.id ?? null
    chosen = true
  }

  const searchEl = root.querySelector<HTMLInputElement>('[data-plot-search]')

  /** A plot picked on the map is shown in the list too: widen the filter or search if needed. */
  function selectFromMap(id: string): void {
    const shown = () => plotQueue(screen.plots, filter, query).some((p) => p.id === id)
    // The search first, the filter only if that is not enough.
    if (!shown()) {
      query = ''
      if (searchEl) searchEl.value = ''
    }
    if (!shown()) filter = 'all'
    select(id)
  }

  searchEl?.addEventListener('input', (event) => {
    query = (event.target as HTMLInputElement).value
    keepSelectionInQueue(true)
    render()
  })

  // On the document, so the keys work when nothing has focus as well as from the
  // plot list and search box; elsewhere (the map, the plot sheet, the page) the
  // arrow keys keep their usual job of panning or scrolling.
  const listPane = queueEl.closest('.queue')
  document.addEventListener('keydown', (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
    const target = event.target
    const onPage = target === document.body || target === document.documentElement
    const inList = target instanceof Node && (listPane?.contains(target) ?? false)
    if (!onPage && !inList) return
    const delta = keyDelta(event.key, target instanceof HTMLInputElement)
    if (delta === 0) return
    const ids = plotQueue(screen.plots, filter, query).map((p) => p.id)
    if (ids.length === 0) return // nothing to step to; keep the open plot
    event.preventDefault()
    select(stepId(ids, selectedId, delta))
  })

  root.addEventListener('click', (event) => {
    const target = event.target
    if (!(target instanceof Element)) return
    const tone = target.closest('[data-tone]')?.getAttribute('data-tone')
    if (tone) {
      filter = tone as ToneFilter
      keepSelectionInQueue()
      renderKeepingFocus(false)
      return
    }
    const id = target.closest('[data-plot]')?.getAttribute('data-plot')
    if (id) select(id)
  })

  render()
  showOutputsThatExist(root)
  map = createScreenMap(mapEl, screen.plots, selectedId, selectFromMap, linked)
}

/** Show a link to the CSV or printable report only once the server has it. */
function showOutputsThatExist(root: HTMLElement): void {
  for (const link of root.querySelectorAll<HTMLAnchorElement>('[data-output]')) {
    const wanted = link.hasAttribute('download') ? 'text/csv' : 'text/html'
    fetch(link.href, { method: 'HEAD' })
      .then((response) => {
        // A host that answers every path with the app shell is not the file.
        const type = response.headers.get('content-type') ?? ''
        if (response.ok && type.startsWith(wanted)) link.hidden = false
      })
      .catch(() => {})
  }
}

/** Put the selected plot in the address bar, so the page can be shared open on it. */
function rememberPlot(id: string | null, chosen: boolean): void {
  const search = plotSearch(window.location.search, id, chosen)
  if (search === window.location.search) return
  const url = new URL(window.location.href)
  url.search = search
  window.history.replaceState(null, '', url)
}

/**
 * The query string with `plot=` set to the selected plot, but only once a plot
 * has been chosen. Before that the address opens on all plots, so a `plot=`
 * still in it names a plot this file does not have, and is dropped.
 */
export function plotSearch(search: string, id: string | null, chosen: boolean): string {
  const params = new URLSearchParams(search)
  if (!chosen && !params.has('plot')) return search
  if (!chosen || id === null) params.delete('plot')
  else params.set('plot', id)
  const out = params.toString()
  return out ? `?${out}` : ''
}
