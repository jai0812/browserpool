"""Cut a span of days out of a trace, with the platform events that fall inside it."""

from dataclasses import replace
from datetime import timedelta

import numpy as np

from browserpool.config import (
    US,
    HostFault,
    Incident,
    Scenario,
    SimulatorConfig,
    Telemetry,
    TelemetryGap,
    to_us,
)
from browserpool.controller.calendar import DemandHistory
from browserpool.schemas import Trace
from browserpool.traces.observe import bin_arrivals
from browserpool.traces.validate import validate

DAY_S = 86_400


def cut_trace(trace: Trace, first_day: float, last_day: float) -> Trace:
    """Return requests from [first_day, last_day), with time restarting at zero."""
    begin, end = to_us(first_day * DAY_S), to_us(last_day * DAY_S)
    if not 0 <= begin < end <= trace.horizon_us:
        raise ValueError(f"days {first_day} to {last_day} are not inside the trace")
    rows = slice(*np.searchsorted(trace.arrival_us, [begin, end]))
    part = replace(
        trace,
        start=trace.start + timedelta(microseconds=begin),
        horizon_us=end - begin,
        arrival_us=trace.arrival_us[rows] - begin,
        dwell_us=trace.dwell_us[rows],
        deadline_us=trace.deadline_us[rows],
        cancel_us=trace.cancel_us[rows],
        timeout_us=trace.timeout_us[rows],
        profile=trace.profile[rows],
        tenant=trace.tenant[rows],
    )
    validate(part)
    return part


def cut_platform(scenario: Scenario, first_day: float, last_day: float) -> SimulatorConfig:
    """Shift incidents and host faults to match `cut_trace`, dropping those outside."""
    begin, end = first_day * DAY_S, last_day * DAY_S
    config = scenario.simulator
    return config.model_copy(
        update={
            "incidents": tuple(
                Incident(
                    start_s=max(i.start_s, begin) - begin,
                    end_s=min(i.end_s, end) - begin,
                    boot_time_factor=i.boot_time_factor,
                    boot_failure_probability=i.boot_failure_probability,
                )
                for i in config.incidents
                if i.start_s < end and i.end_s > begin
            ),
            "host_faults": tuple(
                HostFault(
                    at_s=max(f.at_s, begin) - begin,
                    host=f.host,
                    down_s=f.at_s + f.down_s - max(f.at_s, begin),
                )
                for f in config.host_faults
                if f.at_s < end and f.at_s + f.down_s > begin
            ),
        }
    )


def cut_telemetry(telemetry: Telemetry, first_day: float, last_day: float) -> Telemetry:
    begin, end = first_day * DAY_S, last_day * DAY_S
    return Telemetry(
        delay_s=telemetry.delay_s,
        gaps=tuple(
            TelemetryGap(start_s=max(g.start_s, begin) - begin, end_s=min(g.end_s, end) - begin)
            for g in telemetry.gaps
            if g.start_s < end and g.end_s > begin
        ),
    )


def training_history(
    trace: Trace, scenario: Scenario, train_days: tuple[float, float], replay_day: float
) -> DemandHistory:
    """Observed demand from the training days, including any telemetry gaps."""
    if train_days[1] > replay_day:
        raise ValueError("training days must end before the replay starts")
    part = cut_trace(trace, *train_days)
    telemetry = cut_telemetry(scenario.telemetry, *train_days)
    bin_us = to_us(scenario.simulator.decision_interval_s)
    counts = {}
    observed = np.zeros(0, dtype=np.bool_)
    for code, name in enumerate(part.profiles):
        bins = bin_arrivals(
            part.arrival_us[part.profile == code], part.horizon_us, bin_us, telemetry
        )
        counts[name], observed = bins.counts, bins.observed
    return DemandHistory(
        start=part.start,
        replay_start=trace.start + timedelta(microseconds=round(replay_day * DAY_S * US)),
        timezone=scenario.trace.arrivals.timezone,
        bin_us=bin_us,
        counts=counts,
        observed=observed,
    )
