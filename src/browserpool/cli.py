"""Command line. Everything runs locally and offline."""

import json
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from browserpool.config import load_scenario
from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation.compare import compare
from browserpool.evaluation.final import final_test, freeze
from browserpool.evaluation.forecast_study import run_study
from browserpool.evaluation.runs import RunRequest, execute, save_failure, save_run
from browserpool.evaluation.sensitivity import sensitivity
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.traces.generate import generate
from browserpool.traces.store import load, save

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    help="Simulate and compare autoscaling policies for pools of single-use browsers.",
)
ScenarioFile = Annotated[
    Path, typer.Option(help="Scenario YAML file.", exists=True, dir_okay=False)
]
SplitsFile = Annotated[Path, typer.Option(help="Data splits YAML file.")]
DEFAULT_SPLITS = Path("configs/splits.yaml")


def _fail(error: Exception) -> typer.Exit:
    if isinstance(error, ValidationError):
        for item in error.errors():
            where = ".".join(map(str, item["loc"])) or "file"
            typer.echo(f"error: {where}: {item['msg']}", err=True)
    else:
        typer.echo(f"error: {error}", err=True)
    return typer.Exit(code=1)


@app.command("generate")
def generate_command(
    scenario: ScenarioFile,
    seed: Annotated[int, typer.Option(min=0)],
    output: Annotated[Path, typer.Option(help="Folder for traces.")] = Path("artifacts/traces"),
) -> None:
    """Create and save a demand trace."""
    try:
        config = load_scenario(scenario)
        trace = generate(config, seed)
        path = save(trace, config, output)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo(f"{path} ({len(trace):,} requests)")


@app.command("validate-trace")
def validate_trace(trace: Annotated[Path, typer.Argument(exists=True, dir_okay=False)]) -> None:
    """Check a saved trace against its schema and checksum."""
    try:
        loaded = load(trace)
    except (ValueError, KeyError, OSError) as error:
        raise _fail(error) from None
    typer.echo(f"valid: {len(loaded):,} requests")


@app.command()
def simulate(
    scenario: ScenarioFile,
    policy: Annotated[
        str, typer.Option(help='Policy as JSON, e.g. {"kind": "fixed", "target": 5}')
    ],
    seed: Annotated[int, typer.Option(min=0)] = 11,
    days: Annotated[tuple[float, float], typer.Option(help="First and last day.")] = (28, 29),
    splits: SplitsFile = DEFAULT_SPLITS,
    forecast_settings: Annotated[
        Path, typer.Option(help="Model settings, for policies that use a forecast.")
    ] = Path("configs/forecast-settings.yaml"),
    output: Annotated[Path, typer.Option(help="Folder for runs.")] = Path("artifacts/runs"),
) -> None:
    """Replay one policy and save its results."""
    asked = {"scenario": scenario.name, "policy": policy, "seed": seed, "days": list(days)}
    try:
        spec = POLICY_SPEC.validate_json(policy)
        rules = Splits.model_validate(load_yaml(splits))
        rules.refuse_held_out([seed], days)
        load_scenario(scenario)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    try:
        run = execute(
            RunRequest(scenario.resolve(), seed, days, rules.train_days, spec, forecast_settings)
        )
        folder = save_run(run, output)
    except Exception as error:
        typer.echo(f"details: {save_failure(output, asked, error)}", err=True)
        raise _fail(error) from None
    summary = run.summary
    typer.echo(
        json.dumps(
            {
                "run": str(folder),
                "offered": summary.offered,
                "share_within_1s": summary.share_within_1s,
                "share_by_deadline": summary.share_by_deadline,
                "total_cost_usd": summary.total_cost_usd,
            },
            indent=2,
        )
    )


@app.command("compare")
def compare_command(
    config: Annotated[Path, typer.Option(help="Comparison YAML file.", exists=True)],
    workers: Annotated[int, typer.Option(min=1, max=64)] = 6,
    output: Annotated[Path, typer.Option(help="Folder for results.")] = Path(
        "artifacts/comparisons"
    ),
) -> None:
    """Tune policies on one seed set and compare the winners on another."""
    try:
        folder = compare(config, output, workers)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo((folder / "report.md").read_text())
    typer.echo(f"saved: {folder}")


@app.command("forecast-study")
def forecast_study_command(
    config: Annotated[Path, typer.Option(help="Forecast study YAML file.", exists=True)],
    workers: Annotated[int, typer.Option(min=1, max=64)] = 6,
    output: Annotated[Path, typer.Option(help="Folder for results.")] = Path("artifacts/forecasts"),
) -> None:
    """Tune forecast models on one seed and score them on others."""
    try:
        folder = run_study(config, output, workers)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo((folder / "report.md").read_text())
    typer.echo(f"saved: {folder}")


@app.command("freeze-policies")
def freeze_command(
    results: Annotated[Path, typer.Option(help="Results of a comparison.", exists=True)],
    output: Annotated[Path, typer.Option(help="File to write.")] = Path(
        "configs/final-policies.yaml"
    ),
) -> None:
    """Write down the settings that a comparison chose on its tuning seeds."""
    try:
        freeze(results, output)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo(f"saved: {output}")


@app.command("final-test")
def final_test_command(
    config: Annotated[Path, typer.Option(help="Final test plan.", exists=True)] = Path(
        "configs/final-test.yaml"
    ),
    open_held_out: Annotated[
        bool, typer.Option("--open-held-out", help="Read the held-out data. Do this once.")
    ] = False,
    workers: Annotated[int, typer.Option(min=1, max=64)] = 6,
    output: Annotated[Path, typer.Option(help="Folder for results.")] = Path("artifacts/final"),
) -> None:
    """Rehearse the final test, or run it on the held-out data."""
    try:
        folder = final_test(config, output, workers, open_held_out=open_held_out)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo((folder / "report.md").read_text())
    typer.echo(f"saved: {folder}")


@app.command("sensitivity")
def sensitivity_command(
    config: Annotated[Path, typer.Option(help="Sensitivity plan.", exists=True)] = Path(
        "configs/sensitivity.yaml"
    ),
    workers: Annotated[int, typer.Option(min=1, max=64)] = 6,
    output: Annotated[Path, typer.Option(help="Folder for results.")] = Path(
        "artifacts/sensitivity"
    ),
) -> None:
    """Repeat the comparison under other prices, start-up times, sessions and traffic."""
    try:
        folder = sensitivity(config, output, workers)
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    typer.echo((folder / "report.md").read_text())
    typer.echo(f"saved: {folder}")


@app.command("browser-demo")
def browser_demo_command(
    repetitions: Annotated[int, typer.Option(min=1, max=200, help="Sessions of each kind.")] = 40,
    output: Annotated[Path, typer.Option(help="Folder for results.")] = Path(
        "artifacts/browser-demo"
    ),
) -> None:
    """Time cold and prewarmed starts of real Chrome on this computer."""
    from browserpool.adapters.report import run_demo

    try:
        folder = run_demo(output, repetitions)
    except Exception as error:
        raise _fail(error) from None
    typer.echo((folder / "report.md").read_text())
    typer.echo(f"saved: {folder}")


@app.command()
def serve(port: Annotated[int, typer.Option(min=1024, max=65535)] = 8000) -> None:
    """Start the local API. Only this computer can reach it."""
    import uvicorn

    from browserpool.api.app import create_app, local_jobs

    try:
        jobs = local_jobs(Path.cwd())
    except (ValueError, OSError) as error:
        raise _fail(error) from None
    uvicorn.run(create_app(jobs), host="127.0.0.1", port=port, log_level="warning")
