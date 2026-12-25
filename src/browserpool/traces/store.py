"""Save and load traces as Parquet with a JSON manifest.

The checksum covers the logical content, not the Parquet bytes, so it survives a change of
compression or library version. Saved traces are never overwritten with different content.
"""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from browserpool.config import Scenario
from browserpool.schemas import NEVER, Trace
from browserpool.traces.generate import GENERATOR_VERSION
from browserpool.traces.validate import InvalidTraceError, validate

SCHEMA_VERSION = 1
_TIMES = ("arrival_us", "dwell_us", "deadline_us", "cancel_us", "timeout_us")


def checksum(trace: Trace) -> str:
    """Hash everything that defines the demand."""
    digest = hashlib.sha256()
    header = [
        SCHEMA_VERSION,
        trace.scenario_id,
        trace.seed,
        trace.start.isoformat(),
        trace.horizon_us,
        trace.profiles,
        trace.tenants,
        len(trace),
    ]
    digest.update(json.dumps(header).encode())
    for name in _TIMES:
        digest.update(getattr(trace, name).astype("<i8").tobytes())
    digest.update(trace.profile.tobytes())
    digest.update(trace.tenant.tobytes())
    return digest.hexdigest()


def build_manifest(trace: Trace, scenario: Scenario) -> dict[str, Any]:
    """Describe a synthetic trace well enough to regenerate it."""
    arrivals_per_s = len(trace) / (trace.horizon_us / 1e6)
    dwell_s = trace.dwell_us / 1e6
    return {
        "schema_version": SCHEMA_VERSION,
        "generator_version": GENERATOR_VERSION,
        "provenance": "synthetic",
        "scenario_id": trace.scenario_id,
        "seed": trace.seed,
        "start": trace.start.isoformat(),
        "horizon_us": trace.horizon_us,
        "timezone": "UTC",
        "time_unit": "microsecond",
        "profiles": list(trace.profiles),
        "tenants": list(trace.tenants),
        "requests": len(trace),
        "checksum_sha256": checksum(trace),
        "realized": {
            "arrivals_per_s": arrivals_per_s,
            "dwell_mean_s": float(dwell_s.mean()) if len(trace) else None,
            "dwell_p95_s": float(np.quantile(dwell_s, 0.95)) if len(trace) else None,
            "cancel_share": float(np.mean(trace.cancel_us != NEVER)) if len(trace) else None,
        },
        "config": scenario.model_dump(mode="json"),
    }


def save(trace: Trace, scenario: Scenario, directory: Path) -> Path:
    """Write `<scenario>-<seed>.parquet` and its manifest; return the Parquet path."""
    path = directory / f"{trace.scenario_id}-{trace.seed}.parquet"
    manifest_path = path.with_suffix(".json")
    manifest = build_manifest(trace, scenario)
    if manifest_path.exists():
        if json.loads(manifest_path.read_text()) != manifest:
            raise FileExistsError(f"{path.name} already holds a different trace")
        return path

    size = len(trace)
    table = pa.table(
        {
            "request_id": pa.array(np.arange(size, dtype=np.int64)),
            "arrival_ts": pa.array(
                trace.arrival_us + round(trace.start.timestamp() * 1e6),
                type=pa.timestamp("us", tz="UTC"),
            ),
            "dwell_us": pa.array(trace.dwell_us),
            "deadline_us": pa.array(trace.deadline_us),
            "cancel_us": pa.array(trace.cancel_us, mask=trace.cancel_us == NEVER),
            "timeout_us": pa.array(trace.timeout_us),
            "profile": pa.DictionaryArray.from_arrays(trace.profile, list(trace.profiles)),
            "tenant": pa.DictionaryArray.from_arrays(trace.tenant, list(trace.tenants)),
        }
    )
    directory.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".parquet.partial")
    pq.write_table(table, partial, compression="zstd")
    os.replace(partial, path)
    # The manifest is written last, so its presence means that the trace is complete.
    partial = manifest_path.with_suffix(".json.partial")
    partial.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    os.replace(partial, manifest_path)
    return path


def load(path: Path) -> Trace:
    """Read a trace, then check its schema and checksum."""
    manifest = json.loads(path.with_suffix(".json").read_text())
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise InvalidTraceError(f"unsupported schema version {manifest['schema_version']}")
    table = pq.read_table(path)
    start = datetime.fromisoformat(manifest["start"])

    if table.num_rows != manifest["requests"]:
        raise InvalidTraceError("row count does not match the manifest")
    ids = table["request_id"].to_numpy()
    if len(np.unique(ids)) != len(ids):
        raise InvalidTraceError("request_id must be unique")

    def codes(name: str, labels: list[str]) -> np.ndarray[tuple[int], np.dtype[np.int8]]:
        lookup = {label: code for code, label in enumerate(labels)}
        column = table[name].to_pylist()
        unknown = set(column) - set(lookup)
        if unknown:
            raise InvalidTraceError(f"unknown {name}: {sorted(map(str, unknown))}")
        return np.array([lookup[value] for value in column], dtype=np.int8)

    trace = Trace(
        scenario_id=manifest["scenario_id"],
        seed=manifest["seed"],
        start=start,
        horizon_us=manifest["horizon_us"],
        profiles=tuple(manifest["profiles"]),
        tenants=tuple(manifest["tenants"]),
        arrival_us=table["arrival_ts"].cast(pa.int64()).to_numpy().copy()
        - round(start.timestamp() * 1e6),
        dwell_us=table["dwell_us"].to_numpy().copy(),
        deadline_us=table["deadline_us"].to_numpy().copy(),
        cancel_us=table["cancel_us"].fill_null(NEVER).to_numpy().copy(),
        timeout_us=table["timeout_us"].to_numpy().copy(),
        profile=codes("profile", manifest["profiles"]),
        tenant=codes("tenant", manifest["tenants"]),
    )
    validate(trace)
    if checksum(trace) != manifest["checksum_sha256"]:
        raise InvalidTraceError("checksum does not match the manifest")
    return trace
