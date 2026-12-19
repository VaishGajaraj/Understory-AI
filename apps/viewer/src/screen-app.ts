/**
 * The plot-screen page: `?screen=<path to plots.geojson>`. A header, the
 * plot list with status filters, the map, and the selected plot's sheet.
 */

import { DataError } from './data'
import { type Raw, html, setHtml } from './dom'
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

/**
 * Only a path on this server: the viewer serves the repository's own output,
 * and a screen file from elsewhere could carry links the reviewer did not expect.
 */
export function sameOriginPath(source: string, origin: string): string | null {
  try {
    const url = new URL(source, origin)
    return url.origin === origin ? `${url.pathname}${url.search}` : null
  } catch {
    return null
  }
}

export async function bootstrapScreen(root: HTMLElement, requested: string): Promise<void> {
  let screen: PlotScreen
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
        <code>${source}</code>. Tried: <code>${source}</code>.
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

function mountScreen(root: HTMLElement, screen: PlotScreen, source: string): void {
  let filter: ToneFilter = 'all'
  let selectedId: string | null = plotQueue(screen.plots, 'all')[0]?.id ?? null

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
        </header>
        <div class="load-note">
          <span class="load-note-key">reading</span>
          <span>
            Statuses are a second opinion for a reviewer, not a compliance decision. Radar:
            Sentinel-1 2020 coherence; loss: Hansen Global Forest Change; images: Sentinel-2 L2A.
          </span>
        </div>
        <div class="alerts">
          <aside class="queue" data-queue></aside>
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
    setHtml(queueEl, renderScreenQueue(screen.plots, filter, selectedId))
    const plot = screen.plots.find((p) => p.id === selectedId) ?? null
    setHtml(inspectorEl, renderPlotSheet(plot, screen.sources))
    map?.update(selectedId)
  }

  root.addEventListener('click', (event) => {
    const target = event.target
    if (!(target instanceof Element)) return
    const tone = target.closest('[data-tone]')?.getAttribute('data-tone')
    if (tone) {
      filter = tone as ToneFilter
      const queue = plotQueue(screen.plots, filter)
      if (!queue.some((p) => p.id === selectedId)) selectedId = queue[0]?.id ?? null
      render()
      return
    }
    const id = target.closest('[data-plot]')?.getAttribute('data-plot')
    if (id) {
      selectedId = id
      render()
    }
  })

  render()
  map = createScreenMap(mapEl, screen.plots, selectedId, (id) => {
    selectedId = id
    render()
  })
}
