/**
 * The plot-screen view: a buyer's plots after `understory-screen-plots`,
 * on a map coloured by status, with a filterable list and one plot's sheet.
 *
 * It reads `plots.geojson` exactly as the screener wrote it. A missing field
 * is a DataError naming the plot and the field, never a default, because a
 * reviewer acts on these statuses.
 */

import type { Feature, FeatureCollection, Geometry } from 'geojson'

import { DataError } from './data'
import { type Raw, html } from './dom'

export const LOSS_BANDS = ['2001-2019', '2020', '2021', '2022-2025'] as const
export type LossBand = (typeof LOSS_BANDS)[number]

/** The screener's statuses in the viewer's own urgency order (not the screener's), most urgent first. */
export const STATUS_ORDER = [
  'loss after 2020, change seen in 2020: check',
  'Hansen loss in 2020 or later, no radar change: check',
  'change seen in 2020, no clear 2020 image: radar only',
  'change seen in 2020',
  'no change seen in 2020',
  'no watched forest in the plot',
  'study tile could not be read',
  'outside the screened tiles',
] as const

export type ScreenStatus = (typeof STATUS_ORDER)[number]

const UNSCREENED: readonly ScreenStatus[] = [
  'study tile could not be read',
  'outside the screened tiles',
]

export type StatusTone = 'check' | 'radar' | 'change' | 'clear' | 'mapOnly' | 'none'

const TONE: Record<ScreenStatus, StatusTone> = {
  'loss after 2020, change seen in 2020: check': 'check',
  'Hansen loss in 2020 or later, no radar change: check': 'check',
  'change seen in 2020, no clear 2020 image: radar only': 'radar',
  'change seen in 2020': 'change',
  'no change seen in 2020': 'clear',
  'no watched forest in the plot': 'mapOnly',
  'study tile could not be read': 'none',
  'outside the screened tiles': 'none',
}

export const TONE_COLOR: Record<StatusTone, string> = {
  check: '#c76e5e',
  radar: '#e8a33d',
  change: '#d9c46a',
  clear: '#57b87b',
  mapOnly: '#7fa7c9',
  none: '#8fa396',
}

export const TONE_LABEL: Record<StatusTone, string> = {
  check: 'Check first',
  radar: 'Radar only',
  change: 'Change seen',
  clear: 'No change',
  mapOnly: 'Loss map only',
  none: 'Not screened',
}

export function toneOf(status: ScreenStatus): StatusTone {
  return TONE[status]
}

export interface ScreenedPlot {
  id: string
  status: ScreenStatus
  geometry: Geometry
  site: string | null
  geometryType: string
  areaHa: number | null
  radarCells: number | null
  watchedCells: number | null
  flaggedCells: number | null
  firstAlert: string | null
  clearLook: boolean | null
  loss: Record<LossBand, number> | null
  lossAfter2020: boolean | null
  reason: string | null
  /** The supplier's outline crossed itself and the screener split it into valid parts. */
  outlineRepaired: boolean
}

export interface PlotScreen {
  plots: ScreenedPlot[]
  sources: { name: string; citation?: string; url?: string }[]
}

type Props = Record<string, unknown>

function field<T>(props: Props, key: string, plot: string, ok: (v: unknown) => v is T): T {
  if (!(key in props)) throw new DataError(`plot ${plot}: missing field "${key}"`)
  const value = props[key]
  if (!ok(value)) throw new DataError(`plot ${plot}: field "${key}" has the wrong type`)
  return value
}

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)
const isNumOrNull = (v: unknown): v is number | null => v === null || isNum(v)
const isStr = (v: unknown): v is string => typeof v === 'string'
const isStrOrNull = (v: unknown): v is string | null => v === null || isStr(v)
const isBool = (v: unknown): v is boolean => typeof v === 'boolean'
const isBoolOrNull = (v: unknown): v is boolean | null => v === null || typeof v === 'boolean'
const isStatus = (v: unknown): v is ScreenStatus =>
  typeof v === 'string' && (STATUS_ORDER as readonly string[]).includes(v)

/** Optional in the file only for plots that were never screened. */
function screenedField<T>(
  props: Props,
  key: string,
  plot: string,
  ok: (v: unknown) => v is T,
): T | null {
  return key in props ? field(props, key, plot, ok) : null
}

export function parseScreen(json: unknown, source: string): PlotScreen {
  const collection = json as FeatureCollection
  if (collection?.type !== 'FeatureCollection' || !Array.isArray(collection.features)) {
    throw new DataError(`${source}: not a GeoJSON FeatureCollection`)
  }
  const plots = collection.features.map((feature: Feature, i) => {
    const props = (feature.properties ?? {}) as Props
    const id = isStr(props.plot) ? props.plot : String(feature.id ?? `feature ${i + 1}`)
    if (!feature.geometry) throw new DataError(`plot ${id}: no geometry`)
    const status = field(props, 'status', id, isStatus)
    // Every status but these two comes from a screen, so its facts are required.
    const screened = !UNSCREENED.includes(status)
    const get = screened ? field : screenedField
    const loss = screened
      ? (Object.fromEntries(
          LOSS_BANDS.map((band) => [band, field(props, `Hansen loss ${band} ha`, id, isNum)]),
        ) as Record<LossBand, number>)
      : null
    return {
      id,
      status,
      geometry: feature.geometry,
      site: field(props, 'site', id, isStrOrNull),
      geometryType: field(props, 'geometry', id, isStr),
      areaHa: field(props, 'area ha', id, isNumOrNull),
      radarCells: get(props, 'radar cells', id, isNumOrNull),
      watchedCells: get(props, 'watched forest cells', id, isNumOrNull),
      flaggedCells: get(props, 'flagged cells', id, isNumOrNull),
      firstAlert: get(props, 'first 2020 alert', id, isStrOrNull),
      clearLook: get(props, 'clear Sentinel-2 look by 31 December 2020', id, isBoolOrNull),
      loss,
      lossAfter2020: get(props, 'Hansen loss after 2020', id, isBoolOrNull),
      reason: screenedField(props, 'reason', id, isStrOrNull),
      // Written only for a repaired plot; absent means the outline is as declared.
      outlineRepaired: screenedField(props, 'outline repaired', id, isBool) === true,
    }
  })
  const ids = new Set<string>()
  for (const plot of plots) {
    if (ids.has(plot.id)) throw new DataError(`${source}: plot id ${plot.id} appears twice`)
    ids.add(plot.id)
  }
  const meta = (collection as unknown as { properties?: Props }).properties ?? {}
  const sources = Object.values((meta.sources ?? {}) as Record<string, unknown>).filter(
    (s): s is { name: string; citation?: string; url?: string } =>
      typeof s === 'object' && s !== null && isStr((s as Props).name),
  )
  return { plots, sources }
}

export type ToneFilter = StatusTone | 'all'

export function toneCounts(plots: ScreenedPlot[]): Record<ToneFilter, number> {
  const out: Record<ToneFilter, number> = {
    all: plots.length,
    check: 0,
    radar: 0,
    change: 0,
    clear: 0,
    mapOnly: 0,
    none: 0,
  }
  for (const plot of plots) out[toneOf(plot.status)] += 1
  return out
}

/**
 * Plots to list: the chosen tone, whose id contains `query` (any case), most
 * urgent status first, then by id.
 */
export function plotQueue(plots: ScreenedPlot[], filter: ToneFilter, query = ''): ScreenedPlot[] {
  const rank = (s: ScreenStatus) => STATUS_ORDER.indexOf(s)
  const needle = query.trim().toLocaleLowerCase('en')
  return plots
    .filter((p) => filter === 'all' || toneOf(p.status) === filter)
    .filter((p) => !needle || p.id.toLocaleLowerCase('en').includes(needle))
    .sort(
      (a, b) =>
        rank(a.status) - rank(b.status) || a.id.localeCompare(b.id, 'en', { numeric: true }),
    )
}

/** Only http(s) links from a loaded file become links; anything else is shown as text. */
export function safeUrl(value: string | undefined): string | null {
  if (!value) return null
  try {
    const url = new URL(value)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}

function ha(value: number | null): string {
  return value === null ? '–' : `${value.toFixed(2)} ha`
}

function yesNo(value: boolean | null): string {
  return value === null ? '–' : value ? 'yes' : 'no'
}

/** "12 plots", or "3 of 12 plots" when a status filter or a search narrows the list. */
export function queueCount(shown: number, total: number): string {
  const noun = total === 1 ? 'plot' : 'plots'
  return shown === total ? `${total} ${noun}` : `${shown} of ${total} ${noun}`
}

export function renderScreenQueue(
  plots: ScreenedPlot[],
  filter: ToneFilter,
  selectedId: string | null,
  query = '',
): Raw {
  const counts = toneCounts(plots)
  const tones: ToneFilter[] = ['all', 'check', 'radar', 'change', 'clear', 'mapOnly', 'none']
  const queue = plotQueue(plots, filter, query)
  return html`
    <div class="queue-head">
      <div class="queue-head-row"><span class="queue-count">${queueCount(queue.length, plots.length)}</span></div>
      <div class="tone-filters">
        ${tones.map(
          (tone) => html`
            <button
              type="button"
              class="tone-filter${tone === filter ? ' is-active' : ''}"
              data-tone="${tone}"
              ${counts[tone] === 0 && tone !== 'all' ? html`disabled` : ''}
            >
              ${tone === 'all' ? '' : html`<span class="tone-dot" style="background:${TONE_COLOR[tone]}"></span>`}
              ${tone === 'all' ? 'All' : TONE_LABEL[tone]} <span class="tone-n">${counts[tone]}</span>
            </button>
          `,
        )}
      </div>
    </div>
    <div class="queue-list screen-list">
      ${
        queue.length === 0
          ? html`<div class="queue-empty">${
              query.trim()
                ? `No plot id contains "${query.trim()}" here.`
                : 'No plots with this status.'
            }</div>`
          : queue.map(
              (plot) => html`
                <button
                  type="button"
                  class="queue-row${plot.id === selectedId ? ' is-selected' : ''}"
                  data-plot="${plot.id}"
                  aria-current="${plot.id === selectedId ? 'true' : 'false'}"
                >
                  <div class="row-top">
                    <span class="tone-dot" style="background:${TONE_COLOR[toneOf(plot.status)]}"></span>
                    <span class="row-id">${plot.id}</span>
                  </div>
                  <div class="row-meta">${plot.status}</div>
                </button>
              `,
            )
      }
    </div>
  `
}

/** What a reviewer should do with a plot of this status, in plain words. */
export function nextStep(status: ScreenStatus): string {
  switch (toneOf(status)) {
    case 'check':
      return 'Review this plot before accepting it: the loss map and the radar disagree, or both point to clearing after the cut-off.'
    case 'radar':
      return 'Radar saw change in 2020 and no clear optical image confirms it. Ask the supplier for evidence or wait for an image.'
    case 'change':
      return 'Radar saw change in 2020 and a clear image exists. Check the 2020 image before deciding.'
    case 'clear':
      return 'The radar saw no change in 2020 and the loss map shows no loss from 2020 to 2025. Both miss some clearing, so this lowers the risk but does not prove the plot is clean.'
    case 'mapOnly':
      return 'The radar does not watch this ground (under 70 % canopy in 2000, cleared before 2020, or no radar data here). The loss map shows no loss from 2020 to 2025; rely on it and your usual checks.'
    default:
      return 'This plot was not screened. Use your usual checks.'
  }
}

/** The next step for one plot: a loss-map check on ground the radar does not watch says so. */
export function stepFor(plot: ScreenedPlot): string {
  if (
    plot.status === 'Hansen loss in 2020 or later, no radar change: check' &&
    plot.watchedCells === 0
  ) {
    return 'The radar does not watch this plot, and the loss map shows loss in 2020 or later. Review it before accepting.'
  }
  return nextStep(plot.status)
}

/**
 * Whether a loss band is one the reviewer is sent to check: loss after 2020
 * always, and 2020 itself when it is what made a no-radar plot a check (as
 * the screener's own report marks it).
 */
export function flagsBand(plot: ScreenedPlot, band: LossBand): boolean {
  if (band === '2021' || band === '2022-2025') return true
  return band === '2020' && plot.status === 'Hansen loss in 2020 or later, no radar change: check'
}

export function renderPlotSheet(plot: ScreenedPlot | null, sources: PlotScreen['sources']): Raw {
  if (!plot) return html`<div class="inspector-empty">Select a plot to see its sheet.</div>`
  const tone = toneOf(plot.status)
  const rows: [string, string][] = [
    ['Site', plot.site ?? '–'],
    [
      'Shape',
      plot.geometryType === 'Point'
        ? 'Point (screened as its ~90 m radar cell)'
        : plot.geometryType,
    ],
    ['Area', ha(plot.areaHa)],
    ['Radar cells', plot.radarCells === null ? '–' : String(plot.radarCells)],
    ['Watched forest cells', plot.watchedCells === null ? '–' : String(plot.watchedCells)],
    ['Cells flagged in 2020', plot.flaggedCells === null ? '–' : String(plot.flaggedCells)],
    ['First 2020 alert', plot.firstAlert ?? '–'],
    ['Clear Sentinel-2 image by 31 Dec 2020', yesNo(plot.clearLook)],
  ]
  return html`
    <div class="inspector-head">
      <div class="inspector-title">Plot ${plot.id}</div>
      <div class="status-pill" style="border-color:${TONE_COLOR[tone]};color:${TONE_COLOR[tone]}">
        ${plot.status}
      </div>
      <p class="sheet-next">${stepFor(plot)}</p>
      ${plot.reason ? html`<p class="sheet-reason">Reason: ${plot.reason}</p>` : ''}
      ${
        plot.outlineRepaired
          ? html`<p class="sheet-reason">Outline repaired: the supplier's ring crossed itself and was split into valid parts before screening. Check the declared outline.</p>`
          : ''
      }
    </div>
    <dl class="sheet-facts">
      ${rows.map(([k, v]) => html`<dt>${k}</dt><dd>${v}</dd>`)}
    </dl>
    ${
      plot.loss
        ? html`
            <div class="report-section-label">Hansen loss inside the plot</div>
            <div class="loss-bars">
              ${LOSS_BANDS.map((band) => {
                const value = plot.loss?.[band] ?? 0
                const max = Math.max(
                  ...LOSS_BANDS.map((b) => plot.loss?.[b] ?? 0),
                  plot.areaHa ?? 0,
                  0.01,
                )
                return html`
                  <div class="loss-row${value > 0 && flagsBand(plot, band) ? ' is-after' : ''}">
                    <span class="loss-band">${band}</span>
                    <span class="loss-bar"><span style="width:${((value / max) * 100).toFixed(1)}%"></span></span>
                    <span class="loss-value">${ha(value)}</span>
                  </div>
                `
              })}
            </div>
          `
        : ''
    }
    <div class="sheet-sources">
      Sources: ${sources.map((s, i) => {
        const url = safeUrl(s.url)
        return html`${i ? ' · ' : ''}${url ? html`<a href="${url}" target="_blank" rel="noopener noreferrer">${s.name}</a>` : s.name}`
      })}
    </div>
  `
}
