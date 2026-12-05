# Design — cli

The cli module is a surface-only feature (AES702 single-subsystem). It exposes
argparse subcommands (`scan`, `fix`, `report`, `doctor`, `issue`, `planner`,
`execute-plan`, `worktree`, `host`, `memory`, `git`, `setup`) that parse
arguments, delegate to the dispatcher or capability agents, and format results.

## Design Decisions

- **No DESIGN-NNN notes.** The module carries one subsystem; per AES702 the
  agent keeps it. There is no design log to maintain.
- **Surface purity.** The cli module imports only from `shared/` (taxonomies,
  utilities, contracts) and from sibling feature modules via their public
  capability agents. It never implements business logic.
- **Exit-code contract.** Every command exits with the code the workspace
  exit-code contract assigns to its outcome (see `modules/shared/FRD.md`).
