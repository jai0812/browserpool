"""T19-T28: queue order, deadlines, cancellation and the emergency path."""

import numpy as np
from builders import (
    Request,
    dispositions,
    make_config,
    make_profile,
    make_trace,
    outcomes,
    ready_s,
    run,
    warm,
)

from browserpool.config import Constant
from browserpool.evaluation.metrics import summarize

CONNECT = Constant(value_s=2)


def test_t19_simultaneous_requests_are_served_in_id_order() -> None:
    result = run(make_trace([Request(0)] * 3), make_config(max_instances=1))
    assert ready_s(result) == [20, 110, 200]


def test_t20_a_browser_never_serves_another_profile() -> None:
    config = make_config(profiles={"standard": make_profile(), "heavy": make_profile(boot_s=50)})
    trace = make_trace([Request(100, profile="heavy")], profiles=("standard", "heavy"))
    result = run(trace, config, warm(1))
    assert result.warm_hit.tolist() == [0]
    assert ready_s(result) == [150]


def test_t21_ready_exactly_at_the_deadline_is_late() -> None:
    trace = make_trace([Request(0, deadline_s=20), Request(0, deadline_s=20.000001)])
    assert dispositions(run(trace)) == ["TIMEOUT", "READY"]


def test_t21_ready_exactly_at_one_second_meets_the_fast_target() -> None:
    config = make_config(dispatch=Constant(value_s=1))
    trace = make_trace([Request(100)])
    assert summarize(trace, run(trace, config, warm(1)), config).ready_within_1s == 1


def test_t22_cancellation_while_queued() -> None:
    result = run(make_trace([Request(0, cancel_s=5)]))
    assert dispositions(result) == ["CANCELED"]
    # The boot it triggered still finishes and stays idle until the horizon.
    assert result.total.state_us[0][1] == 980_000_000


def test_t23_cancellation_while_connecting_discards_the_browser() -> None:
    config = make_config(dispatch=CONNECT)
    trace = make_trace([Request(100, cancel_s=1), Request(103)])
    result = run(trace, config, warm(1))
    assert dispositions(result) == ["CANCELED", "READY"]
    assert result.instance.tolist() == [0, 1]
    assert result.warm_hit.tolist() == [1, 0]


def test_t23_cancellation_after_ready_ends_the_session() -> None:
    result = run(make_trace([Request(0, cancel_s=30)]))
    assert dispositions(result) == ["READY"]
    assert outcomes(result) == ["CANCELED"]
    assert result.ended_us.tolist() == [30_000_000]


def test_t24_timeout_during_boot_leaves_a_usable_browser() -> None:
    result = run(make_trace([Request(0, deadline_s=10), Request(25)]))
    assert dispositions(result) == ["TIMEOUT", "READY"]
    assert ready_s(result) == [None, 25]
    assert result.instance.tolist() == [-1, 0]


def test_t24_timeout_while_connecting_discards_the_browser() -> None:
    config = make_config(dispatch=CONNECT)
    result = run(make_trace([Request(100, deadline_s=1)]), config, warm(1))
    assert dispositions(result) == ["TIMEOUT"]
    assert result.total.state_us[0][2:] == (1_000_000, 10_000_000)


def test_t25_a_full_queue_rejects() -> None:
    result = run(make_trace([Request(0)] * 3), make_config(max_queue=2))
    assert dispositions(result) == ["READY", "READY", "REJECTED"]


def test_t25_a_zero_deadline_is_rejected_on_arrival() -> None:
    assert dispositions(run(make_trace([Request(0, deadline_s=0)]))) == ["REJECTED"]


def test_t26_simultaneous_arrivals_share_warm_browsers_in_order() -> None:
    result = run(make_trace([Request(100)] * 3), policy=warm(2))
    assert result.warm_hit.tolist() == [1, 1, 0]
    assert ready_s(result) == [100, 100, 120]


def test_t27_emergency_boots_are_capped() -> None:
    result = run(make_trace([Request(0)] * 5), make_config(max_emergency_boots=2))
    # Each finished boot frees a slot for the next one straight away.
    assert ready_s(result) == [20, 20, 40, 40, 60]
    assert result.emergency_launches == 5


def test_t27_boots_already_under_way_count_for_the_queue() -> None:
    result = run(make_trace([Request(5)]), policy=warm(1))
    assert result.emergency_launches == 0
    assert ready_s(result) == [20]


def test_t28_no_request_is_lost() -> None:
    requests = [
        Request(0),
        Request(1, deadline_s=5),
        Request(2, cancel_s=3),
        Request(3, deadline_s=0),
        Request(990, dwell_s=5000),
        Request(995, deadline_s=900),
    ]
    config = make_config(max_instances=1, drain_s=100)
    trace = make_trace(requests)
    result = run(trace, config)
    assert dispositions(result) == ["READY", "TIMEOUT", "CANCELED", "REJECTED", "READY", "CENSORED"]
    assert outcomes(result)[4] == "CENSORED"
    summary = summarize(trace, result, config)
    assert sum(summary.dispositions.values()) == len(requests)
    assert sum(summary.outcomes.values()) == summary.dispositions["ready"]
    assert not np.any(result.disposition == 0)
