RUN := uv run --locked --offline

setup:
	uv sync --locked

format:
	$(RUN) ruff format .
	$(RUN) ruff check --fix .

check: format-check lint typecheck test

format-check:
	$(RUN) ruff format --check .

lint:
	$(RUN) ruff check .

typecheck:
	$(RUN) mypy

# Independent test groups run at the same time; coverage is judged on the combined result.
GROUPS := api unit forecast trees tapes runs theory final sensitivity replay-a replay-b replay-c
PYTEST_unit := tests/unit tests/property --ignore=tests/unit/test_forecasting.py
PYTEST_api := tests/integration/test_api.py tests/unit/test_monitoring.py
PYTEST_forecast := tests/unit/test_forecasting.py tests/integration/test_forecast_study.py -k "not tree"
PYTEST_trees := tests/unit/test_forecasting.py -k "tree"
PYTEST_tapes := tests/integration/test_forecast_tapes.py
PYTEST_runs := tests/integration/test_runs.py
PYTEST_final := tests/integration/test_final.py
PYTEST_sensitivity := tests/integration/test_sensitivity.py
PYTEST_theory := tests/integration/test_against_theory.py tests/integration/test_planted_bugs.py
REPLAY := tests/integration/test_reproducibility.py
PYTEST_replay-a := $(REPLAY) -k "w01 or w02 or w03 or w04"
PYTEST_replay-b := $(REPLAY) -k "w05 or w06 or w07 or w08 or w09"
PYTEST_replay-c := $(REPLAY) -k "not w0"

test:
	@rm -f $(GROUPS:%=.coverage.%)
	@$(MAKE) -j12 $(GROUPS:%=test-%)
	$(RUN) coverage combine -q
	$(RUN) coverage report
	$(RUN) coverage report --fail-under=85 --include='*/simulator/*,*/evaluation/*,*/controller/*,*/forecasting/*'

$(GROUPS:%=test-%): test-%:
	COVERAGE_FILE=.coverage.$* $(RUN) pytest -q --cov --cov-report= --cov-fail-under=0 $(PYTEST_$*)

# Search 48,000 random cases in six processes. Required at phase gates.
DEEP := 1 2 3 4 5 6

test-deep:
	@$(MAKE) -j6 $(DEEP:%=deep-%)

$(DEEP:%=deep-%): deep-%:
	HYPOTHESIS_PROFILE=deep $(RUN) pytest -q -p no:cacheprovider --hypothesis-seed=$* tests/property

# The whole pipeline on tiny inputs, offline.
smoke:
	$(RUN) browserpool compare --config configs/experiments/smoke.yaml --workers 4
	$(RUN) browserpool forecast-study --config configs/experiments/forecasts-smoke.yaml --workers 2

benchmark:
	$(RUN) python scripts/benchmark_engine.py

# The public website, built from the published result tables.
website:
	$(RUN) python -m scripts.website.build

# A copy of the project without private planning files: make public TO=/path/to/empty/folder
public:
	$(RUN) python -m scripts.website.export "$(TO)"

# Real Chrome on this computer. Needs Google Chrome.
browser-demo:
	$(RUN) browserpool browser-demo

# Grafana downloads its Prometheus connector separately. Kept inside this project.
monitor-setup:
	grafana cli --homepath "$$(dirname "$$(dirname "$$(realpath "$$(command -v grafana)")")")/share/grafana" \
	  --pluginsDir artifacts/monitoring/grafana/plugins plugins install prometheus 13.3.2

# API, Prometheus and Grafana on this computer only. Needs both programs installed.
monitor:
	bash scripts/monitor.sh

# Google Chrome draws the figures.
reports:
	$(RUN) python -m scripts.reports.figures
	$(RUN) python -m scripts.reports.build

.PHONY: website public browser-demo monitor monitor-setup reports setup format check format-check lint typecheck test test-deep smoke benchmark $(GROUPS:%=test-%) $(DEEP:%=deep-%)
