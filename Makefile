.DEFAULT_GOAL := help
# hooks mutates the tree (pre-commit stash + auto-fixes) while lint/test/docs
# read it — never interleave check's prerequisites under -j.
.NOTPARALLEL:

PYTHON     ?= python3
VENV_DIR   ?= .venv
VENV_BIN    = $(VENV_DIR)/bin
# Overridable so CI (system install, no venv) passes PYTEST=pytest.
PYTEST     ?= $(VENV_BIN)/pytest
# Written by `make setup` once every step succeeded. Leaves that run a $(VENV_BIN) tool
# depend on it (order-only), so a fresh clone builds .venv on first use: Claude Project
# threads skip the SessionStart hook that used to build it (scripts/cloud-session-start.sh).
VENV_READY  = $(VENV_DIR)/.setup-complete
# Starts dockerd in a Claude Code cloud VM when it is not running; a no-op elsewhere.
DOCKER_UP   = ./scripts/docker-up.sh

# ---------------------------------------------------------------------------
# Development environment
# ---------------------------------------------------------------------------

# The pre-push hook refuses a push to a branch with an open PR unless the commit has a GO
# from `make dod` and a CLEAR independent review (AGENTS.md, "Before you merge"). Every
# target that commits, tests or pushes installs it on demand, because project threads run
# no session hook. Not on CI's runners, which push nothing. A clone that still has
# pre-commit's own pre-push hook reports "another hook" until `pre-commit uninstall -t
# pre-push` is run once.
GIT_HOOKS = $(if $(GITHUB_ACTIONS),,git-hooks)
.PHONY: git-hooks
git-hooks:
	@scripts/independent-review.sh install-hook

# One recipe, two entry points: `make setup` always (re)builds, and $(VENV_READY) builds
# only when it is missing. A canned recipe rather than `$(MAKE) setup`, because the shared
# vocabulary check refuses recursive make (it executes under `make -n`).
define SETUP_RECIPE
@# Preflight: fail fast (with guidance) if $(PYTHON) is older than the
@# requires-python floor declared in pyproject.toml (the single source of truth).
@$(PYTHON) -c 'import re,sys,pathlib; spec=re.search(r"requires-python\s*=\s*\"([^\"]+)\"", pathlib.Path("pyproject.toml").read_text())[1]; need=tuple(map(int, re.search(r"(\d+)\.(\d+)", spec).groups())); sys.exit(0 if sys.version_info[:2] >= need else f"\n✗ kibana-py needs Python {spec}, but {sys.executable} is {sys.version.split()[0]}.\n  Re-run e.g.  make setup PYTHON=python3.11\n")'
$(PYTHON) -m venv $(VENV_DIR)
@# Upgrade base build tools (pip + setuptools) via the shared script that CI
@# also calls, so the two can't drift (see scripts/upgrade-base-build-tools.sh
@# for why setuptools is upgraded). One source, not a hand-synced copy.
PYTHON=$(VENV_BIN)/python ./scripts/upgrade-base-build-tools.sh
$(VENV_BIN)/pip install -e ".[dev,all]"
$(VENV_BIN)/pre-commit install --install-hooks --hook-type pre-commit --hook-type commit-msg
@touch $(VENV_READY)
@echo "\n✓ Dev environment ready. Activate with: source $(VENV_DIR)/bin/activate"
@echo "✓ Git hooks installed (pre-commit + commit-msg; pre-push comes from scripts/independent-review.sh)."
endef

.PHONY: setup
setup: $(GIT_HOOKS) ## Create virtual environment and install all dependencies
	$(SETUP_RECIPE)


# Build .venv on first use. Not a phony target: it exists exactly when setup finished.
# `fix` does not depend on it: the vocabulary check forbids a mutating target from sharing
# any command with `check`, so run another target or `make setup` before `make fix`.
$(VENV_READY):
	$(SETUP_RECIPE)

# ---------------------------------------------------------------------------
# Local Elastic Stack
# ---------------------------------------------------------------------------

.PHONY: stack-start
stack-start: ## Start local Elastic Stack (Elasticsearch, Kibana, APM server)
	$(DOCKER_UP)
	./local-stack.sh -o start

.PHONY: stack-stop
stack-stop: ## Stop local Elastic Stack
	./local-stack.sh -o stop

.PHONY: stack-status
stack-status: ## Show local Elastic Stack container status
	./local-stack.sh -o status

.PHONY: stack-destroy
stack-destroy: ## Destroy local Elastic Stack and delete all data (fresh start)
	./local-stack.sh -o destroy

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------

.PHONY: test
test: | $(VENV_READY) $(GIT_HOOKS) ## Run unit tests with coverage, without the ipv6 tests (CI runs those)
	@# -rs lists each skip's reason, so the DoD gate can tell a declared missing host
	@# capability ("capability:<name>") from an incomplete environment. The ipv6 tests
	@# need IPv6 on the host and fail without it; CI's unit jobs run them on every PR,
	@# and the release steps on a machine with IPv6 (`$(VENV_BIN)/pytest tests/unit/ -m ipv6`).
	$(VENV_BIN)/pytest tests/unit/ -m "not ipv6" --cov=kibana --cov-fail-under=90 -rs

.PHONY: test-integration
test-integration: stack-start | $(VENV_READY) $(GIT_HOOKS) ## Run integration tests (starts stack if needed)
	$(VENV_BIN)/pytest tests/integration/

.PHONY: test-integration-ci
test-integration-ci: ## Release-gate integration selection vs an already-provisioned stack (no stack-start; release.yml calls this; needs the [probe] extra for --timeout)
	$(PYTEST) tests/integration/ -m "not flaky" -o addopts="" -p no:randomly -p no:cacheprovider --timeout=180 --timeout-method=signal -q -ra

.PHONY: test-integration-basic
test-integration-basic: ## Integration suite minus the paid-license tests (tests/integration/paid-license.args) vs an already-provisioned stack on Basic (scripts/stack-license-basic.sh; basic-license.yml calls this)
	grep -v '^#' tests/integration/paid-license.args | xargs $(PYTEST) tests/integration/ -m "not flaky" -o addopts="" -p no:randomly -p no:cacheprovider --timeout=180 --timeout-method=signal -q -ra

.PHONY: test-benchmark
test-benchmark: stack-start | $(VENV_READY) $(GIT_HOOKS) ## Run performance benchmarks
	$(VENV_BIN)/pytest tests/benchmark/

# --error-on-missing-interpreters makes nox FAIL (not silently skip) when any of
# the supported interpreters is absent, so matrix_green can't fail-open to a
# single-interpreter run on an incomplete host (#29). Install the missing
# interpreters (e.g. via pyenv) to run the full matrix.
.PHONY: test-python-matrix
test-python-matrix: | $(VENV_READY) $(GIT_HOOKS) ## Run unit tests across all supported Python versions via nox (required before release)
	@# Interpreters are provisioned with uv when it is installed (PROVISION_PYTHONS=0 opts
	@# out), so a host missing one no longer NO-GOs the matrix for a reason that is not the
	@# code's. The list comes from noxfile.py, the one place it is declared. If uv is absent
	@# or the install fails, nox still runs with --error-on-missing-interpreters (fail-closed).
	@UV_BIN=""; \
	if [ "$(PROVISION_PYTHONS)" != 0 ] && command -v uv >/dev/null 2>&1; then \
		NOX_PYTHONS="$$(sed -n 's/.*@nox.session(python=\[\(.*\)\]).*/\1/p' noxfile.py | tr -d '"' | tr ',' ' ')"; \
		uv python install $$NOX_PYTHONS || echo "WARN: uv python install failed; using interpreters already on PATH"; \
		UV_BIN="$$(uv python dir --bin):"; \
	fi; \
	if command -v pyenv >/dev/null 2>&1; then \
		PYENV_VERSIONS="$$(pyenv versions --bare | awk '/^3\.(11|12|13|14)(\.|$$)/ {print $$1}' | paste -sd: -)"; \
		if [ -n "$$PYENV_VERSIONS" ]; then \
			PYENV_VERSION="$$PYENV_VERSIONS" \
			PATH="$$UV_BIN$(VENV_BIN):$$(pyenv root)/bin:$$(pyenv root)/shims:$$PATH" \
			$(VENV_BIN)/nox --error-on-missing-interpreters -s test; \
		else \
			PATH="$$UV_BIN$(VENV_BIN):$$PATH" $(VENV_BIN)/nox --error-on-missing-interpreters -s test; \
		fi; \
	else \
		PATH="$$UV_BIN$(VENV_BIN):$$PATH" $(VENV_BIN)/nox --error-on-missing-interpreters -s test; \
	fi

# ---------------------------------------------------------------------------
# Code quality
# ---------------------------------------------------------------------------

.PHONY: check
check: hooks lint audit sast test docs versions ## Local PR gate: hooks+lint+audit+sast+unit+docs+versions (the vocabulary floor; matches GitHub Actions)
	@echo "\n✓ All checks passed. Note: run 'make test-python-matrix' to verify across all supported Python versions."

.PHONY: hooks
hooks: | $(VENV_READY) $(GIT_HOOKS) ## Run pre-commit-stage hooks on all files (plus the manual-stage pin check CI runs)
	$(VENV_BIN)/pre-commit run --all-files
	$(VENV_BIN)/pre-commit run check-pin-comments-match --hook-stage manual --all-files

.PHONY: versions
versions: ## Check every Kibana version statement against the one source (kibana/_compat.py)
	@# The supported set is declared once, in kibana/_compat.py. Every other place
	@# that names a version -- the CI matrixes, the stack template, the cloud setup
	@# script, the README table, the cloud-environment page -- is a mirror, derived
	@# or checked. This leaf is what makes editing a mirror alone a failure rather
	@# than a slow drift nobody notices. `--latest` (not run here: it needs the
	@# network) asks the registry whether the pins are still the newest patches.
	python3 scripts/checks/supported-versions.py --check

.PHONY: vocabulary
vocabulary: | $(VENV_READY) $(GIT_HOOKS) ## Check make target names against the shared cross-repo vocabulary
	@# Delegates to the pinned git-controls-starter hook. `make hooks` already runs
	@# it as part of `pre-commit run --all-files`; this leaf exists so the DoD gate
	@# can report vocabulary_conformant as its own criterion, and so dropping the
	@# hook from .pre-commit-config.yaml fails loudly here (unknown id exits 1)
	@# rather than silently removing a gate.
	$(VENV_BIN)/pre-commit run vocabulary-conformance --all-files

.PHONY: lint
lint: | $(VENV_READY) $(GIT_HOOKS) ## Run mypy type checker
	$(VENV_BIN)/mypy kibana/

.PHONY: audit
audit: | $(VENV_READY) $(GIT_HOOKS) ## Audit dependencies for known vulnerabilities
	@# Self-heal: refresh base build tools (pip + setuptools) via the same shared
	@# script `make setup` and CI call, so a long-lived venv can't drift back into
	@# the 0.4.2 incident (CI green, local audit NO-GO on a stale setuptools) — #80.
	@# One source, not a hand-synced copy; the upgrade line stays visible below so
	@# a self-heal is observable, not silent.
	PYTHON=$(VENV_BIN)/python ./scripts/upgrade-base-build-tools.sh
	@# Dated, reasoned ignores live in scripts/checks/pip-audit-ignore.toml; an expired
	@# one fails here before pip-audit runs.
	$(VENV_BIN)/python scripts/checks/pip-audit.py

.PHONY: sast
sast: | $(VENV_READY) $(GIT_HOOKS) ## Run SAST scan with bandit
	$(VENV_BIN)/bandit -r kibana/ -ll -q

.PHONY: fix
fix: ## Apply auto-fixes via pinned pre-commit hooks (isort, black, ruff-check --fix)
	$(VENV_BIN)/pre-commit run isort --all-files
	$(VENV_BIN)/pre-commit run black --all-files
	$(VENV_BIN)/pre-commit run ruff-check --all-files

# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------

.PHONY: dod
dod: | $(VENV_READY) $(GIT_HOOKS) ## Run the Definition-of-Done gate (GO/NO-GO/BLOCKED over dod.config); FAIL_FAST=1 stops at the first NO-GO
	@# Criteria run cheapest first, so a formatting slip surfaces in seconds rather
	@# than after the suites. FAIL_FAST=1 is for the loop before a release claim; the
	@# claim itself wants the full picture, so it is opt-in. Only the value 1 enables it.
	@# Docker first: in a cloud VM the daemon is not running until something starts it,
	@# and the gate reports the stack suites BLOCKED rather than starting it itself.
	$(DOCKER_UP)
	scripts/checks/definition-of-done.sh $(if $(filter 1,$(FAIL_FAST)),--fail-fast)

# ---------------------------------------------------------------------------
# Build & docs
# ---------------------------------------------------------------------------

.PHONY: build
build: | $(VENV_READY) $(GIT_HOOKS) ## Build wheel and sdist into dist/, then validate artifacts with twine
	$(VENV_BIN)/python -m build
	$(VENV_BIN)/python -m twine check dist/*

.PHONY: docs
docs: | $(VENV_READY) $(GIT_HOOKS) ## Build and link-check Sphinx documentation (matches CI)
	# Start from an empty build: Sphinx rebuilds only changed pages, so a warning in an
	# unchanged page would not be re-emitted and -W could pass a broken tree.
	rm -rf docs/build
	$(VENV_BIN)/sphinx-build -W --keep-going -b html docs/source docs/build/html
	$(VENV_BIN)/sphinx-build -b linkcheck docs/source docs/build/linkcheck
	$(VENV_BIN)/pre-commit run check-diagrams-rendered --hook-stage manual --all-files

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

.PHONY: clean
clean: ## Remove build artifacts, caches, and coverage data
	rm -rf build/ dist/ *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage coverage.xml htmlcov
	rm -rf docs/build/ .nox/

.PHONY: clean-all
clean-all: clean ## Remove everything including the virtual environment
	rm -rf $(VENV_DIR)

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------

.PHONY: help
help: ## Show this help message
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
