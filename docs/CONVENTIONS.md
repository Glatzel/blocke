# Documentation Conventions

This guide defines where **blocke** documentation belongs and how new files should be named and structured.

## Structure

Repo-wide documentation is organized by purpose under `docs/`:

| Folder | Use for |
| --- | --- |
| `architecture/` | Current repository boundaries, workspace contracts, and CI flow. |
| `reference/` | Canonical hardware, EDA, CAD, and shared-library references. |
| `roadmaps/` | Living multi-phase roadmaps across drivers and hardware projects. |
| `plans/` | Active per-work implementation plans. |
| `archive/` | Completed or paused plans, historical records, and superseded reports. |
| `decisions/` | Architecture decision records (ADRs), if the project starts using them. |

Prefer an existing folder over creating a new one, and do not add a new top-level topic for a single document unless it defines a durable documentation category. Archive moves preserve the original relative path below `archive/`.

Project-specific hardware guides (BOMs, pinouts, bring-up notes, assembly guides) stay under `<project>/docs/` (for example `hygrothermograph-calendar/docs/` and `bike-speedometer/docs/`).

## Naming

- Use lowercase ASCII kebab-case for files and folders.
- Use descriptive names such as `hardware-design.md`, not `new`, `final`, `misc`, or `temp`.
- Do not put dates or version numbers in ordinary filenames.
- Name ADRs `0001-title.md` under `decisions/`.
- `README.md`, `CONVENTIONS.md`, and `archive/` are intentional exceptions.
- Keep filenames aligned with the document's H1 and purpose.

## Document shape

Every Markdown document starts with exactly one H1 followed by one sentence that summarizes its purpose. Additional detail belongs under level-two sections.

Use relative Markdown links for repository documentation, and keep documents compliant with `.markdownlint.json` and `typos.toml`.

## Where new documents belong

| New document | Location |
| --- | --- |
| Workspace boundaries, driver/firmware contracts, or CI flow | `docs/architecture/` |
| Cross-project EDA, CAD, or assembly reference | `docs/reference/` |
| Living multi-phase driver or project roadmap | `docs/roadmaps/` |
| Active implementation plan | `docs/plans/` |
| Architecture decision record | `docs/decisions/` |
| Completed, paused, or superseded plan or design | `docs/archive/` |
| Project-specific BOM, assembly, pinout, or bring-up guide | `<project>/docs/` |

## Archive policy

Archive completed, paused, or superseded plans instead of deleting them. Archived material preserves engineering history but is not authoritative for new work. Index archived files in [archive/README.md](archive/README.md) and describe their status clearly.

## Terminology

Use consistent terms across code, docs, BOMs, and CAD notes:

| Concept | Use | Notes |
| --- | --- | --- |
| Host-testable driver crates | `no_std` (+ `alloc` via `mischief-api`) | Built on `embedded-hal` v1.0 / `embedded-hal-async` v1.0. |
| Blocking vs async driver API | Sync / `async` | Mutually exclusive via `#[cfg(feature = "async")]`. |
| Logging/formatting on MCU | `defmt` | Manual `defmt::Format` using `defmt::Debug2Format(kind)` for `ErrorKind`. |
| PCB & schematic design | KiCad 10 | Plain-text `.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `.kicad_sym`, `.kicad_mod`. |
| Parametric 3D enclosure | SolidCraft | Plain-text `.json` designs validated via `solidcraft` CLI. |
| Stocked part identifiers | LCSC `C#` | Tracked in [parts/lcsc-bom.csv](../parts/lcsc-bom.csv). |
