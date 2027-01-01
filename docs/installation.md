# Installation

Requires **Python 3.11 or newer**.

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

To use it as a library, install the extra that your code needs, usually `bash2yaml[core]`.

## Executing

CLI usage

```bash
bash2yaml
b2gl # short alias
```

GUI usage

```bash
bash2yaml-gui
b2gl-gui # short alias
```

Terminal interactive usage (menu, question and answer)

```bash
bash2yaml-interactive
b2gl-interactive
```
