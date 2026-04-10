# PFT - Validator Benchmark Cohort Comparator Registry

Public Python toolkit for cross-validator comparison of already-produced benchmark evidence bundles. It ingests multiple `pft.validator_benchmark_evidence_bundle` manifests, assigns each bundle to a compatibility cohort, emits `comparable`, `weakly_comparable`, or `non_comparable` verdicts with explicit reason codes, computes cohort-relative percentile ranks and delta metrics for normalized performance measures, and appends registry snapshots over repeated ingests. The toolkit is strictly observational and off-node.

Install locally:

```bash
python -m pip install -e .
```

## Comparator Contract

Required bundle fields:

- `schema_family`, `schema_version`, `bundle_id`
- `provenance.observational_only`
- `provenance.mutation_actions_performed`
- `metadata_snapshot.validator_manifest.validator_id`
- `metadata_snapshot.validator_manifest.network`
- `metadata_snapshot.validator_manifest.client.name`
- `metadata_snapshot.validator_manifest.client.version`
- `metadata_snapshot.validator_manifest.host.environment_fingerprint`
- `metadata_snapshot.validator_manifest.config_fingerprint`
- `metadata_snapshot.collector_version.collector_name`
- `metadata_snapshot.collector_version.collector_version`
- `metadata_snapshot.collector_version.collection_method`
- `metadata_snapshot.sample_window.strategy`
- `metadata_snapshot.sample_window.sample_count`
- `normalized_summary.metrics`

Ranked normalized measures:

- `ledger_age_seconds_mean`
- `consensus_converge_time_ms_mean`
- `peer_count_mean`
- `io_latency_ms_mean`
- `load_factor_mean`

Verdict semantics:

- `comparable`: exact match to the cohort anchor across network, client name, environment fingerprint, collector name, collection method, collector version, sample strategy, and sample count
- `weakly_comparable`: same cohort family but with only soft mismatches such as client version, collector version, sample count, or config fingerprint
- `non_comparable`: excluded from ranking because of missing required fields, non-observational provenance, or hard mismatches such as environment, network, client name, collector name, collection method, or sample-window strategy

Key reason codes:

- hard exclusions: `NON_OBSERVATIONAL_BUNDLE`, `NETWORK_MISMATCH`, `CLIENT_NAME_MISMATCH`, `COLLECTOR_NAME_MISMATCH`, `COLLECTION_METHOD_MISMATCH`, `SAMPLE_WINDOW_STRATEGY_MISMATCH`, `ENVIRONMENT_FINGERPRINT_MISMATCH`
- weak comparisons: `CLIENT_VERSION_MISMATCH`, `COLLECTOR_VERSION_MISMATCH`, `SAMPLE_COUNT_MISMATCH`

## JSON Outputs

Each ingest appends one snapshot to `registry/registry_snapshots.jsonl` and refreshes:

- `registry/latest_snapshot.json`
- `registry/registry_state.json`

Snapshot shape:

- `schema_family`, `schema_version`, `generated_at`, `ingest_label`
- `registry_bundle_count`
- `measures`
- `cohorts[]`
- `excluded_bundles[]`

Each cohort entry includes:

- `cohort_id`
- `cohort_family_key`
- `anchor_bundle_id`
- `bundle_count`
- `ranked_bundle_count`
- `membership[]`

Each membership row includes:

- `bundle_id`, `validator_id`, `verdict`, `reason_codes`
- `cohort_rank`, `overall_percentile_rank`
- `measures` with raw value, percentile rank, `delta_from_cohort_median`, and `delta_from_best`
- `metadata` with the collector and environment fields used for cohorting

## CLI

Ingest one or more bundles:

```bash
python -m pft_validator_benchmark_registry.cli ingest registry fixtures/bundles/demo-alpha fixtures/bundles/demo-beta --ingest-label initial-pair
```

Show the latest snapshot:

```bash
python -m pft_validator_benchmark_registry.cli show-latest registry
```

Show full registry state:

```bash
python -m pft_validator_benchmark_registry.cli show-state registry
```

## Fixtures

Demo bundles in `fixtures/bundles/`:

- `demo-alpha`: strong comparable validator
- `demo-beta`: second comparable validator
- `demo-degraded`: degraded but still comparable validator
- `demo-mismatch`: environment and collector mismatch, excluded as non-comparable
- `live-observational-2026-04-10`: live observational bundle imported from the active validator capture on April 10, 2026

Saved sample outputs in `outputs/`:

- `ingest_initial_pair.json`
- `ingest_demo_expansion.json`
- `ingest_with_live.json`
- `latest_snapshot.json`
- `registry_snapshots.jsonl`

The sample outputs show cohort formation, percentile ranking, append-only snapshots, and explicit exclusion reasoning for the non-comparable mismatch case.

Live imported bundle details:

- source bundle id: `live-observational-2026-04-10`
- source endpoint captured upstream: `http://80.209.240.40:5005`
- source capture window: `2026-04-10T14:32:06+00:00` through `2026-04-10T14:32:12+00:00`
- imported here strictly as an off-node evidence-bundle input to the comparator
