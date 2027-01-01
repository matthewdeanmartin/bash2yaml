#!/usr/bin/env bash
# Builds the wheel and checks what people actually install:
#   bash2yaml        no dependencies, and verify works
#   bash2yaml[core]  only ruamel.yaml, and compile works for every target
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
PYTHON_VERSION="${PYTHON_VERSION:-3.13}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

bin() {
  # Windows venvs use Scripts, others use bin.
  if [ -d "$work/$1/Scripts" ]; then echo "$work/$1/Scripts/bash2yaml"; else echo "$work/$1/bin/bash2yaml"; fi
}

expect_packages() {
  local actual
  actual="$(uv pip list --quiet --format=freeze --python "$work/$1" | tr -d '\r' | sed 's/[ =].*//' | sort | tr '\n' ' ')"
  [ "$actual" = "$2 " ] || fail "$1 environment has '$actual', expected '$2'"
}

uv build --quiet --wheel --out-dir "$work/dist"
# Relative paths from here on: Git Bash does not convert "/tmp/x.whl[core]" for uv.
cd "$work"
wheel="$(ls ./dist/*.whl)"
for env in bare core; do uv venv --quiet --python "$PYTHON_VERSION" "$work/$env"; done
uv pip install --quiet --python "$work/bare" "$wheel"
uv pip install --quiet --python "$work/core" "$wheel[core]"
expect_packages bare "bash2yaml"
expect_packages core "bash2yaml ruamel-yaml"
bare="$(bin bare)"
core="$(bin core)"

declare -A sources=(
  [gitlab]='job: {script: [./hello.sh]}'
  [github]='{on: push, jobs: {job: {runs-on: x, steps: [{run: ./hello.sh}]}}}'
  [circleci]='{version: 2.1, jobs: {job: {docker: [{image: x}], steps: [{run: ./hello.sh}]}}}'
  [buildspec]='{version: 0.2, phases: {build: {commands: [./hello.sh]}}}'
  [bitbucket]='{pipelines: {default: [{step: {script: [./hello.sh]}}]}}'
  [semaphore]='{version: v1.0, name: x, agent: {machine: {type: x}}, blocks: [{name: b, task: {jobs: [{name: j, commands: [./hello.sh]}]}}]}'
)

for target in "${!sources[@]}"; do
  mkdir -p "$target/src"
  echo 'echo hello-from-script' > "$target/src/hello.sh"
  echo "${sources[$target]}" > "$target/src/ci.yml"
  "$core" compile --target "$target" --in "$target/src" --out "$target/out" --strict --quiet
  grep -q hello-from-script "$target/out/ci.yml" || fail "$target: script was not inlined"
  "$bare" verify --in "$target/src" --out "$target/out" > /dev/null || fail "$target: verify rejected fresh output"
  echo 'echo changed' > "$target/src/hello.sh"
  if "$bare" verify --in "$target/src" --out "$target/out" > /dev/null; then fail "$target: verify missed a changed source"; fi
  echo "OK: $target"
done

code=0
"$bare" compile --in gitlab/src --out x 2> message || code=$?
[ "$code" -eq 8 ] || fail "compile without [core] exited $code, expected 8"
grep -qF 'bash2yaml[core]' message || fail "compile without [core] did not name the extra"
echo "OK: bare and core wheels"
