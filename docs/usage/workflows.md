# Workflow

## decompileding

bash2yaml decompileding is not necessarily opinionated.

- Decompile your `.gitlab-ci.yml` or other template with `bash2yaml decompile`
- Open in your IDE for syntax highlighting
- Lint with shellcheck
- Find bugs and edit your original yaml to fix via copy-paste.
- Delete the decompiled bash

Round trip decompile-compile is not guaranteed, yaml is too quirky.

## Compiling

bash2yaml compilation is a somewhat opinionated workflow and make the most sense when you are using a centralized
repo for your gitlab templates.

## Repo setup

- Create each of your other repos, e.g.
    - Infrastructure as code
    - Services/Data tier
    - User interface

Each of these will need builds scripts, eg.

- Quality gates
- Compilation and packaging
- Deployment to some environment

To validate your scripts you can run them locally or run them in a pipeline.

This works fine until you have scripts that are duplicated across each of your repos.

- Create a centralized template repo
- Update each repo to reference the centralized repo

Now each bash script will be resolved relative to the executing pipeline. So all the bash needs to be inlined.

As soon as you inline all your bash, you lose almost all tooling for bash.

## Converting pre-existing yaml

- Decompile existing yaml templates to bash and yaml
- Update bash so it can run locally and on your build server
- Validate bash with shellcheck, etc.

## Compilation

- Generate compiled
- Add precommit hook so it is compiled each time you attempt to commit

## Using your new scripts

- Reference from other repos with `include:` as per usual

## Testing in another repo

Centralized scripts no longer sit next to the code they act on. A script that compiles Java can only be tested where
there is Java to compile.

So compile straight into a local checkout of a repo that uses the template:

```bash
bash2yaml compile --in src --out ../other-repo --in-place --no-hash
```

- `--in-place` allows an output directory that already has other files in it. Without it, compile halts.
- `--no-hash` overwrites the existing pipeline file and leaves no `.bash2yaml` folder behind.

Then, in the other repo:

1. Look at the change with `git diff`.
1. Push it on a branch to run the real pipeline, or run the scripts from there by path, such as
   `bash ../templates/src/build.sh`.
1. Fix bugs **in the central repo** and compile again. Changes only ever flow one way, so there is nothing to merge back.
1. Undo with `git restore .` when you are done.

Start from a clean checkout, because compile overwrites the pipeline files there.

In the GUI, tick **Output is another repo** on the Compile tab.

For several repos, use a loop:

```bash
for repo in ../orders ../billing ../web; do
  bash2yaml compile --in src --out "$repo" --in-place --no-hash
done
```

This replaces `map-deploy`, `commit-map` and `copy2local`, which were removed in 2.0.

## On the build server

Commit the compiled YAML together with `<out>/.bash2yaml/`, then have the build server check them:

```bash
pip install bash2yaml
bash2yaml verify --in src --out compiled
```

This needs no extras. See [`verify`](commands.md#command-verify).

## What could go wrong?

- Compile automatically detects unexpected changes in the generated code.
- People could edit the compiled code, use `detect-drift` to find that
- People could edit the compiled code and you delete it all to recompile. Use `clean` to do a careful clean and detect
  changes.
