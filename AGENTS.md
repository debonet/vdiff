# Repository Guidelines

## Project Status and Organization

The root commands `./vdiff` and `./vmerge` have separate modules in `modules/vdiff/` and `modules/vmerge/`. Both use the file, comparison, and terminal services in `modules/core/`. Each module has its own specs and unit tests. Shared terminal integration tests live in `test/`, and user intent lives in `intent/`. Keep temporary work files in `./tmp/`.

## Build, Test, and Development

Use Python 3.10 or later. Install `pytest` and `pytest-cov` in your development environment and run `make test` from the project root. Run `make spec-coverage` to collect runtime coverage and `make validate` to check the Concord gate. Set `PYTHON` when using a Python interpreter outside your active environment.

## Coding Style and Naming

Use four-space Python indentation and match nearby naming. Keep diff and merge logic independent of curses, and keep the interactive display off stdout when adding merge controls.

## Testing

Use pytest tests named `test_*.py`. Link tests to the Concord statements they prove. Prefer byte-level assertions for merge output and use a pseudoterminal when a test needs to exercise keyboard input or stdout redirection.

## Commits and Pull Requests

Use short, imperative commit subjects, such as `Document local setup`. Fix any failures reported by pre-commit hooks. In a pull request, explain the change and why it is needed, list the checks you ran, and link the relevant issue when available. Include screenshots for visible interface changes.

## Project Workflow

Read @/Users/jsd/@concord/AGENTS.md before any other work; this project uses Concord.
Concord migrations applied through: 2026-12-29

Update specifications before changing code. Get Jeremy De Bonet’s explicit approval before adding IDD.
