# understory-labels

The open, labelled library of forest-damage events. It may be the longest-lasting thing this project makes. It is a public dataset, sorted by biome (forest type) and checked on the ground, of what "damage by people" and "natural coherence drop" look like in radar data. It is versioned apart from all the code, because open data outlives any pipeline.

- **Code** (schema models, checking tools): Apache 2.0
- **Data** (`data/`): [CC-BY 4.0](LICENSE)

## Structure

- `schema/disturbance-event.schema.json` — the versioned JSON Schema (the required format). Changes that break old files raise the schema version; each data release names the schema it follows.
- `data/events/` — event records as GeoJSON FeatureCollections, one file per source (e.g. `amazon-para-imazon.geojson`).
- `data/CHANGELOG.md` — every data release lists what was added or changed, and why.
- `src/understory_labels/` — pydantic models that copy the schema, loaders, and the `understory-labels-validate` command that CI (the automatic tests) runs on every data file.

## The event record

Every event has: a shape on the map, a date window (the exact day is rarely known), a class (`selective-logging`, `access-road`, `mining`, `clearing`, `controlled-experiment`, `other`), a status (`confirmed` / `rejected` / `candidate`), the biome, and where the evidence came from. `rejected` events matter as much as the rest: checked false alarms are exactly what a detector needs to learn from and what the benchmark needs to penalise.

## Contributing labels

Checking label quality is editorial work, not code review, and has its own standard: see [CONTRIBUTING.md](CONTRIBUTING.md).
