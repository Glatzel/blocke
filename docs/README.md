# Documentation

This index is the entry point for **blocke** architecture, workflow, reference, roadmap, and planning documentation.

## How to navigate

- Read [architecture/overview.md](architecture/overview.md) first for repository layout, workspace boundaries, and build/test flows.
- Read [reference/hardware-design.md](reference/hardware-design.md) before designing PCBs, selecting components, or modifying SolidCraft enclosures.
- Use `roadmaps/` for living multi-phase driver and hardware project roadmaps.
- Use `plans/` for active implementation plans covering open work.
- Use [archive/README.md](archive/README.md) for completed or paused plans and historical records.
- Follow [CONVENTIONS.md](CONVENTIONS.md) when adding or moving documentation.

## Folder guide

| Folder | Contents |
| --- | --- |
| `architecture/` | Current repository boundaries, workspace contracts, and CI flow. |
| `reference/` | Canonical hardware, EDA, CAD, and shared-library references. |
| `roadmaps/` | Living multi-phase roadmaps for drivers and hardware projects. |
| `plans/` | Active implementation plans for open work. |
| `archive/` | Completed or paused plans and historical evidence. |

## Architecture

| Document | Summary |
| --- | --- |
| [Architecture Overview](architecture/overview.md) | Repository layout, Cargo workspaces, shared hardware libraries, and CI checks. |

## Roadmaps

| Document | Summary |
| --- | --- |
| [Driver Roadmap](roadmaps/drivers.md) | Shipped and planned host-testable `no_std` drivers under `driver/crates/`. |
| [Hardware Projects Roadmap](roadmaps/hardware-projects.md) | Status and next steps across `hygrothermograph`, `hygrothermograph-calendar`, `eda-lib`, and paused `bike-speedometer`. |

## Active plans

| Document | Summary |
| --- | --- |
| [hygrothermograph-calendar](plans/feat-hygrothermograph-calendar.md) | End-to-end SSD1680 driver, UI SVGs, v8.1 KiCad PCB, 4 mm acrylic enclosure, firmware, and shared `eda-lib/`. |

See [archive/README.md](archive/README.md) for historical and paused plans.

## Reference

| Document | Summary |
| --- | --- |
| [Reference Index](reference/README.md) | Entry point for repo-wide and per-project hardware references. |
| [Hardware Design Reference](reference/hardware-design.md) | Reference-first EDA, MCU policy, DIY parts library, deterministic verification, and Python layout rules. |

## Documentation conventions

| Document | Summary |
| --- | --- |
| [Documentation Conventions](CONVENTIONS.md) | Document locations, naming, structure, archive policy, and terminology. |
| [Agent Workflow](agent-workflow.md) | Branching, worktrees, planning, validation commands, and handoff rules. |
