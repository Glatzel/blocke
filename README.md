# blocke

[![CI](https://github.com/Glatzel/blocke/actions/workflows/ci.yml/badge.svg)](https://github.com/Glatzel/blocke/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/Glatzel/blocke/graph/badge.svg?token=NLTQSALvc9)](https://codecov.io/gh/Glatzel/blocke)

**blocke** is a playground for embedded systems development in Rust, organized into reusable `no_std` hardware drivers and ESP32-C3 firmware crates.

## Workspaces

| Workspace | Target | Description | Docs |
| :--- | :--- | :--- | :--- |
| `driver/` | Host / `no_std` | Reusable `embedded-hal` v1.0 sync & async drivers | [driver/README.md](driver/README.md) |
| `esp32-c3/` | `riscv32imc-unknown-none-elf` | ESP32-C3 firmware apps and hardware examples | [esp32-c3/README.md](esp32-c3/README.md) |

## Quickstart

Test and lint all drivers on the host:

```bash
cd driver
cargo nextest run --workspace
cargo nextest run --workspace --features async
```

Build the ESP32-C3 firmware workspace:

```bash
cd esp32-c3
cargo build --workspace
```

## Documentation

- [Documentation Index](docs/README.md) — Navigation entry point for the whole repository.
- [Architecture Overview](docs/architecture/overview.md) — Workspaces, shared hardware libraries, and CI flow.
- [Roadmaps](docs/roadmaps/) — Living roadmaps for drivers and hardware projects.
- [Agent Workflow](docs/agent-workflow.md) — Branching, planning, validation commands, and conventions.
