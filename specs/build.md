# Build and checks

`make test` runs the Python test suite, and `make test ARGS=...` passes additional pytest arguments through to that suite.

`make spec-coverage` and `make validate` call the global Concord commands from the project root. Both accept command-line arguments through `ARGS`.
