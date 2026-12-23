/**
 * TypeScript mirrors of the Python-side data contracts.
 *
 * The source of truth is the JSON Schema in packages/understory-labels/schema/
 * and the report JSON + alert GeoJSON emitted by understory-detect
 * (scoring.BenchmarkReport, kill_criteria.KillCriteriaVerdict,
 * interface.Detection, cli.detections_to_geojson). These types must track
 * those schemas — when the schema versions bump, update here.
 *
 * Python speaks snake_case on the wire; everything below is camelCase and the
 * mapping happens in exactly one place (./data.ts). The one exception is
 * `AlertProperties`, which is the on-disk shape of the alert GeoJSON and so
 * keeps the pipeline's property names verbatim.
 */

import type { Geometry } from 'geojson'

export type ConfirmationStatus = 'confirmed' | 'rejected' | 'candidate'

export type DisturbanceClass =
  | 'selective-logging'
  | 'access-road'
  | 'mining'
  | 'clearing'
  | 'controlled-experiment'
  | 'other'

export type LocationPrecision = 'exact' | 'coarsened'

export interface DateWindow {
  start: string
  end: string
}

/** One labeled event from the understory-labels library. */
export interface DisturbanceEvent {
  id: string
  geometry: Geometry
  dateWindow: DateWindow
  eventClass: DisturbanceClass
  status: ConfirmationStatus
  biome: string
  evidenceSource: string
  areaHa?: number
  /** First appearance in GLAD/RADD/DETER, when known — drives lead-over-optical. */
  opticalAlertDate?: string
  notes?: string
  locationPrecision: LocationPrecision
}

/** Per-pair coherence sample. No detector emits these yet — see Detection. */
export interface CoherenceSample {
  /** Midpoint of the interferometric pair. */
  date: string
  coherence: number
}

/** One detection emitted by a detector run (understory_detect.interface.Detection). */
export interface Detection {
  id: string
  geometry: Geometry
  firstSeen: string
  lastSeen: string
  score: number
  persistencePasses: number
  areaHa?: number
  /**
   * Computed in understory_detect.events but dropped before Detection, so it is
   * absent from every current report. Read, never invented: the viewer omits
   * the inspector tile when the field is missing.
   */
  linearity?: number
  /**
   * Per-detection coherence series. No detector emits this yet; the inspector
   * shows an explicit placeholder rather than a synthesised curve.
   */
  coherenceSeries?: CoherenceSample[]
}

/** scoring.MatchingTolerances — the matching rules, recorded in every report. */
export interface MatchingTolerances {
  maxCentroidDistanceM: number
  temporalWindowDays: number
}

/** scoring.CalibrationBin, plus the bin key it was stored under. */
export interface CalibrationBin {
  bin: string
  meanScore: number
  confirmRate: number
  n: number
}

/** scoring.CalibrationReport. */
export interface CalibrationReport {
  bins: CalibrationBin[]
  expectedCalibrationError: number | null
}

/** One entry of scoring.BenchmarkReport.recall_by_area_ha. */
export interface RecallByAreaBin {
  bin: string
  recall: number
}

export type KillCriterionStatus = 'PASS' | 'FAIL' | 'INSUFFICIENT_DATA' | 'SYNTHETIC'

/** kill_criteria.Criterion. */
export interface KillCriterion {
  name: string
  threshold: string
  observed: string
  status: KillCriterionStatus
  note: string
  /** On synthetic data: the verdict the scaffolding would have given. */
  scaffoldStatus: KillCriterionStatus | null
}

/**
 * kill_criteria.KillCriteriaVerdict. `alive` is a Python @property and so is
 * not serialised — the viewer recomputes it under the same rule (nothing FAILs).
 */
export interface KillCriteriaVerdict {
  criteria: KillCriterion[]
  synthetic: boolean
  alive: boolean
}

/**
 * cli._provenance_block — the radiometric and geometric metadata without which
 * a coherence value cannot be interpreted (docs/PROVENANCE.md).
 *
 * Every field is nullable on purpose: a null paired with its `*_reason` means
 * "not measured", which is a different claim from "measured as zero". The
 * viewer must render the reason rather than a zero. Names stay snake_case
 * because the `run` block is written as raw JSON, like AlertProperties.
 */
export interface StackProvenance {
  looks_nominal: number | null
  looks_effective: number | null
  looks_effective_reason: string | null
  looks_effective_method?: string | null
  looks_effective_n_samples?: number | null
  dem_ids: string[]
  b_perp_gate_m: number | null
  pair_geometry: PairGeometry[]
  disqualified_pairs: DisqualifiedPair[]
  predicted_coherence: PredictedCoherenceBand[]
}

/** geometry.PairGeometry — ephemeris-derived, never a trusted summary field. */
export interface PairGeometry {
  granule_id: string
  source: string
  b_perp_near_m?: number
  b_perp_mid_m?: number
  b_perp_far_m?: number
  temporal_baseline_days?: number
  dem_id?: string | null
}

/** A pair excluded by an ingest gate, with the reason it was excluded. */
export interface DisqualifiedPair {
  granule_id: string
  reason: string
}

/** decorrelation.PredictedCoherence — the band a residual is normalised against. */
export interface PredictedCoherenceBand {
  granule_id: string
  gamma_pred: number
  gamma_pred_low: number
  gamma_pred_high: number
  geometric_term: number
  temporal_term: number
  class_ceiling: number
  land_cover_class: string
  priors_version: string
}

/**
 * cli.labels_in_scope's tally. The run scores only labels its area and dates
 * could match, so a label file may hold more labels than the report counts.
 */
export interface LabelScope {
  inFile: number
  outsideArea: number
  outsideDates: number
  inScope: number
  confirmedInScope: number
}

/** A machine-generated benchmark report (never hand-assembled). */
export interface BenchmarkReport {
  /** run.generated_at: when the run wrote the report. Null for older reports. */
  generatedAt: string | null
  /** run.report_schema_version. Null for reports written before it existed. */
  reportSchemaVersion: string | null
  /**
   * run.input_sha256.labels: the SHA-256 of the label file the run read. Null
   * for reports written before it existed.
   */
  labelsSha256: string | null
  /** run.labels_in_scope: how many labels the run kept and dropped. Null when absent. */
  labelsInScope: LabelScope | null
  benchmark: string
  detector: string
  detectorVersion: string
  labelsVersion: string
  methodologyVersion: string
  tolerances: MatchingTolerances
  nEvents: number
  nDetections: number
  truePositives: number
  falsePositives: number
  falseNegatives: number
  eventPrecision: number
  eventRecall: number
  f1: number
  medianDetectionLatencyDays: number | null
  medianLeadOverOpticalDays: number | null
  nEventsWithOpticalRecord: number
  /** Matched events with an optical date: the lead median's sample. Absent in older reports. */
  nLeadSamples: number | null
  recallByAreaHa: RecallByAreaBin[]
  calibration: CalibrationReport
  killCriteria: KillCriteriaVerdict
  detections: Detection[]
}

/**
 * Properties of one feature in `<benchmark>-alerts.geojson`, verbatim as
 * cli.detections_to_geojson writes them. The export button round-trips this
 * shape, so the names stay snake_case.
 */
export interface AlertProperties {
  id: string
  score: number
  first_seen: string
  last_seen: string
  persistence_passes: number
  area_ha: number | null
}

/** Top-level `properties` block of the alert FeatureCollection. */
export interface AlertCollectionProperties {
  benchmark: string
  detector: string
  methodology_version: string
}
