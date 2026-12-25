"""T01-T08, plus storage and the statistics of generated demand."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from builders import Request, make_trace
from pydantic import ValidationError

from browserpool.config import Scenario, Telemetry, TelemetryGap, load_scenario
from browserpool.schemas import NEVER
from browserpool.traces.generate import generate, local_clock
from browserpool.traces.observe import bin_arrivals
from browserpool.traces.store import checksum, load, save
from browserpool.traces.validate import InvalidTraceError, validate

SCENARIOS = sorted((Path(__file__).parents[2] / "configs" / "scenarios").glob("*.yaml"))


def scenario(**arrivals: object) -> Scenario:
    return Scenario.model_validate(
        {
            "scenario_id": "test",
            "description": "test",
            "trace": {"horizon_days": 1, "arrivals": {"base_rate_per_s": 0.1, **arrivals}},
        }
    )


def test_t01_same_seed_gives_identical_content(tmp_path: Path) -> None:
    first, second = generate(scenario(), 11), generate(scenario(), 11)
    assert checksum(first) == checksum(second)
    save(first, scenario(), tmp_path / "a")
    save(second, scenario(), tmp_path / "b")
    names = ["test-11.json", "test-11.parquet"]
    assert [(tmp_path / "a" / n).read_bytes() for n in names] == [
        (tmp_path / "b" / n).read_bytes() for n in names
    ]


def test_t02_different_seed_changes_the_trace() -> None:
    assert checksum(generate(scenario(), 11)) != checksum(generate(scenario(), 12))


def test_t03_local_hours_follow_daylight_saving_while_times_stay_utc() -> None:
    # New York moves from UTC-5 to UTC-4 at 07:00 UTC on Sunday 8 March 2026.
    start = datetime(2026, 3, 8, 6, 0, tzinfo=UTC)
    hour, weekday = local_clock(start, "America/New_York", np.array([0.0, 3599.0, 3600.0]))
    assert hour.tolist() == pytest.approx([1.0, 1 + 3599 / 3600, 3.0])
    assert weekday.tolist() == [6, 6, 6]

    local_start = start.astimezone(timezone(timedelta(hours=-5)))
    with pytest.raises(InvalidTraceError, match="UTC"):
        validate(replace(make_trace([Request(1)]), start=local_start))


def test_t04_duplicate_request_ids_are_rejected(tmp_path: Path) -> None:
    path = save(generate(scenario(), 1), scenario(), tmp_path)
    table = pq.read_table(path)
    ids = table["request_id"].to_numpy().copy()
    ids[1] = ids[0]
    pq.write_table(table.set_column(0, "request_id", pa.array(ids)), path)
    with pytest.raises(InvalidTraceError, match="unique"):
        load(path)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"at_s": -1.0}, "arrivals must fall"),
        ({"at_s": 1000.0}, "arrivals must fall"),
        ({"dwell_s": -1.0}, "dwell"),
        ({"deadline_s": -1.0}, "deadline"),
        ({"timeout_s": 0.0}, "timeout"),
        ({"cancel_s": 0.0}, "cancellation"),
    ],
)
def test_t05_impossible_times_are_rejected(change: dict[str, Any], message: str) -> None:
    with pytest.raises(InvalidTraceError, match=message):
        validate(make_trace([Request(**{"at_s": 1.0, **change})]))


def test_t05_unsorted_arrivals_are_rejected() -> None:
    with pytest.raises(InvalidTraceError, match="sorted"):
        validate(make_trace([Request(2), Request(1)]))


def test_t06_unknown_profiles_are_rejected() -> None:
    trace = make_trace([Request(1)])
    with pytest.raises(InvalidTraceError, match="profile"):
        validate(replace(trace, profile=np.array([3], dtype=np.int8)))
    with pytest.raises(ValidationError, match="lacks"):
        Scenario.model_validate(
            {
                "scenario_id": "x",
                "description": "x",
                "trace": {"arrivals": {"base_rate_per_s": 1}, "profile_shares": {"gpu": 1}},
            }
        )


def test_t07_no_arrivals_is_a_valid_trace(tmp_path: Path) -> None:
    empty = generate(scenario(base_rate_per_s=0), 1)
    assert len(empty) == 0
    assert len(load(save(empty, scenario(base_rate_per_s=0), tmp_path))) == 0


def test_t08_missing_bins_differ_from_zero_demand() -> None:
    trace = make_trace([Request(0), Request(9.999999), Request(10), Request(35)], horizon_s=50)
    telemetry = Telemetry(delay_s=5, gaps=(TelemetryGap(start_s=32, end_s=40),))
    bins = bin_arrivals(trace.arrival_us, trace.horizon_us, 10_000_000, telemetry)
    assert bins.counts.tolist() == [2, 1, 0, 0, 0]
    assert bins.observed.tolist() == [True, True, True, False, True]
    assert (bins.available_at_us / 1e6).tolist() == [15, 25, 35, 45, 55]


def test_saved_trace_survives_a_round_trip_and_is_never_replaced(tmp_path: Path) -> None:
    trace = generate(scenario(), 5)
    path = save(trace, scenario(), tmp_path)
    assert checksum(load(path)) == checksum(trace)
    assert save(trace, scenario(), tmp_path) == path
    other = scenario(base_rate_per_s=0.2)
    with pytest.raises(FileExistsError):
        save(generate(other, 5), other, tmp_path)


def test_altered_trace_fails_its_checksum(tmp_path: Path) -> None:
    path = save(generate(scenario(), 5), scenario(), tmp_path)
    table = pq.read_table(path)
    dwell = table["dwell_us"].to_numpy().copy()
    dwell[0] += 1
    index = table.column_names.index("dwell_us")
    pq.write_table(table.set_column(index, "dwell_us", pa.array(dwell)), path)
    with pytest.raises(InvalidTraceError, match="checksum"):
        load(path)


def test_unsupported_schema_version_is_rejected(tmp_path: Path) -> None:
    path = save(generate(scenario(), 5), scenario(), tmp_path)
    manifest_path = path.with_suffix(".json")
    manifest = json.loads(manifest_path.read_text())
    manifest_path.write_text(json.dumps({**manifest, "schema_version": 99}))
    with pytest.raises(InvalidTraceError, match="version"):
        load(path)


def test_traces_are_read_only() -> None:
    with pytest.raises(ValueError, match="read-only"):
        generate(scenario(), 1).arrival_us[0] = 0


def test_changing_dwell_leaves_arrivals_alone() -> None:
    base = scenario()
    longer = base.model_copy(
        update={
            "trace": base.trace.model_copy(
                update={"dwell": base.trace.dwell.model_copy(update={"long_share": 0.9})}
            )
        }
    )
    first, second = generate(base, 3), generate(longer, 3)
    assert np.array_equal(first.arrival_us, second.arrival_us)
    assert np.array_equal(first.cancel_us, second.cancel_us)
    assert not np.array_equal(first.dwell_us, second.dwell_us)


def test_poisson_and_overdispersed_counts_have_the_right_variance() -> None:
    def dispersion(**arrivals: object) -> float:
        trace = generate(scenario(base_rate_per_s=1, **arrivals), 7)
        counts = np.bincount(trace.arrival_us // 60_000_000, minlength=1440)
        return float(counts.var() / counts.mean())

    # Variance / mean is 1 for Poisson, and 1 + mean / shape with a gamma-distributed rate.
    # The standard error over 1,440 minutes is about 4% of the value (more for the gamma case).
    assert dispersion() == pytest.approx(1, abs=0.15)
    assert dispersion(overdispersion_shape=4) == pytest.approx(16, rel=0.25)


def test_seasonality_peaks_at_the_local_hour() -> None:
    seasonal = scenario(base_rate_per_s=1, daily_amplitude=0.8, peak_hour=14)
    trace = generate(seasonal, 2)
    hour, _ = local_clock(trace.start, "America/New_York", trace.arrival_us / 1e6)
    counts = np.bincount(hour.astype(int), minlength=24)
    assert counts[13:15].sum() > 5 * counts[1:3].sum()


def test_batches_and_quiet_hours_land_at_local_times() -> None:
    batch = {"hour": 9, "size": 50, "spread_s": 10, "weekdays": [0]}
    trace = generate(scenario(base_rate_per_s=0, batches=[batch]), 1)
    nine_local = 14 * 3600 * 1_000_000  # 09:00 in New York is 14:00 UTC in February.
    assert len(trace) == 50
    assert np.all((trace.arrival_us >= nine_local) & (trace.arrival_us < nine_local + 10**7))

    quiet = generate(scenario(base_rate_per_s=1, quiet_hours={"start_hour": 0, "end_hour": 6}), 1)
    hour, _ = local_clock(quiet.start, "America/New_York", quiet.arrival_us / 1e6)
    assert hour.min() >= 6


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
def test_every_scenario_file_generates_a_valid_trace(path: Path) -> None:
    config = load_scenario(path)
    assert config.scenario_id == path.stem
    short = config.model_copy(
        update={"trace": config.trace.model_copy(update={"horizon_days": 2.0})}
    )
    trace = generate(short, 11)
    assert len(trace) > 1000
    assert 0 < np.mean(trace.cancel_us != NEVER) < 0.05


def test_fourteen_scenarios_are_defined() -> None:
    assert [p.stem[:3] for p in SCENARIOS] == [f"w{i:02d}" for i in range(1, 15)]
