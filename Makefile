# Acadia-PySDK — top-level orchestration (uv-managed)
#
# Uses `uv` (https://github.com/astral-sh/uv) for fast, reproducible venvs.
#
# Usage:
#   make            # build sdist + wheel in Docker (same as make build)
#   make setup      # create uv venv and install acadia-sdk[dev] in editable mode
#   make gen        # regenerate proto + dataclass bindings
#   make gen-check  # fail if committed stubs are stale (regen → diff → revert)
#   make gen-clean  # wipe generated stubs + full regen
#   make test       # run pytest suite
#   make lint       # ruff
#   make typecheck  # mypy --strict
#   make check      # lint + typecheck + test
#   make build      # build wheel + sdist in Docker
#   make shell      # drop into a uv-activated subshell
#   make clean      # remove build artefacts
#   make distclean  # also remove the venv

.DEFAULT_GOAL := help

SHELL        := /bin/bash
.SHELLFLAGS  := -eu -o pipefail -c

UV           ?= uv
DOCKER_IMAGE ?= ghcr.io/astral-sh/uv:bookworm-slim
VENV         ?= .venv
STAMP_DIR    := $(VENV)/.stamps
INSTALL_STAMP := $(STAMP_DIR)/installed

# Generated output directory (must match tools/gen_proto.py OUT_DIR)
PROTO_OUT    := src/acadia_sdk/_proto

# ANSI colours
ifneq (,$(findstring xterm,$(TERM)))
  C_BOLD := \033[1m
  C_OK   := \033[32m
  C_DIM  := \033[2m
  C_END  := \033[0m
else
  C_BOLD :=
  C_OK   :=
  C_DIM  :=
  C_END  :=
endif

define banner
	@printf "$(C_BOLD)==> %s$(C_END)\n" "$(1)"
endef

# ── Aggregate ─────────────────────────────────────────────────────────────────
.PHONY: all help check
all: docker-build
check: lint typecheck test ## Run lint + typecheck + test

# ── Environment ───────────────────────────────────────────────────────────────
.PHONY: setup venv install
setup: $(INSTALL_STAMP) ## Create uv venv + install acadia-sdk[dev] in editable mode

venv: $(VENV)/bin/python ## Create the virtualenv only

$(VENV)/bin/python:
	$(call banner,Creating uv venv at $(VENV))
	@$(UV) venv $(VENV)

$(INSTALL_STAMP): $(VENV)/bin/python pyproject.toml
	$(call banner,Installing acadia-sdk[dev] in editable mode via uv)
	@$(UV) pip install --python $(VENV)/bin/python -e ".[dev]"
	@mkdir -p $(STAMP_DIR)
	@touch $(INSTALL_STAMP)

# ── Proto generation ──────────────────────────────────────────────────────────
.PHONY: gen gen-check gen-clean

gen: $(INSTALL_STAMP) ## Regenerate proto + dataclass bindings from Acadia-HAL/protos
##   Source tree override: ACADIA_HAL_PROTOS=/path/to/Acadia-HAL/protos make gen
	$(call banner,Regenerating proto bindings)
	@$(VENV)/bin/python tools/gen_proto.py
	$(call banner,Regenerating dataclass bindings)
	@$(VENV)/bin/python tools/gen_types.py

gen-check: $(INSTALL_STAMP) ## Fail if committed stubs are stale
	$(call banner,Checking proto stubs are up-to-date)
	@tmpdir=$$(mktemp -d); \
	cp -a $(PROTO_OUT) "$$tmpdir/proto_before"; \
	$(VENV)/bin/python tools/gen_proto.py 2>/dev/null; \
	$(VENV)/bin/python tools/gen_types.py 2>/dev/null; \
	if ! diff -rq --exclude="__pycache__" "$$tmpdir/proto_before" $(PROTO_OUT) >/dev/null 2>&1; then \
		echo "gen-check FAILED — stubs are stale; run 'make gen' and commit."; \
		rm -rf "$$tmpdir"; \
		exit 1; \
	fi; \
	rm -rf "$$tmpdir"; \
	echo "gen-check passed — stubs are up-to-date."

gen-clean: ## Wipe generated stubs and do a full clean regen
	$(call banner,Removing generated stubs)
	@rm -rf $(PROTO_OUT)
	@$(MAKE) gen

# ── Tests + linting ───────────────────────────────────────────────────────────
.PHONY: test e2e lint typecheck docker-image build

test: $(INSTALL_STAMP) ## Run pytest with coverage
	$(call banner,Running test suite)
	@$(VENV)/bin/python -m pytest tests \
		--cov=acadia_sdk --cov-report=term-missing -q

e2e: $(INSTALL_STAMP) ## Run the real-Client end-to-end tests (needs ../Acadia-Client binary + docker for ARM64)
	@$(VENV)/bin/python -m pytest tests/test_real_client_e2e.py -q

lint: $(INSTALL_STAMP) ## Run ruff
	$(call banner,Linting with ruff)
	@$(VENV)/bin/python -m ruff check src/acadia_sdk gui

typecheck: $(INSTALL_STAMP) ## Run mypy --strict
	$(call banner,Type-checking with mypy --strict)
	@$(VENV)/bin/python -m mypy --strict --config-file pyproject.toml src/acadia_sdk

# ── GUI ───────────────────────────────────────────────────────────────────
.PHONY: gui
GUI_STAMP := $(STAMP_DIR)/gui-installed
$(GUI_STAMP): pyproject.toml $(INSTALL_STAMP)
	$(call banner,Installing PySide6 for the example-runner GUI)
	@$(UV) pip install --python $(VENV)/bin/python "PySide6>=6.6,<7.0"
	@mkdir -p $(STAMP_DIR) && touch $@

gui: $(GUI_STAMP) ## Launch the PySide6 example-runner GUI
	@$(VENV)/bin/python -m gui

docker-image: docker-install ## Ensure the Docker builder image is available before building
	@docker image inspect $(DOCKER_IMAGE) >/dev/null 2>&1 || docker pull $(DOCKER_IMAGE)

build: docker-image ## Build sdist + wheel in Docker (emerges in ./dist on the host)
	$(call banner,Building distribution artefacts in Docker)
	@docker run --rm -u $$(id -u):$$(id -g) -e HOME=/tmp -e UV_CACHE_DIR=/tmp/uv-cache -v $(CURDIR):/workspace -w /workspace \
		$(DOCKER_IMAGE) \
		sh -c "uv build --out-dir dist ."

docker-build: build ## Alias for build (fleet standard — Docker build)

.PHONY: docker-build

# ── Convenience ───────────────────────────────────────────────────────────────
.PHONY: shell
shell: $(INSTALL_STAMP) ## Drop into a uv-activated subshell
	@source $(VENV)/bin/activate && exec $${SHELL:-bash}

# ── Cleanup ───────────────────────────────────────────────────────────────────
.PHONY: clean distclean
clean: ## Remove build artefacts (keeps venv)
	@rm -rf build dist *.egg-info
	@rm -rf .pytest_cache .mypy_cache .ruff_cache
	@rm -rf htmlcov .coverage
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

distclean: clean ## Also remove the uv venv
	$(call banner,Removing venv)
	@rm -rf $(VENV) $(STAMP_DIR) .mypy_cache .ruff_cache .pytest_cache

# ── Fleet-standard aliases ────────────────────────────────────────────────────
# Same verbs mean the same thing in every repo; these forward to this
# repo's own targets rather than duplicating their recipes.
.PHONY: install
install: setup ## Alias for setup

# ── Help ──────────────────────────────────────────────────────────────────────
# Targets are self-documenting: text after `## ` on a target line is picked up
# by `make help` automatically, so the listing can never drift from the rules.
.PHONY: help
version: ## Print the project version (CONV-004)
	@grep -m1 '^version' pyproject.toml | sed 's/.*"\(.*\)"/\1/'

help: ## Show this help
	@printf '\n  \033[1m%s\033[0m\n' 'Acadia-PySDK'
	@printf '  Usage: make <target> [VAR=value ...]\n'
	@printf '\n'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z0-9_.\/-]+:.*?## / { printf "    \033[36m%-24s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
	@printf '\n'

.PHONY: docker-install docker-test
docker-install: ## Verify Docker is installed and usable without sudo
	@command -v docker >/dev/null 2>&1 || { echo "ERROR: Docker is not installed. Ask an admin to install it and add $$(id -un) to the docker group."; exit 1; }
	@docker info >/dev/null 2>&1 || { echo "ERROR: cannot reach the Docker daemon as $$(id -un). Add this user to the docker group."; exit 1; }

docker-test: docker-image ## Run the test suite inside the uv image (no host Python needed)
	$(call banner,Running test suite in Docker)
	@docker run --rm -u $$(id -u):$$(id -g) -e HOME=/tmp -e UV_CACHE_DIR=/tmp/uv-cache -v $(CURDIR):/workspace -w /workspace \
		$(DOCKER_IMAGE) \
		sh -c "uv venv -q /tmp/venv && VIRTUAL_ENV=/tmp/venv uv pip install -q -e '.[dev]' && /tmp/venv/bin/python -m pytest tests -q"

# Standard fleet target: run the same stages as .basecamp.yml locally.
.PHONY: ci
ci: ## Run the Basecamp pipeline stages locally (setup, build, test, lint)
	@./bootstrap.sh
