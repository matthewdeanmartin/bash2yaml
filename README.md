# bash2yaml

Requires **Python 3.11 or newer**.

> Compile pure Bash scripts into your CI/CD YAML. Get IDE support for your scripts while keeping them centralized.

Tired of writing Bash inside YAML strings with no syntax highlighting, linting, or testing? `bash2yaml` lets you
develop your CI logic in `.sh` files and then compiles them into your CI/CD configuration, giving you the
best of both worlds.

**Supported targets:** GitLab CI, GitHub Actions, CircleCI, AWS CodeBuild, Bitbucket Pipelines, and Semaphore CI.

Bash in YAML is Bash without quality gates. Also, includes support for inlining a large number of scripts from other
language, from Python to PHP.

[![tests](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/build.yml/badge.svg)
](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/tests.yml)
[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/matthewdeanmartin/bash2yaml/main.svg)
](https://results.pre-commit.ci/latest/github/matthewdeanmartin/bash2yaml/main)
[![Downloads](https://img.shields.io/pypi/dm/bash2yaml)](https://pypistats.org/packages/bash2yaml)
[![Python Version](https://img.shields.io/pypi/pyversions/bash2yaml)
![Release](https://img.shields.io/pypi/v/bash2yaml)
](https://pypi.org/project/bash2yaml/)

______________________________________________________________________

## Before

Surely Gitlab has a solution for this? Not as far as I can
tell. [Here are some of my best workarounds](https://gitlab.com/matthewdeanmartin/includes_templates).

Your IDE sees a single YAML string, and your scripts are trapped in one file.

`.gitlab-ci.yml`:

```yaml
build-job:
  script:
    - echo "Building project"
    - make build
```

## After

Your IDE provides full support for Bash, and your scripts can be versioned, shared, and tested independently.

`scripts/build.sh`:

```bash
#!/usr/bin/env bash
set -eo pipefail

echo "Building project"
make build
```

`uncompiled.gitlab-ci.yml`:

```yaml
build-job:
  script:
    - ./scripts/build.sh
```

Run `bash2yaml compile`, and the final, valid `.gitlab-ci.yml` is generated for you.

______________________________________________________________________

## Who is this for?

This tool is for you if:

- You manage CI/CD templates in a centralized repository and `include:` them in many other projects.
- Your `.gitlab-ci.yml` files contain thousands of lines of shell scripts.
- You want to write, test, and debug your CI scripts locally without involving Docker or a full pipeline simulation.
- Your IDE's lack of Bash support in YAML files is slowing you down.
- You want to be able to put Python or other non-Bash scripts into your shared templates.

If your CI/CD configuration is simple or contained entirely within a single repository, you might not need this tool.

## Installation

`bash2yaml` is a standalone command-line tool. Installation with `pipx` is recommended to avoid dependency conflicts.
A plain install has **no dependencies at all**, and every feature beyond `verify` is an extra that you opt into.

| Install                           | Adds                                             | For                                   |
|:----------------------------------|:-------------------------------------------------|:--------------------------------------|
| `bash2yaml`                       | Nothing. Standard library only.                  | Build servers that run `verify`       |
| `bash2yaml[core]`                 | `ruamel.yaml`, pure Python                       | `compile` and `decompile`             |
| `bash2yaml[validate]`             | core and `jsonschema`                            | Checking YAML against pipeline schemas |
| `bash2yaml[fast]`                 | core and `rtoml`, a native TOML parser           | Speed                                 |
| `bash2yaml[pure-python-features]` | core, prompts, colors, tab completion, `--watch` | Comfort without schema validation     |
| `bash2yaml[all]`                  | Everything above                                 | Your own machine                      |

```bash
# Your machine
pipx install "bash2yaml[all]"

# A build server
pip install bash2yaml
```

The GUI needs only tkinter, which most Python installers include.

## Build servers: run `verify`, not `compile`

You commit the compiled YAML, so a build server has nothing to compile. It only needs to check that nobody forgot to
compile and that nobody edited the generated files:

```yaml
check-pipeline-yaml:
  image: python:3.13-slim
  script:
    - pip install bash2yaml
    - bash2yaml verify --in src --out compiled
```

`verify` needs no dependencies and no network, and exits 1 with a list of problems. It compares your files with the
records that `compile` writes to `<out>/.bash2yaml/`, so **commit that folder** and keep it out of `.gitignore`.

It catches mistakes, not malice: someone who can change the output can also change the records.

## Getting Started: A Quick Tour

1. **Initialize Your Project**
   Run `bash2yaml init` to create a configuration file (`.bash2yaml.toml`) and directories to organize your source
   files.

1. **Decompile an Existing Configuration**
   If you have an existing `.gitlab-ci.yml` with inline scripts, you can extract them automatically:

```bash
bash2yaml decompile --in-file .gitlab-ci.yml --out my-project/
```

3. **Write and Edit Your Scripts**
   Create or edit your `.sh` files in the `scripts` directory. Write standard, clean Bash—your IDE will thank you. In
   your source YAML (`uncompiled.yml`):

```yaml
my-job:
  script:
    - ./scripts/my-script.sh
```

4. **Compile**
   Compile your source YAML and scripts into a final, GitLab-ready configuration:

```bash
bash2yaml compile --in my-project/ --out compiled/
```

This generates a `compiled/.gitlab-ci.yml` file, ready to be deployed to your project's root.

## Usage and Commands

`bash2yaml` provides a few core commands to manage your workflow.

Run with

- bash2yaml for CLI
- bash2yaml-interactive for CLI question and answer
- bash2yaml-gui for GUI

### Core Compile/Decompile

| Command     | Description                                                                     |
|:------------|:--------------------------------------------------------------------------------|
| `compile`   | Compiles source YAML and `.sh` files into final CI/CD YAML for your target.     |
| `decompile` | Extracts inline scripts from CI/CD YAML into separate `.sh` files.              |

### Testing in another repo

Compile straight into a local checkout of the repo that uses your templates:

```bash
bash2yaml compile --in src --out ../other-repo --in-place --no-hash
```

See [Testing in another repo](docs/usage/workflows.md#testing-in-another-repo).

### Setup

| Command               | Description                                              |
|:----------------------|:---------------------------------------------------------|
| `init`                | Initializes a new `bash2yaml` project and config file. |
| `clean`               | Carefully delete output in target folder.                |
| `install-precommit`   | Add git hook to compile before commit                    |
| `uninstall-precommit` | Remove precommit hook                                    |

### Diagnostics

| Command             | Description                                                      |
|:--------------------|:-----------------------------------------------------------------|
| `lint`              | Call GitLab APIs to lint your YAML                               |
| `verify`            | Check that committed output is current and unedited. No extras. |
| `detect-drift`      | Report what unexpected changes were made to the generated files. |
| `show-config`       | Display config after cascade                                     |
| `doctor`            | Look for environment problems                                    |
| `detect-uncompiled` | Detect if you forgot to compile                                  |
| `validate`          | Validate JSON schema of all YAML in input and output             |
| `update-schemas`    | Download the latest schemas. Nothing else downloads them.        |

### Other

| Command             | Description                                                             |
|:--------------------|:------------------------------------------------------------------------|
| `check-pins`        | Analyze GitLab CI include: statements and suggest pinning to tags       |
| `autogit`           | Manually trigger autogit process (stage, commit, and/or push changes)   |

For detailed options on any command, run `bash2yaml <command> --help`.

______________________________________________________________________

## Advanced Topics

#### Bash Completion

Enable tab completion in your shell by running the global activation command once:

```bash
activate-global-python-argcomplete
```

#### Global Variables

To define variables that should be inlined into the global `variables:` block of your `.gitlab-ci.yml`, create a
`global_variables.sh` file in your input directory.

#### How scripts are inlined

| In your YAML                                       | In the compiled YAML                                                     |
|:---------------------------------------------------|:-------------------------------------------------------------------------|
| `./build.sh`, `bash build.sh`                      | Wrapped in `( ... )`. `exit`, `cd` and `export` stay inside, as before.  |
| `. ./env.sh`, `source env.sh`                      | Not wrapped. Exports and `cd` carry over to the rest of the job.         |
| `./build.sh --flag`, `./build.sh && echo done`     | Left alone, with a warning. `compile --strict` makes it an error.        |
| `./build.sh # Pragma: do-not-inline`               | Left alone, on purpose.                                                  |

#### Limitations

- **No `include:` Inlining:** This tool only inlines `.sh` file references. It does not process or merge GitLab's
  `include:` statements for other YAML files.
- **Single Statement Invocations:** The script invocation must be on its own line. Multi-statement lines like
  `echo "hello" && script.sh` are not supported.
- **Comments:** Comments in the source YAML may not be preserved in the final compiled output.
- **Native speedups:** If the optional `rtoml` wheel is unavailable, the portable TOML path remains available.

## How It Compares

- **[gitlab-ci-local](https://github.com/firecow/gitlab-ci-local):** This is an excellent tool for running your entire
  GitLab pipeline in local Docker containers. `bash2yaml` is different—it focuses on the "unit testing" of your Bash
  logic itself, assuming you can and want to execute your scripts on your local machine without the overhead of Docker.
- **GitHub Actions
  ** [GitHub composite actions](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusable-workflows)
  do not have this problem. A shared GitHub action can reference a script in the shared action's repo. A GitHub
  "reusable" workflow is a single yaml file and might suffer from the same problem as Gitlab pipelines.
- **Git Submodules** Build runners will need permissions to clone and git is more complicated to use.
- **Base image holds all bash** You can only have one base image, so if you are using it for bash and yaml, you can't
  use other base images.
- **Trigger remote pipeline** A remote pipeline has access to the shell files in its own repo.

## Project Health & Info

| Metric            | Health                                                                                                                                                                                                            | Metric          | Info                                                                                                                                                                                                            |
|:------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:----------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Tests             | [![Tests](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/build.yml/badge.svg)](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/build.yml)                                  | License         | [![License](https://img.shields.io/github/license/matthewdeanmartin/bash2yaml)](https://raw.githubusercontent.com/matthewdeanmartin/bash2yaml/refs/heads/main/LICENSE)                                      |
| Coverage          |                                                                      | PyPI            | [![PyPI](https://img.shields.io/pypi/v/bash2yaml)](https://pypi.org/project/bash2yaml/)                                                                                                                     |
| Lint / Pre-commit | [![pre-commit.ci status](https://results.pre-commit.ci/badge/github/matthewdeanmartin/bash2yaml/main.svg)](https://results.pre-commit.ci/latest/github/matthewdeanmartin/bash2yaml/main)                      | Python Versions | [![Python Version](https://img.shields.io/pypi/pyversions/bash2yaml)](https://pypi.org/project/bash2yaml/)                                                                                                  |
| Quality Gate      |    | Docs            | [![Docs](https://readthedocs.org/projects/bash2yaml/badge/?version=latest)](https://bash2yaml.readthedocs.io/en/latest/)                                                                                    |
| CI Build          | [![Build](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/build.yml/badge.svg)](https://github.com/matthewdeanmartin/bash2yaml/actions/workflows/build.yml)                                  | Downloads       | [![Downloads](https://static.pepy.tech/personalized-badge/bash2yaml?period=total\&units=international_system\&left_color=grey\&right_color=blue\&left_text=Downloads)](https://pepy.tech/project/bash2yaml) |
| Maintainability   | | Last Commit     | ![Last Commit](https://img.shields.io/github/last-commit/matthewdeanmartin/bash2yaml)                                                                                                                         |

| Category        | Health                                                                                               
|-----------------|------------------------------------------------------------------------------------------------------|
| **Open Issues** | ![GitHub issues](https://img.shields.io/github/issues/matthewdeanmartin/bash2yaml)                 |
| **Stars**       | ![GitHub Repo stars](https://img.shields.io/github/stars/matthewdeanmartin/bash2yaml?style=social) |

## GUI

![bash2yaml compile form with separate source and output directories, dry run, and verbose logging enabled](https://raw.githubusercontent.com/matthewdeanmartin/bash2yaml/main/docs/images/compile-project.png)

## Project Links

- [Homepage](https://matthewdeanmartin.github.io/bash2yaml/)
- [GitHub](https://github.com/matthewdeanmartin/bash2yaml)
- [PyPI](https://pypi.org/project/bash2yaml/)
- [Documentation](https://bash2yaml.readthedocs.io/en/latest/)
- [Bug Tracker](https://github.com/matthewdeanmartin/bash2yaml/issues)
- [Change Log](https://github.com/matthewdeanmartin/bash2yaml/blob/main/CHANGELOG.md)
