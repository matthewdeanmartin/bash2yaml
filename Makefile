.EXPORT_ALL_VARIABLES:


# if you wrap everything in uv run, it runs slower.
ifeq ($(origin VIRTUAL_ENV),undefined)
    VENV := uv run
else
    VENV :=
endif

ifeq ($(OS),Windows_NT)
    BASH_RUN ?= "C:/Program Files/Git/bin/bash.exe"
else
    BASH_RUN ?= bash
endif

uv.lock: pyproject.toml
	@echo "Installing dependencies"
	@uv sync --all-extras

clean-pyc:
	@echo "Removing compiled files"


clean-test:
	@echo "Removing coverage data"
	@python -c "from pathlib import Path; [p.unlink(missing_ok=True) for p in Path('.').glob('.coverage*')]"

clean: clean-pyc clean-test

# tests can't be expected to pass if dependencies aren't installed.
# tests are often slow and linting is fast, so run tests on linted code.
test: clean uv.lock
	@echo "Running unit tests"
	$(VENV) pytest test -vv -n 2 --cov=bash2yaml --cov-report=html --cov-fail-under 48 --cov-branch --cov-report=xml --junitxml=junit.xml -o junit_family=legacy --timeout=5 --session-timeout=600
	$(BASH_RUN) ./scripts/basic_checks.sh

.PHONY: test-summary
test-summary: clean uv.lock
	@echo "Running tests with summary output"
	$(VENV) pytest test -q --tb=short --no-header --cov=bash2yaml --cov-fail-under 48 --cov-branch --timeout=5 --session-timeout=600
	$(BASH_RUN) ./scripts/basic_checks.sh

.PHONY: test-llm
test-llm: clean uv.lock
	@echo "Running tests (LLM-optimized output)"
	NO_COLOR=1 $(VENV) pytest test -q --tb=line --no-header --color=no --cov=bash2yaml --cov-fail-under 48 --cov-branch --cov-report=term-missing:skip-covered --timeout=5 --session-timeout=600 2>&1 | head -100
	$(BASH_RUN) ./scripts/basic_checks.sh

.PHONY: test-ci
test-ci: clean uv.lock
	@echo "Running tests (CI mode)"
	$(VENV) pytest test -v -n auto --tb=short --cov=bash2yaml --cov-report=html --cov-fail-under 48 --cov-branch --cov-report=xml --junitxml=junit.xml -o junit_family=legacy --timeout=5 --session-timeout=600
	$(BASH_RUN) ./scripts/basic_checks.sh

.PHONY: isort
isort:
	@echo "Formatting imports"
	$(VENV) isort bash2yaml test scripts just_import.py

.PHONY: jiggle_version

jiggle_version:
ifeq ($(CI),true)
	@echo "Running in CI mode"
	$(VENV) jiggle_version check
else
	@echo "Running locally"
	$(VENV) jiggle_version hash-all
endif

.PHONY: black
black: isort jiggle_version
	@echo "Formatting code"
	$(VENV) metametameta pep621
	$(VENV) black bash2yaml
	$(VENV) black test

.PHONY: pre-commit
pre-commit: isort black
	@echo "Pre-commit checks"
	$(VENV) pre-commit run --all-files


.PHONY: bandit
bandit:
	@echo "Security checks"
	$(VENV) bandit bash2yaml -r --quiet



.PHONY: pylint
pylint:  isort black
	@echo "Linting with pylint"
	$(VENV) ruff check --fix
	$(VENV) pylint bash2yaml --fail-under 9.8

# for when using -j (jobs, run in parallel)
.NOTPARALLEL: /isort /black

.PHONY: quick-check
quick-check: mypy bandit
	@echo "✅ Quick checks complete (type checking, security)"

.PHONY: llm-check
llm-check: uv.lock
	@echo "Running LLM-optimized checks"
	@echo "→ Type checking..."
	@NO_COLOR=1 $(VENV) mypy bash2yaml --ignore-missing-imports --check-untyped-defs 2>&1 | head -20
	@echo "→ Security scanning..."
	@if NO_COLOR=1 $(VENV) bandit bash2yaml -r --quiet 2>&1 | grep -v "nosec encountered" | grep -v "^\[" > /tmp/bandit_output.txt 2>&1; then \
		if [ -s /tmp/bandit_output.txt ]; then cat /tmp/bandit_output.txt; fi; \
	fi; rm -f /tmp/bandit_output.txt || true
	@echo "→ Running tests..."
	@NO_COLOR=1 $(VENV) pytest test -q --tb=line --no-header --color=no --cov=bash2yaml --cov-fail-under 48 --cov-branch --cov-report=term:skip-covered --timeout=5 --session-timeout=600 2>&1 | tail -50
	@echo "✅ LLM checks complete"

.PHONY: ci-check
ci-check: mypy test-ci pylint bandit update-schema
	@echo "✅ CI checks complete"

# check-ci: stable alias for the build server (same as ci-check). No formatting
# check here — formatting happens locally, not on paid build minutes.
.PHONY: check-ci
check-ci: ci-check

.PHONY: full-check
full-check: mypy test pylint bandit update-schema check-dist check-wheel
	@echo "✅ Full checks complete"

check: mypy test pylint bandit update-schema check-dist check-wheel

.PHONY: check-dist
check-dist:
	@echo "Verifying distribution contents"
	@python -c "import shutil; shutil.rmtree('.build/dist-check', ignore_errors=True)"
	uv build --out-dir .build/dist-check --no-sources
	$(VENV) python scripts/verify_distribution.py .build/dist-check


# Installs the built wheel with no extras, then with [core]. Dev environments hide missing imports.
.PHONY: check-wheel
check-wheel:
	$(BASH_RUN) ./scripts/check_wheel.sh

.PHONY: publish
publish: test
	rm -rf dist && hatch build

.PHONY: mypy
mypy:
	$(VENV) python -c "import os; print(os.environ.get('PYTHONPATH', ''))"
	$(VENV) mypy bash2yaml --ignore-missing-imports --check-untyped-defs


check_docs:
	$(VENV) interrogate bash2yaml --verbose  --fail-under 70
	$(VENV) pydoctest --config .pydoctest.json | grep -v "__init__" | grep -v "__main__" | grep -v "Unable to parse"

make_docs:
	pdoc bash2yaml --html -o docs --force

check_md:
	uv tool run --no-build --python 3.13 --with-requirements docs/requirements.txt mkdocs build --strict
	$(VENV) markdownlint README.md --config .markdownlintrc
	$(VENV) mdformat README.md docs/*.md


check_spelling:
	$(VENV) pylint bash2yaml --enable C0402 --rcfile=.pylintrc_spell
	$(VENV) pylint docs --enable C0402 --rcfile=.pylintrc_spell
	$(VENV) codespell README.md --ignore-words=private_dictionary.txt
	$(VENV) codespell bash2yaml --ignore-words=private_dictionary.txt
	$(VENV) codespell docs --ignore-words=private_dictionary.txt

check_changelog:
	$(VENV) kaclm validate

check_all_docs: check_docs check_md check_spelling check_changelog

check_self:
	$(BASH_RUN) ./scripts/dog_food.sh

#audit:
#	# $(VENV) python -m bash2yaml audit
#	$(VENV) tool_audit single bash2yaml --version=">=2.0.0"

.PHONY: issues
issues:
	echo "N/A"

core_all_tests:
	$(BASH_RUN) ./scripts/exercise_core_all.sh bash2yaml "compile --in examples/compile/src --out examples/compile/out --dry-run"
	uv sync --all-extras

update-schema:
	@python -c "from pathlib import Path; Path('bash2yaml/schemas').mkdir(parents=True, exist_ok=True)"
	@echo "Downloading GitLab CI schema..."
	@python -c "import pathlib, urllib.request; src='https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/assets/javascripts/editor/schema/ci.json'; dst=pathlib.Path('bash2yaml/schemas/gitlab_ci_schema.json'); urllib.request.urlretrieve(src, dst); print('Schema saved')" || echo "Failed to download schema"
	@echo "Downloading NOTICE..."
	@python -c "import pathlib, urllib.request; src='https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/assets/javascripts/editor/schema/NOTICE?ref_type=heads'; dst=pathlib.Path('bash2yaml/schemas/NOTICE.txt'); urllib.request.urlretrieve(src, dst); print('NOTICE saved')" || echo "Failed to download NOTICE"

# ── Dogfooding targets (independent, not wired into check) ───────────────────

.PHONY: version-check
version-check:
	@uv run jiggle_version check

.PHONY: dev-status
dev-status:
	@uv run troml-dev-status validate .

.PHONY: prerelease-check
prerelease-check: version-check dev-status
	@echo "Pre-release checks passed."

.PHONY: dont-be-lazy
dont-be-lazy:
	@uv run dont_be_lazy --root . --no-color summary
	@uv run dont_be_lazy --root . --no-color scan bash2yaml --no-config-suppressions || true

.PHONY: pydoc-docs
pydoc-docs:
	@uv run pydoc_fork bash2yaml -o ./pydoc/

# `test` is also a directory in this repo; without .PHONY make can call the target up to date and skip it.
.PHONY: test
