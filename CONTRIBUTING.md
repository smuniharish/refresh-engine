# Contributing

Thank you for helping to improve refresh-engine. This guide explains how to set up
a development environment, which checks a change must pass, and how to keep the
documentation, examples, and Agent Skill accurate.

## Development setup

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/smuniharish/refresh-engine.git
cd refresh-engine
uv sync
```

`uv sync` creates a virtual environment, installs the package in editable mode, and
installs the `dev` dependency group, which combines the `test`, `lint`, and `types`
groups. Add `--group docs` to build the documentation.

## Project layout

| Path | Contents |
| --- | --- |
| `src/refresh_engine/` | The package. Every public name is exported from `refresh_engine`; implementation details live in the private `_internal` package. |
| `tests/unit/`, `tests/integration/` | Tests of each module and of complete refreshes. |
| `tests/property/` | Property-based and stateful tests written with Hypothesis. |
| `examples/` | Runnable examples, with their expected output in `examples/output/`. |
| `docs/` | The documentation site, built with Zensical. |
| `benchmarks/` | The benchmark script and recorded results. |
| `scripts/` | Tooling for examples, documentation, diagrams, and distributions. |
| `refresh-engine-skills/` | The Agent Skill and its validation guide. |

## Checks

Continuous integration runs the following checks. Run them before opening a pull
request:

```bash
uv run ruff format --check .
uv run ruff check .
uv run pyrefly check
uv run pytest --cov
uv run python scripts/run_examples.py
uv run --group docs python scripts/render_api_docs.py --check
uv run python scripts/check_docs.py
uv run --group docs zensical build --strict
```

- Tests treat warnings as errors, and coverage must stay at 100% of lines and
  branches. Exclude code from coverage only when it cannot run, such as the body
  of an abstract method.
- Continuous integration runs the Hypothesis tests with more examples. Use the
  same profile locally with `HYPOTHESIS_PROFILE=ci`.
- `examples/11_postgres_state_store.py` runs only when
  `REFRESH_ENGINE_POSTGRES_DSN` is set, for example to
  `postgresql://postgres:postgres@localhost:5432/postgres`.
- After changing an example, regenerate its expected output with
  `uv run python scripts/run_examples.py --update` and review the difference.
- `uv run python scripts/run_examples.py --strict-live` requires every
  external-service example to run instead of skipping it.
- Code blocks in Markdown must compile. Mark a block with `<!-- test -->` to run
  it; a following `text` block holds its exact output.
- `ruff format` also formats the Python blocks in Markdown files. Include example
  files in documentation with the block form of snippets, which ruff leaves
  untouched: a `--8<--` line, the file path, and another `--8<--` line.

Continuous integration tests Python 3.12, 3.13, 3.14, and 3.15 on Linux and
Windows, and validates the built distributions:

```bash
uv build
uv run twine check --strict dist/*
uv run python scripts/validate_distribution.py dist --python 3.12 --python 3.15
```

## Making changes

- Add a test for every behavior change, and a regression test for every fix.
- Keep the public API domain-neutral, typed, and documented with Google-style
  docstrings. New public names must be exported from `refresh_engine` and listed
  in the API reference with an `<!-- api: refresh_engine.Name -->` and
  `<!-- /api -->` marker pair.

## API reference

The pages in `docs/api/` are rendered from the package's docstrings with
[griffe](https://github.com/mkdocstrings/griffe). After changing a docstring, a
signature, or a marker, regenerate them:

```bash
uv run --group docs python scripts/render_api_docs.py
```

Text outside the markers is written by hand and preserved. CI fails when a page
is stale.
- Preserve the guarantees described in the
  [architecture overview](docs/architecture/overview.md), in particular that
  incomplete discoveries never delete anything and that state advances only for
  successful operations.
- Update the guides, examples, Agent Skill, and `CHANGELOG.md` together with the
  behavior they describe.
- When a change affects performance, run the benchmarks before and after it on
  the same machine and include both results.

## Diagrams

Diagrams are written in Mermaid in `docs/assets/diagrams/*.mmd` and committed as
light and dark PNG images. After editing a diagram, render the images with
[Node.js](https://nodejs.org) installed:

```bash
uv run python scripts/render_diagrams.py
```

Rendering also records the source digests in `docs/assets/diagrams/sources.sha256`;
CI fails when a diagram source changes without re-rendering its images.

## Agent Skill

The skill in `refresh-engine-skills/skills/refresh-engine/` must describe the
current public API. After changing the API or the skill, follow
[the skill validation guide](refresh-engine-skills/validation/README.md).

## Releases

Releases and PyPI uploads are performed manually by the maintainer. The release
workflow only verifies and builds distributions after a GitHub release is
published; it does not publish to PyPI.

1. Update the version in `pyproject.toml`, both skills' `metadata.version` and
   version references, and `CHANGELOG.md`. Regenerate `uv.lock`.
2. Merge the release preparation after the required CI checks pass.
3. Build and inspect the distributions:

   ```bash
   uv sync --locked --no-default-groups --group package
   uv build
   uv run --no-sync twine check --strict dist/*
   ```

4. Publish manually with maintainer credentials:

   ```bash
   uv run --no-sync twine upload dist/*
   ```

   Do not put PyPI credentials in the repository. Review the upload and verify
   the published files on PyPI.
5. Create the GitHub release manually with the matching `vX.Y.Z` tag and release
   notes. The release workflow checks the tag and build, then stores the
   distributions as a workflow artifact; it does not upload them to PyPI.

## License

By contributing, you agree that your contributions are licensed under the
[Apache License 2.0](LICENSE).
