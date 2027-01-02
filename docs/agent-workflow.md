# Agent Workflow

This guide documents day-to-day branching, planning, validation, and handoff rules for coding agents working in **blocke**. The root [AGENTS.md](../AGENTS.md) remains authoritative.

## Branching and worktrees

- Start from current `main` with one request per branch: `feat/<slug>`, `fix/<slug>`, `chore/<slug>`, or `docs/<slug>`.
- Keep PR titles compliant with Conventional Commits (`.github/semantic.yml`).
- Create temporary git worktrees inside `.worktree/` (gitignored), and remove them when the task is done.

## Plans and roadmaps

- Plan nontrivial work (multi-file changes, new drivers, PCB/enclosure spins, or design decisions) under `docs/plans/<type>-<slug>.md`.
- Every plan should include: `Goal`, `Scope`, `Task checklist`, `Files expected to change`, `Validation`, and `Decisions and notes`.
- Keep active plans current while work is open, and archive them under `docs/archive/plans/` once merged or paused.
- Keep living multi-phase roadmaps under `docs/roadmaps/`.

## Validation

Run driver checks from `driver/`:

```bash
cargo +nightly fmt --check
cargo +stable clippy --workspace --no-deps -- -D warnings
cargo +stable clippy --workspace --features async --no-deps -- -D warnings
cargo +stable clippy --workspace --all-targets --features defmt -- -D warnings
cargo nextest run --workspace
cargo nextest run --workspace --features async
```

Run firmware checks from `esp32-c3/`:

```bash
cargo clippy --workspace -- -D warnings
cargo build --workspace
cargo build --workspace --release
```

Run SolidCraft model validation from the repository root:

```bash
python3 scripts/update_solidcraft.py --validate model
```

Run shared KiCad library regeneration and ERC verification:

```bash
pixi run --manifest-path hygrothermograph-calendar/pixi.toml python eda-lib/scripts/build_lib.py
```

### Python script layout

- Place importable Python library modules under `python/` (for example `eda-lib/python/blocke_eda/`) with NumPy-style docstrings verified by `numpydoc`.
- Place standalone CLI scripts under `scripts/` (for example `eda-lib/scripts/build_lib.py`, `hygrothermograph-calendar/scripts/build_eda.py`) so `lefthook`'s `numpydoc` hook skips them (`exclude: ["**/scripts/**"]`).

## CAD and PCB verification policy

- **No visual checks unless explicitly requested or permitted by the user:** Do not run `solidcraft snapshot`, render or open PCB/CAD PNG screenshots, or perform image-based inspections.
- Use deterministic programmatic verification instead (`solidcraft eval`, `inspect.interference`, `kicad-cli sch erc`, `kicad-cli pcb drc`, netlist equivalence, footprint/pinout/polarity scripts).

## Formatting and synced template configs

Several config files are synchronized from `Glatzel/template` or enforced by `lefthook`:

- Avoid ad-hoc edits to `.github/workflows/ci-lefthook.yml`, `.markdownlint.json`, `tombi.toml`, `typos.toml`, and `driver/rustfmt.toml`.
- Keep `Cargo.toml` dependencies sorted alphabetically (`tombi.toml`).
- Check `git status --short` after running Cargo commands so unintended `Cargo.lock` drift does not break `lefthook`.

## Where to look

- Repository overview: [architecture/overview.md](architecture/overview.md)
- Hardware & EDA design reference: [reference/hardware-design.md](reference/hardware-design.md)
- Roadmaps: [roadmaps/](roadmaps/)
- Active plans: [plans/](plans/)
- Archive: [archive/README.md](archive/README.md)
- Documentation conventions: [CONVENTIONS.md](CONVENTIONS.md)
