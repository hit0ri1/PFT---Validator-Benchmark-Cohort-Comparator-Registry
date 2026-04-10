"""CLI for cohorting validator benchmark evidence bundles."""

from __future__ import annotations

import argparse
import json

from .registry import ingest_bundles, load_registry, read_json


def _print_json(payload: dict[str, object]) -> None:
    print(json.dumps(payload, indent=2))


def command_ingest(args: argparse.Namespace) -> int:
    snapshot = ingest_bundles(args.registry_dir, args.bundle_paths, args.ingest_label)
    _print_json(snapshot)
    return 0


def command_show_latest(args: argparse.Namespace) -> int:
    payload = read_json(f"{args.registry_dir}/latest_snapshot.json")
    _print_json(payload)
    return 0


def command_show_state(args: argparse.Namespace) -> int:
    _print_json(load_registry(args.registry_dir))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pft-benchmark-registry")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Ingest evidence bundles and append a new registry snapshot.")
    ingest_parser.add_argument("registry_dir")
    ingest_parser.add_argument("bundle_paths", nargs="+")
    ingest_parser.add_argument("--ingest-label")
    ingest_parser.set_defaults(func=command_ingest)

    latest_parser = subparsers.add_parser("show-latest", help="Show the latest registry snapshot.")
    latest_parser.add_argument("registry_dir")
    latest_parser.set_defaults(func=command_show_latest)

    state_parser = subparsers.add_parser("show-state", help="Show the registry state file.")
    state_parser.add_argument("registry_dir")
    state_parser.set_defaults(func=command_show_state)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
