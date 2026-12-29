# Data dictionary

Generated from `sieve.core.schema`. Do not edit by hand.

## `sites.parquet`

- Unit of observation: sampling site
- Primary key: `site_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `site_id` | string | yes | no | n/a | Canonical site identifier |
| `region` | string | no | yes | n/a | n/a |
| `country` | string | no | yes | n/a | n/a |
| `habitat` | category | yes | yes | `settlement`, `agricultural`, `greenspace`, `industrial`, `wild`, `unknown` | Settlement / wild / unknown; unknown is excluded from the contrast |
| `habitat_raw` | string | no | yes | n/a | Verbatim source value |
| `latitude` | float | no | yes | n/a | n/a |
| `longitude` | float | no | yes | n/a | n/a |
| `geo_resolution` | string | no | yes | n/a | Stated precision of the coordinates |

## `hosts.parquet`

- Unit of observation: animal or documented pool
- Primary key: `host_id`
- Foreign keys: `site_id` → `sites.site_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `host_id` | string | yes | no | n/a | n/a |
| `site_id` | string | yes | yes | n/a | n/a |
| `host_species` | string | yes | yes | n/a | Verbatim species, or 'mixed' / 'unknown' |
| `host_species_resolved` | string | yes | yes | n/a | Harmonized species name used for modelling |
| `host_genus` | string | no | yes | n/a | n/a |
| `host_family` | string | no | yes | n/a | n/a |
| `pool_status` | category | yes | yes | `individual`, `pool`, `unknown` | n/a |
| `pool_size` | float | no | yes | n/a | Number of animals; NaN when undocumented |
| `mixed_species_pool` | bool | no | yes | n/a | True when the pool spans more than one species |
| `collection_date` | string | no | yes | n/a | n/a |

## `libraries.parquet`

- Unit of observation: sequencing library
- Primary key: `library_id`
- Foreign keys: `host_id` → `hosts.host_id`, `site_id` → `sites.site_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `library_id` | string | yes | no | n/a | n/a |
| `host_id` | string | yes | yes | n/a | n/a |
| `site_id` | string | yes | yes | n/a | n/a |
| `tissue` | string | yes | yes | n/a | n/a |
| `tissue_group` | string | yes | yes | n/a | Controlled tissue grouping |
| `read_depth` | float | yes | yes | n/a | Total reads reported by the source |
| `effective_depth` | float | yes | yes | n/a | Depth denominator used in the model; see viral_filters.yaml |
| `effective_depth_definition` | string | yes | yes | n/a | n/a |
| `sequencing_batch` | string | no | yes | n/a | n/a |
| `sra_run` | string | no | yes | n/a | n/a |
| `bioproject` | string | no | yes | n/a | n/a |
| `collection_date` | string | no | yes | n/a | n/a |
| `collection_time_numeric` | float | no | yes | n/a | Decimal years since the first collection date |
| `screened_panel` | string | no | yes | n/a | Identifier of the reference panel this library was screened against |
| `is_negative_control` | bool | no | yes | n/a | n/a |

## `viruses.parquet`

- Unit of observation: viral lineage
- Primary key: `virus_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `virus_id` | string | yes | no | n/a | n/a |
| `virus_family` | string | yes | yes | n/a | n/a |
| `virus_name` | string | no | yes | n/a | n/a |
| `classification_evidence` | string | no | yes | n/a | n/a |
| `representative_accession` | string | no | yes | n/a | n/a |
| `mammal_associated` | bool | no | yes | n/a | n/a |
| `eligible` | bool | no | yes | n/a | Passes viral_filters.yaml lineage eligibility |
| `eligibility_reason` | string | no | yes | n/a | n/a |

## `detections.parquet`

- Unit of observation: library x viral lineage
- Primary key: `library_id`, `virus_id`
- Foreign keys: `library_id` → `libraries.library_id`, `virus_id` → `viruses.virus_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `library_id` | string | yes | no | n/a | n/a |
| `virus_id` | string | yes | no | n/a | n/a |
| `detection` | category | yes | no | `positive`, `negative`, `unassessable` | positive / negative / unassessable, never silently zero |
| `y` | float | no | yes | n/a | 1.0, 0.0 or NaN mirroring `detection` |
| `mapped_reads` | float | no | yes | n/a | n/a |
| `coverage_breadth` | float | no | yes | n/a | n/a |
| `abundance` | float | no | yes | n/a | n/a |
| `evidence` | string | no | yes | n/a | published_table | read_mapping | not_screened |
| `flag` | string | no | yes | n/a | Contamination / index-hopping flags, semicolon separated |

## `ecology.parquet`

- Unit of observation: site
- Primary key: `site_id`
- Foreign keys: `site_id` → `sites.site_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `site_id` | string | yes | no | n/a | n/a |
| `forest_cover` | float | no | yes | n/a | n/a |
| `humidity` | float | no | yes | n/a | n/a |
| `temperature` | float | no | yes | n/a | n/a |
| `precipitation` | float | no | yes | n/a | n/a |
| `diet` | string | no | yes | n/a | n/a |

## `crosswalk.parquet`

- Unit of observation: identifier relationship
- Primary key: `entity`, `source_id`, `canonical_id`

| Column | Type | Required | Nullable | Allowed values | Description |
| --- | --- | --- | --- | --- | --- |
| `entity` | string | yes | no | n/a | n/a |
| `source_id` | string | yes | no | n/a | n/a |
| `canonical_id` | string | yes | no | n/a | n/a |
| `source_table` | string | no | yes | n/a | n/a |
| `source_column` | string | no | yes | n/a | n/a |
| `evidence` | string | no | yes | n/a | n/a |
| `produced_by` | string | no | yes | n/a | n/a |
