"""Comparator and append-only registry logic for evidence-bundle cohorts."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from . import __version__
from .contracts import (
    INGEST_RESULT_SCHEMA_FAMILY,
    MEASURES,
    REGISTRY_SCHEMA_FAMILY,
    REGISTRY_SCHEMA_VERSION,
    REQUIRED_BUNDLE_FIELDS,
    REQUIRED_METADATA_PATHS,
    TOOLKIT_NAME,
)


class RegistryError(RuntimeError):
    """Raised when a bundle or registry operation is invalid."""


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: str | Path) -> dict[str, object]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: str | Path, payload: dict[str, object] | list[object]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def append_jsonl(path: str | Path, payload: dict[str, object]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload))
        handle.write("\n")


def _get_path(payload: dict[str, object], path: tuple[str, ...]) -> object:
    current: object = payload
    for segment in path:
        if not isinstance(current, dict):
            return None
        current = current.get(segment)
    return current


def _cohort_family_key(bundle: dict[str, object]) -> str:
    parts = [
        str(_get_path(bundle, ("metadata_snapshot", "validator_manifest", "network"))),
        str(_get_path(bundle, ("metadata_snapshot", "validator_manifest", "client", "name"))),
        str(_get_path(bundle, ("metadata_snapshot", "collector_version", "collector_name"))),
        str(_get_path(bundle, ("metadata_snapshot", "collector_version", "collection_method"))),
        str(_get_path(bundle, ("metadata_snapshot", "sample_window", "strategy"))),
    ]
    return "|".join(parts)


def _stable_cohort_id(cohort_family_key: str) -> str:
    digest = hashlib.sha256(cohort_family_key.encode("utf-8")).hexdigest()[:12]
    return f"cohort-{digest}"


def _measure_value(bundle: dict[str, object], metric_name: str, summary_field: str) -> float:
    value = _get_path(bundle, ("normalized_summary", "metrics", metric_name, summary_field))
    if value is None:
        raise RegistryError(f"Bundle {bundle.get('bundle_id')} is missing normalized metric {metric_name}.{summary_field}")
    return float(value)


def _percentile(sorted_values: list[float], value: float, better_direction: str) -> float:
    if len(sorted_values) == 1:
        return 100.0
    if better_direction == "higher":
        count = sum(candidate <= value for candidate in sorted_values)
    else:
        count = sum(candidate >= value for candidate in sorted_values)
    return round(((count - 1) / (len(sorted_values) - 1)) * 100.0, 2)


def _ranking_rows(bundle_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    eligible_rows = [row for row in bundle_rows if row["verdict"] in {"comparable", "weakly_comparable"}]
    for row in eligible_rows:
        row["measures"] = {}

    for measure in MEASURES:
        values = [_measure_value(row["bundle"], measure["metric_name"], measure["summary_field"]) for row in eligible_rows]
        cohort_median = median(values)
        best_value = max(values) if measure["better_direction"] == "higher" else min(values)
        sorted_values = sorted(values)
        for row in eligible_rows:
            value = _measure_value(row["bundle"], measure["metric_name"], measure["summary_field"])
            row["measures"][measure["measure_id"]] = {
                "value": value,
                "percentile_rank": _percentile(sorted_values, value, measure["better_direction"]),
                "delta_from_cohort_median": round(value - cohort_median, 6),
                "delta_from_best": round(value - best_value, 6),
                "better_direction": measure["better_direction"],
                "unit": measure["unit"],
            }

    for row in eligible_rows:
        percentiles = [entry["percentile_rank"] for entry in row["measures"].values()]
        row["overall_percentile_rank"] = round(sum(percentiles) / len(percentiles), 2) if percentiles else None

    eligible_rows.sort(key=lambda row: (-(row["overall_percentile_rank"] or 0.0), row["bundle_id"]))
    for rank, row in enumerate(eligible_rows, start=1):
        row["cohort_rank"] = rank

    excluded_rows = [row for row in bundle_rows if row["verdict"] == "non_comparable"]
    for row in excluded_rows:
        row["measures"] = {}
        row["overall_percentile_rank"] = None
        row["cohort_rank"] = None

    return eligible_rows + excluded_rows


def _evaluate_bundle_against_anchor(bundle: dict[str, object], anchor: dict[str, object]) -> tuple[str, list[str]]:
    reasons: list[str] = []

    checks = (
        (("metadata_snapshot", "validator_manifest", "network"), "NETWORK_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "validator_manifest", "client", "name"), "CLIENT_NAME_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "collector_version", "collector_name"), "COLLECTOR_NAME_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "collector_version", "collection_method"), "COLLECTION_METHOD_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "sample_window", "strategy"), "SAMPLE_WINDOW_STRATEGY_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "validator_manifest", "host", "environment_fingerprint"), "ENVIRONMENT_FINGERPRINT_MISMATCH", "non_comparable"),
        (("metadata_snapshot", "validator_manifest", "client", "version"), "CLIENT_VERSION_MISMATCH", "weakly_comparable"),
        (("metadata_snapshot", "collector_version", "collector_version"), "COLLECTOR_VERSION_MISMATCH", "weakly_comparable"),
        (("metadata_snapshot", "sample_window", "sample_count"), "SAMPLE_COUNT_MISMATCH", "weakly_comparable"),
    )
    severity = "comparable"
    for path, code, level in checks:
        if _get_path(bundle, path) != _get_path(anchor, path):
            reasons.append(code)
            if level == "non_comparable":
                severity = "non_comparable"
            elif severity != "non_comparable":
                severity = "weakly_comparable"
    return severity, reasons


def _validate_bundle(bundle: dict[str, object]) -> list[str]:
    missing = []
    for field_name in REQUIRED_BUNDLE_FIELDS:
        if bundle.get(field_name) in (None, "", []):
            missing.append(f"MISSING_REQUIRED_FIELD:{field_name}")
    for path in REQUIRED_METADATA_PATHS:
        if _get_path(bundle, path) in (None, "", []):
            missing.append("MISSING_REQUIRED_FIELD:" + ".".join(path))
    observational_only = _get_path(bundle, ("provenance", "observational_only"))
    mutation_actions = _get_path(bundle, ("provenance", "mutation_actions_performed"))
    if observational_only is not True or mutation_actions not in ([], None):
        missing.append("NON_OBSERVATIONAL_BUNDLE")
    return missing


def _load_bundle_from_path(path: str | Path) -> dict[str, object]:
    candidate = Path(path)
    manifest_path = candidate / "bundle_manifest.json" if candidate.is_dir() else candidate
    bundle = read_json(manifest_path)
    bundle["_source_path"] = str(manifest_path)
    return bundle


def load_registry(registry_dir: str | Path) -> dict[str, object]:
    root = Path(registry_dir)
    state_path = root / "registry_state.json"
    if state_path.exists():
        return read_json(state_path)
    return {
        "schema_family": REGISTRY_SCHEMA_FAMILY,
        "schema_version": REGISTRY_SCHEMA_VERSION,
        "created_at": iso_now(),
        "toolkit_name": TOOLKIT_NAME,
        "toolkit_version": __version__,
        "bundle_store": {},
        "ingest_history": [],
        "snapshot_count": 0,
    }


def _bundle_descriptor(bundle: dict[str, object]) -> dict[str, object]:
    metadata = bundle["metadata_snapshot"]
    validator_manifest = metadata["validator_manifest"]
    collector_version = metadata["collector_version"]
    sample_window = metadata["sample_window"]
    return {
        "bundle_id": bundle["bundle_id"],
        "validator_id": validator_manifest["validator_id"],
        "source_path": bundle["_source_path"],
        "network": validator_manifest["network"],
        "client_name": validator_manifest["client"]["name"],
        "client_version": validator_manifest["client"]["version"],
        "environment_fingerprint": validator_manifest["host"]["environment_fingerprint"],
        "collector_name": collector_version["collector_name"],
        "collector_version": collector_version["collector_version"],
        "collection_method": collector_version["collection_method"],
        "sample_strategy": sample_window["strategy"],
        "sample_count": sample_window["sample_count"],
    }


def build_snapshot(state: dict[str, object], ingest_label: str) -> dict[str, object]:
    bundles = list(state["bundle_store"].values())
    cohorts: dict[str, list[dict[str, object]]] = {}
    for bundle in bundles:
        cohort_family_key = _cohort_family_key(bundle)
        cohorts.setdefault(cohort_family_key, []).append(bundle)

    snapshot_cohorts = []
    excluded = []
    for cohort_family_key, cohort_bundles in sorted(cohorts.items()):
        cohort_id = _stable_cohort_id(cohort_family_key)
        cohort_bundles = sorted(cohort_bundles, key=lambda item: item["bundle_id"])
        anchor = cohort_bundles[0]
        rows = []
        for bundle in cohort_bundles:
            validation_issues = _validate_bundle(bundle)
            if validation_issues:
                verdict = "non_comparable"
                reason_codes = validation_issues
            else:
                verdict, reason_codes = _evaluate_bundle_against_anchor(bundle, anchor)
            row = {
                "bundle_id": bundle["bundle_id"],
                "validator_id": _get_path(bundle, ("metadata_snapshot", "validator_manifest", "validator_id")),
                "cohort_id": cohort_id,
                "verdict": verdict,
                "reason_codes": reason_codes,
                "bundle": bundle,
                "metadata": _bundle_descriptor(bundle),
            }
            rows.append(row)
            if verdict == "non_comparable":
                excluded.append(
                    {
                        "bundle_id": bundle["bundle_id"],
                        "validator_id": row["validator_id"],
                        "cohort_id": cohort_id,
                        "reason_codes": reason_codes,
                    }
                )

        ranked_rows = _ranking_rows(rows)
        membership = []
        for row in ranked_rows:
            membership.append(
                {
                    "bundle_id": row["bundle_id"],
                    "validator_id": row["validator_id"],
                    "verdict": row["verdict"],
                    "reason_codes": row["reason_codes"],
                    "cohort_rank": row["cohort_rank"],
                    "overall_percentile_rank": row["overall_percentile_rank"],
                    "measures": row["measures"],
                    "metadata": row["metadata"],
                }
            )

        snapshot_cohorts.append(
            {
                "cohort_id": cohort_id,
                "cohort_family_key": cohort_family_key,
                "anchor_bundle_id": anchor["bundle_id"],
                "bundle_count": len(rows),
                "ranked_bundle_count": sum(row["verdict"] in {"comparable", "weakly_comparable"} for row in rows),
                "membership": membership,
            }
        )

    return {
        "schema_family": INGEST_RESULT_SCHEMA_FAMILY,
        "schema_version": REGISTRY_SCHEMA_VERSION,
        "generated_at": iso_now(),
        "ingest_label": ingest_label,
        "registry_bundle_count": len(bundles),
        "measures": list(MEASURES),
        "cohorts": snapshot_cohorts,
        "excluded_bundles": excluded,
    }


def ingest_bundles(registry_dir: str | Path, bundle_paths: list[str], ingest_label: str | None = None) -> dict[str, object]:
    root = Path(registry_dir)
    state = load_registry(root)
    label = ingest_label or f"ingest-{len(state['ingest_history']) + 1}"

    ingested = []
    for bundle_path in bundle_paths:
        bundle = _load_bundle_from_path(bundle_path)
        state["bundle_store"][bundle["bundle_id"]] = bundle
        ingested.append({"bundle_id": bundle["bundle_id"], "source_path": bundle["_source_path"]})

    snapshot = build_snapshot(state, label)
    state["snapshot_count"] = int(state.get("snapshot_count", 0)) + 1
    state["ingest_history"].append(
        {
            "ingest_label": label,
            "ingested_at": snapshot["generated_at"],
            "bundle_count_after_ingest": snapshot["registry_bundle_count"],
            "ingested_bundles": ingested,
        }
    )
    state["latest_snapshot"] = snapshot

    write_json(root / "registry_state.json", state)
    write_json(root / "latest_snapshot.json", snapshot)
    append_jsonl(root / "registry_snapshots.jsonl", snapshot)
    return snapshot
