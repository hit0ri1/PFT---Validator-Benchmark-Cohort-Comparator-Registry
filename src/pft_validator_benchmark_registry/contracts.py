"""Static contract metadata for the cohort comparator registry."""

from __future__ import annotations

REGISTRY_SCHEMA_FAMILY = "pft.validator_benchmark_comparator_registry"
REGISTRY_SCHEMA_VERSION = "1.0"
INGEST_RESULT_SCHEMA_FAMILY = "pft.validator_benchmark_registry_snapshot"
TOOLKIT_NAME = "pft-validator-benchmark-cohort-comparator-registry"

REQUIRED_BUNDLE_FIELDS = (
    "schema_family",
    "schema_version",
    "bundle_id",
    "metadata_snapshot",
    "normalized_summary",
    "provenance",
)

REQUIRED_METADATA_PATHS = (
    ("metadata_snapshot", "validator_manifest", "validator_id"),
    ("metadata_snapshot", "validator_manifest", "network"),
    ("metadata_snapshot", "validator_manifest", "client", "name"),
    ("metadata_snapshot", "validator_manifest", "client", "version"),
    ("metadata_snapshot", "validator_manifest", "host", "environment_fingerprint"),
    ("metadata_snapshot", "validator_manifest", "config_fingerprint"),
    ("metadata_snapshot", "collector_version", "collector_name"),
    ("metadata_snapshot", "collector_version", "collector_version"),
    ("metadata_snapshot", "collector_version", "collection_method"),
    ("metadata_snapshot", "sample_window", "strategy"),
    ("metadata_snapshot", "sample_window", "sample_count"),
)

MEASURES = (
    {
        "measure_id": "ledger_age_seconds_mean",
        "metric_name": "ledger_age_seconds",
        "summary_field": "mean",
        "better_direction": "lower",
        "label": "Ledger age",
        "unit": "seconds",
    },
    {
        "measure_id": "consensus_converge_time_ms_mean",
        "metric_name": "consensus_converge_time_ms",
        "summary_field": "mean",
        "better_direction": "lower",
        "label": "Consensus converge time",
        "unit": "ms",
    },
    {
        "measure_id": "peer_count_mean",
        "metric_name": "peer_count",
        "summary_field": "mean",
        "better_direction": "higher",
        "label": "Peer count",
        "unit": "peers",
    },
    {
        "measure_id": "io_latency_ms_mean",
        "metric_name": "io_latency_ms",
        "summary_field": "mean",
        "better_direction": "lower",
        "label": "I/O latency",
        "unit": "ms",
    },
    {
        "measure_id": "load_factor_mean",
        "metric_name": "load_factor",
        "summary_field": "mean",
        "better_direction": "lower",
        "label": "Load factor",
        "unit": "ratio",
    },
)

NON_COMPARABLE_REASON_CODES = {
    "MISSING_REQUIRED_FIELD",
    "NON_OBSERVATIONAL_BUNDLE",
    "NETWORK_MISMATCH",
    "CLIENT_NAME_MISMATCH",
    "COLLECTOR_NAME_MISMATCH",
    "COLLECTION_METHOD_MISMATCH",
    "SAMPLE_WINDOW_STRATEGY_MISMATCH",
    "ENVIRONMENT_FINGERPRINT_MISMATCH",
}

WEAKLY_COMPARABLE_REASON_CODES = {
    "CLIENT_VERSION_MISMATCH",
    "COLLECTOR_VERSION_MISMATCH",
    "SAMPLE_COUNT_MISMATCH",
}
