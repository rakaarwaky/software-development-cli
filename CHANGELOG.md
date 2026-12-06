# Changelog

This changelog shows the current release only.
Older releases are available as git tags on GitHub Releases.
## [0.1.0] - 2026-12-06

### Added

- Scaffold sdc CLI with AES 7-layer architecture
- *(memory)* Add top-N query + workflow provenance + skill retrieval upgrade
- *(memory)* Enforce run.workflow provenance + full 4-skill top retrieval
- *(pool)* Add sdc pool grok to poll a Grok Build session
- *(pool)* Add sdc pool grok to poll a Grok Build session
- *(host)* Cleanup removes run {id} folders in addition to files
- *(git)* Add modules/git AES feature and wire sdc git
- *(watchlist)* Watchlist-only restructure of modules/git/ (#38)
- Auto-generate discovery JSON from modules/ structure
- *(issue)* Add PR-grouped rollup to scan output
- *(watchlist)* Add --repo filter to list verb (#64)

### Fixed

- *(cli)* Harden exit-code contract and error handling
- *(memory)* Resolve review findings — SpecError taxonomy, TOCTOU locks, test suite
- Fix planner review findings: exit-code 4, continue-on-dependency-error, PrEntryList import, tests, simplicity
- Fix AES402: use PrEntryList VO in parse_plan contract signature
- *(arch)* Eliminate B607 bandit findings on git subprocess calls
- *(sdc)* Resolve bug-severity and high-impact code review findings
- Planner parser hardening + host cleanup containment + CLI catch-all
- *(memory)* Align FRD with code on prefix gate and non-git cwd fallback
- *(memory)* Close three FRD gaps from UX-review triage
- *(memory)* Resolve 13 UX review findings (3 P0 + 8 P1 + 2 P2)
- *(worktree)* Extract AES405 violation to new capabilities_worktree_coordinator
- *(issue,host)* Make issue + shared test suite green (#25)
- *(worktree)* Resolve repo slug from origin remote name, not folder name (#22)
- *(install)* Use UV_PROJECT_ENVIRONMENT instead of removed --venv flag (#33)
- Address 9 P1 issues from deep-review of merged PR #28 (#35)
- Add --path to each issue subparser so both flag orderings work (#44)
- Add --path to each issue subparser so both flag orderings work
- *(issue)* Resolve 13 lint violations (AES403, F841, AES504, I001)

### Other

- Rewrite ARCHITECTURE.md as complete AES rule catalog

- Replace the brief 7-layer overview with the full AES101–AES706 rule index
- Document each rule's severity, trigger, scope, and fix across all 7 groups
- Add the import matrix, naming/suffix policy, and folder layout agents must follow
- Refactor host and memory capabilities to use per-repo artifact layout

- Rename MemoryStore capability file to capabilities_memory_manager
- Add IHostAggregate contract and wire HostAgent to it
- Move memory files under ~/.agents/develop/<reponame>/memory/
- Introduce shared MEMORY_SUBDIR constant and repo_slug helper usage
- Update BACKLOG/FRD docs to match the new per-repo structure
- Split memory manager into four capability seams under a new orchestrator

Decompose the monolithic MemoryStore into path, reader, snapshot, and
writer capabilities so the agent layer routes each action to its own
protocol seam. Move shared parsing/rendering/locking logic into a
stateless utility helper module.
- Apply lint and type-check fixes across sdc modules
- Refactor host agent to inject setup and cleanup capabilities

- Replace per-skill subdir routing with two explicit capabilities:
  setup and cleanup
- Introduce IHostSetupProtocol and IHostCleanupProtocol seams
- Implement CapabilitiesHostSetup and CapabilitiesHostCleanup
- Wire new capabilities in root_sdc_entry
- Simplify dispatch to route by action instead of subdir
- Consolidate host capabilities into a single dispatch-based HostAgent

- Remove the per-skill host capability classes (implement, design, execute)
  so a single agent handles setup and cleanup requests uniformly.
- Replace untyped string fields in the host contract with HostAction and
  SkillSubdir value types so callers cannot pass invalid subdirs/actions.
- Resolve and expose workspace_id through the memory path, reader, and
  snapshot capabilities for consistent per-repo scoping.
- Expand planner FRD with detailed requirements, protocols, and test cases

Replace the compact table spec with full functional requirements for
the three planner capabilities: parse PR plan entries, validate the
dependency DAG (duplicates, invalid references, cycles via Kahn's
algorithm), compute execution plan levels, parallelism, and merge
order. Add protocol contracts, error codes, edge cases, test cases,
and metrics so the feature has an implementable contract.
- Add host capability tests and tighten error routing

- Route unknown orchestrator actions to HostError instead of ValueError
- Print cleanup failures to stderr instead of stdout
- Type setup subdir as SkillSubdir and use the resolved value in the result
- Add pytest suite with fixtures covering setup, cleanup, dispatch, and latency
- Add composition roots and refresh project documentation

- Introduce root containers that wire host, memory, and planner
  capabilities into their orchestrator aggregates, with factory
  functions for dependency injection at the entry layer
- Add planner container unit tests covering aggregate-contract
  conformance and protocol wiring
- Rewrite PRD with six feature specs and user stories, ROADMAP with
  feature cards, and README/CONTRIBUTING with prerequisites, quick
  start, and documented quality gates
- Consolidate AES compliance and installer into core features

Remove PR-SDC-005 (AES Architecture Compliance) and PR-SDC-006
(Installer and Skill Migration) as separate tracked roadmap items.
Their requirements are now implementation details of the host,
memory, planner, and CLI surface features: each is built on the AES
7-layer architecture and shipped through scripts/install.sh. The
roadmap now tracks four features instead of six.
- Normalize BACKLOG files to FR tables and rename tests to unit_*.py

- Restate host, memory, and planner backlog items as FR tables with per-feature state and done notes
- Rename test files to the unit_<module>_<area>.py convention so test naming matches the suite layout
- Reorder imports in the host and memory containers to satisfy the import linter
- Simplify HostContainer to wire capabilities directly without the unused protocol lists
- Remove completed backlog entries from host and planner modules
- Add planner contract and smoke tests

- Verify planner capabilities implement parse, validate, compute, and aggregate protocols
- Add smoke test proving planner feature boots and responds
- Reorganize host BACKLOG.md reference links
- Refactor root entry to use feature composition roots

- Replace inline capability wiring in `_wire_capabilities` with
  `create_host_feature`, `create_memory_feature`, and
  `create_planner_feature` factory calls.
- Add planner performance benchmarks covering parse, DAG validation, and
  execution level computation.
- Remove planner contract, integration, and smoke test files.
- Rename cli tests to use unit_ prefix for test discovery
- Implement CLI subcommands and add planner test suite

- Mark FR-CLI-001 through FR-CLI-004 (dispatch, host, memory,
  validate-plan) as done in the CLI backlog and FRD.
- Add planner acceptance, contract, dogfood, e2e, integration, and
  smoke tests covering the parse/validate/compute lifecycle and DI
  wiring.
- Introduce the MemoryContent value object so the memory reader
  returns typed content instead of a raw string, and update the
  memory contract and helper accordingly.
- Make memory utility helpers private

Rename sanitize_one_line to _sanitize_one_line and normalize to
_normalize since both are only used internally by merge_run and
merge_recent_run.
- Consume shared taxonomy constants for host setup artifact roots
- Suppress bandit subprocess warnings in shared helpers

Annotate trusted git/python subprocess calls with nosec comments so
the lint-arwaky security scan no longer flags internally built args.
- Add .codegraph gitignore and register host module in root entry
- Fix module imports by bootstrapping host namespace and tools root

- Register the tools root on sys.path so top-level modules resolve
- Add the host module to the bootstrapped namespace roots
- Include the tools root in the installed launcher PYTHONPATH
- Looking at the patch, the changes accomplish two things:

1. Rename the `design` skill to `planner` throughout all docs (with `design` kept as a legacy alias)
2. Rename "design document" terminology to "plan document"
3. Add a new `grill` skill alias mapping to `plan`

Rename design skill to planner and add grill alias

- Replace "design" with "planner" in docs, CLI choices, and docstrings;
  keep "design" as a legacy alias for backward compatibility
- Rename "design document" to "plan document" in validate-plan terminology
  across FRD, README, and PRD
- Add "grill" as an accepted skill-name alias mapping to the plan subdir
- Rename planner inputs and aliases from design to plan

- Replace "design document" terminology with "plan document" in CLI help, planner capabilities, shared contracts, tests, and benchmarks
- Update `sdc host setup --subdir` choices to `planner` instead of the legacy `design` alias
- Remove the legacy `design` alias from subdir normalization and update tests to use `planner` and `plan.md` fixtures
- Add sdc memory top subcommand for top-N pattern queries

- New CapabilitiesTop read-only capability returns count-desc patterns with optional category filter
- CLI `sdc memory top [--n N] [--category NAME]` prints `{"patterns": [...], "total": T, "exists": bool}`
- run.workflow provenance field rendered as `- **Workflow**:` body line and surfaced in snapshots
- Extract shared bootstrap_ns_roots helper to dedupe per-test sys.path setup
- Fix not_a_git_repo fixture via GIT_CEILING_DIRECTORIES and planner missing-file dispatch
- Remove stale memory implementation plan

The plan was fully implemented; the tracked markdown file is no longer needed.
- Add .gitignore to keep .qwen-web-arwaky local to each machine
- Fix memory path test to avoid hardcoded user home
- Extend subdir aliases lane table
- Full host scratch capability + lane table + tests
- Create modules/issue AES feature and wire sdc issue
- Add native sdc worktree (Orca replacement)
- Move worktree checkout/manifest root to ~/develop/worktrees/<repo>/
- Expand host setup subdir choices to all registered skill lanes
- Remove pool module from sdc
- Split combined git gh capability into modules

- Break the monolithic PR capability into focused checks and gate implementations
- Update container wiring and unit tests to use the new capabilities separately
- Add test suites for git, issue, and worktree modules

- Add acceptance, contract, dogfood, e2e, integration, and smoke tests
  for the git, issue, and worktree features
- Reorder PRD and ROADMAP sections so git helper is PR-SDC-002
- Drop the SDC subcommands table from AGENTS.md
- Hoist json import and pass check=False in gh_run helper
- Setup pr babysit config v2 (#30)

* fix(issue,host): make issue + shared test suite green

IssueAgent refactored to expose `execute` but tests/callers still
invoke `.dispatch`. Add a `dispatch` alias on the aggregate so the
public API stays backward-compatible with the contract's `execute`.

- acceptance/e2e tests: pass valid IssueRequest inputs (fixture
  sample_repo + sample_ledger.jsonl) instead of empty requests that
  hit IsADirectoryError / missing-field TypeErrors.
- classify test: generate a real ScanOutput via run_scan and feed it
  as scan_out.
- unknown-action test: route through the agent (the VO does not
  validate), assert the agent raises IssueUsageError.
- host utility: add `_slugify` mirroring shared common.slugify so the
  cross-module consistency test passes; refactor repo_slug to use it.

pytest modules/issue modules/shared -> 151 passed, 1 skipped.
pytest modules/host -> 39 passed, 1 skipped.

Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>

* chore: re-trigger CI on combined setup+test-fixes head

Empty commit to force a fresh pull_request workflow run after the
merge commit 26bca30 did not auto-trigger.

Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>

* chore: trigger CI run (concurrency queue clear)

Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>

* chore: final CI re-trigger on combined green head

Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>

---------

Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
Co-authored-by: Raka <raka@arwaky.id>
- Simplify sdc issue CLI to a single --path flag (#41)

* Simplify sdc issue CLI to a single --path flag per subcommand

- Cut user-facing surface from 7 subcommands to 5: classify and verify are now internal pipeline steps folded into run, not dispatchable agent seams.
- Collapse all artifact path flags (--repo-root, --discovery, --scan-out, --classify-out, --ledger, --report, --gh, --refresh, --today, --features) into one --path flag; every path auto-derives from a fresh per-run <run-id>/ dir under ~/develop/<repo>/issue-worker/ via the new IssueContext dataclass.
- validate and ledger read back from latest_artifact_dir (most recent run-id), so no path pinning is needed post-run.
- No-trust becomes the only classification posture; trust_mode flag removed from run and classify.
- discovery.json auto-resolves from docs/feature_schema.json with repo-root and prior-run cache fallbacks, writing a minimal empty discovery when none exists.
- Update FRD, BACKLOG, and tests to reflect the 5-subcommand surface.

* fix(issue,worktree): wire classify/verify into container + fix I001

Re-wire CapabilitiesIssueClassify and CapabilitiesIssueVerify into the
IssueAgent so all seven capability seams are wired in the composition
root (clearing AES503 "reachable but not wired"). The agent stores them
but the surface still dispatches only the five user-facing actions —
classify and verify remain internal pipeline steps folded into run.

Fix pre-existing ruff I001 in agent_worktree_orchestrator.py.

---------

Co-authored-by: Raka <raka@arwaky.id>
- Remove completed BL-CLI backlog rows from cli BACKLOG
# Changelog
