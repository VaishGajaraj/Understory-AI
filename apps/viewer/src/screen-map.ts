/**
 * The plot-screen map: the buyer's own plot outlines (or points) coloured by
 * status, on the same satellite base as the alerts view. Click selects a plot.
 */

import type { Feature, FeatureCollection } from 'geojson'
import type * as maplibregl from 'maplibre-gl'
import {
  type GeoJSONSource,
  Map as MapLibreMap,
  NavigationControl,
  ScaleControl,
} from 'maplibre-gl'

import { baseStyle } from './map'
import { type ScreenedPlot, TONE_COLOR, toneOf } from './plot-screen'
import { bboxOf } from './triage'

export interface ScreenMap {
  update(selectedId: string | null): void
  resize(): void
}

export function plotFeatures(plots: ScreenedPlot[], selectedId: string | null): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: plots.map(
      (plot): Feature => ({
        type: 'Feature',
        geometry: plot.geometry,
        properties: {
          id: plot.id,
          color: TONE_COLOR[toneOf(plot.status)],
          selected: plot.id === selectedId,
        },
      }),
    ),
  }
}

/** [west, south, east, north] around every plot, padded so a single point is not a zero box. */
export function screenBounds(plots: ScreenedPlot[]): [number, number, number, number] {
  const box = bboxOf(plots.map((plot) => plot.geometry))
  if (!box) return [-180, -60, 180, 75]
  const [west, south, east, north] = box
  const pad = Math.max(0.002, (east - west) * 0.05, (north - south) * 0.05)
  return [west - pad, south - pad, east + pad, north + pad]
}

export function createScreenMap(
  container: HTMLElement,
  plots: ScreenedPlot[],
  initialId: string | null,
  onSelect: (id: string) => void,
  /** Open on the initial plot rather than on every plot, as a shared link does. */
  openOnInitial = false,
): ScreenMap {
  let selectedId: string | null = initialId
  const initial = openOnInitial ? plots.find((p) => p.id === initialId) : undefined
  const bounds = initial ? screenBounds([initial]) : screenBounds(plots)
  const padding = initial ? 80 : 36
  const map = new MapLibreMap({
    container,
    style: baseStyle(),
    bounds,
    fitBoundsOptions: { padding, maxZoom: 15 },
    attributionControl: { compact: true },
  })
  map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-right')
  map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
  let fitted = false
  // Set once update() has moved the map to a selection, so the first real
  // size fits that plot rather than undoing the move with the opening view.
  let movedTo: string | null = null
  new ResizeObserver(() => {
    map.resize()
    if (!fitted && container.clientHeight > 0 && container.clientWidth > 0) {
      const moved = movedTo === null ? undefined : plots.find((p) => p.id === movedTo)
      if (moved) map.fitBounds(screenBounds([moved]), { padding: 80, maxZoom: 15, animate: false })
      else map.fitBounds(bounds, { padding, maxZoom: 15, animate: false })
      fitted = true
    }
  }).observe(container)

  map.on('load', () => {
    map.addSource('plots', { type: 'geojson', data: plotFeatures(plots, selectedId) })
    const polygons = [
      'in',
      ['geometry-type'],
      ['literal', ['Polygon', 'MultiPolygon']],
    ] as maplibregl.FilterSpecification
    map.addLayer({
      id: 'plot-fill',
      type: 'fill',
      source: 'plots',
      filter: polygons,
      paint: { 'fill-color': ['get', 'color'], 'fill-opacity': 0.28 },
    })
    map.addLayer({
      id: 'plot-line',
      type: 'line',
      source: 'plots',
      filter: polygons,
      paint: {
        'line-color': ['get', 'color'],
        'line-width': ['case', ['get', 'selected'], 3, 1.4],
      },
    })
    map.addLayer({
      id: 'plot-point',
      type: 'circle',
      source: 'plots',
      filter: [
        'in',
        ['geometry-type'],
        ['literal', ['Point', 'MultiPoint']],
      ] as maplibregl.FilterSpecification,
      paint: {
        'circle-color': ['get', 'color'],
        'circle-radius': ['case', ['get', 'selected'], 8, 5],
        'circle-stroke-color': '#0a0f0c',
        'circle-stroke-width': 1.5,
      },
    })
    for (const layer of ['plot-fill', 'plot-point']) {
      map.on('click', layer, (event) => {
        const id = event.features?.[0]?.properties?.id
        if (typeof id === 'string') onSelect(id)
      })
      map.on('mouseenter', layer, () => {
        map.getCanvas().style.cursor = 'pointer'
      })
      map.on('mouseleave', layer, () => {
        map.getCanvas().style.cursor = ''
      })
    }
  })

  return {
    update(id) {
      const changed = id !== selectedId
      selectedId = id
      const source = map.getSource('plots') as GeoJSONSource | undefined
      source?.setData(plotFeatures(plots, selectedId))
      // Move the map only when the selection moves, so a filter click keeps the view.
      const plot = plots.find((p) => p.id === id)
      if (changed && plot) {
        map.fitBounds(screenBounds([plot]), { padding: 80, maxZoom: 15 })
        movedTo = plot.id
      } else if (!plot) {
        movedTo = null
      }
    },
    resize() {
      map.resize()
    },
  }
}
