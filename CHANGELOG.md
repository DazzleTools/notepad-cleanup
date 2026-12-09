# Changelog

All notable changes to notepad-cleanup will be documented in this file.

## [0.2.7] - 2026-12-08

### Fixed
- **`organize` failed whenever `claude` on PATH was a `.cmd` or `.bat` wrapper.** The organize prompt was passed as a multi-line command-line argument, and `cmd.exe` ends a command line at the first newline -- so behind a wrapper, Claude received only the prompt's first sentence, replied that it had been given no task, and organize reported "Could not parse organization plan". The prompt is now sent on stdin, which passes through any wrapper intact and has no command-line length limit. Running `claude.exe` directly was never affected
- **Timeout and Ctrl+C now stop Claude itself.** Behind a wrapper, Claude runs as a grandchild of the process organize starts; organize killed only the wrapper, so a cancelled run left Claude working in the background, and the 10-minute timeout did not actually bound the wait. Cancellation and timeout now terminate the whole process tree
- The commands printed for running organize by hand (`--dry-run`, `--backend prompt-only`, or when the Claude CLI is not found) used bash-only `$(cat ...)` syntax. They are now given for cmd, PowerShell and bash, each feeding the prompt on stdin, and print as single unbroken lines so they copy cleanly

### Changed
- `_organize_log.txt` now begins with the Claude CLI path that ran and how the prompt was delivered, so a launcher problem is visible from the log alone

## [0.2.6] - 2026-08-20

### Fixed
- **Extraction no longer writes doubled carriage returns (#17).** Every version
  before 0.2.6 saved every line of every tab as `\r\r\n`: the text arrived from
  the Notepad control with Windows line endings and a text-mode file write
  translated them a second time. Affected files render double-spaced in most
  editors and never match clean copies of the same note in `compare`. Text is
  now normalized to `\n` internally at the extraction boundary and written
  explicitly as `\r\n` -- extraction output is byte-identical to what Notepad
  itself saves (verified byte-for-byte against a real Notepad save)
- Sessions created before 0.2.6 remain corrupted on disk -- deliberately no
  special-case hashing was added to paper over them. See `docs/archive-repair.md`
  for symptoms and the manual fix; a `repair --line-endings` command is planned (#18)
- **Near-match results reported the wrong session.** The `Session:` line under a
  near-match could name a different session than the canonical path shown above
  it (it came from an arbitrary copy, not the chosen one). Both now describe the
  same file
- **Canonical selection is deterministic on creation-time ties.** When multiple
  copies of the same content share a creation timestamp, the winner was decided
  by filesystem enumeration order -- potentially a different "original" on a
  different machine. Ties now break by path, so the same content always resolves
  to the same canonical file

### Changed
- **`compare` fuzzy matching is dramatically faster.** Candidate files are read
  once per run instead of once per file-pair, and two exact pre-filters skip
  pairs whose character difference provably exceeds the threshold before the
  expensive comparison runs. Match results are identical by construction --
  verified against the previous implementation on a real 783-file archive
  (same matches, ~9.5 minutes down to ~2 seconds). The comparison progress
  status now shows five pipeline stages instead of four
- Manifest `chars` counts no longer include carriage returns (they count the
  text as you'd see it, not its on-disk encoding)
- The hash cache file is now versioned; caches written by older versions are
  discarded and rebuilt automatically on the next run (a one-time re-hash)

### Added
- `docs/archive-repair.md` -- the pre-0.2.6 line-ending corruption: what
  happened, how to recognize it, and how to fix old sessions
- `docs/fuzzy-matching.md` -- new sections on the exact candidate pre-filters
  and on why the comparison must keep `autojunk=False`

## [0.2.5] - 2026-07-26

### Fixed
- **`organize` no longer silently overwrites files when two get the same name.**
  `execute_plan()` computed the destination path with no existence check and used
  `shutil.copy2()`, which overwrites. When the AI plan assigned the same
  `category` + `new_name` to two different files, only one survived on disk --
  while `stats["copied"]` counted both and `_summary.md` reported both as
  organized successfully. Silent data loss with a success report
- Colliding destinations are now de-collided (`name.txt` -> `name-2.txt`), keeping
  every file, and each rename is reported in three places: the summary counts, a
  dedicated "Renamed to avoid collisions" section, and the per-file mapping.
  Policy is auto-rename and report -- never silent, and never abort a whole run
  over a name clash, because the invariant that matters is *no file is lost*
- Collision tracking is scoped to a single run, so re-running `organize` still
  overwrites its own previous output rather than accumulating `-2`, `-3` copies

### Added
- `validate_plan(plan, base_dir, expected_sources=None)` -- checks a plan before
  any file is touched: sources must exist, no source may appear twice, every
  expected source must be present, and duplicate destinations are flagged.
  `organize` now refuses to run when a plan would lose or mis-file content
- `stats["renamed"]` counts collision renames, surfaced in the CLI output
- Uniqueness rules in `prompts/organize.md`: every `category` + `new_name` pair
  must be unique, and similar files must be distinguished by content rather than
  by numeric suffix. The prompt previously had no uniqueness requirement at all

### Tests
- `tests/test_organize_collisions.py` -- first automated regression suite in
  `tests/` (previously only `tests/one-offs/` POC scripts existed):
  - `test_colliding_names_do_not_lose_content`: reproduces the defect; two
    entries sharing a destination must yield two files with both contents
  - `test_collision_rename_is_reported`: renames must appear in the summary
  - `test_collision_across_categories_is_not_a_collision`: same filename in
    different categories is legitimate and must not be renamed
  - `test_extension_preserved_when_de_colliding`: `script.py` -> `script-2.py`
  - `test_many_collisions_all_survive`: 12-way collision keeps all 12 files
  - `test_case_only_difference_collides_on_windows`: `Notes.txt` vs `notes.txt`
    collide on a case-insensitive filesystem; both must survive
  - `test_rerun_does_not_accumulate_duplicates`: idempotency guard -- a second
    `organize` run must overwrite its own output, not create `-2` copies
  - `test_rename_counter_is_reported_in_stats`: `stats['renamed']` is accurate
  - `test_validate_plan_*`: duplicate, missing, and nonexistent sources
  - no-regression guards on the ordinary non-colliding path
  - suite total: 14 new tests; **50 passed** overall (was 36)

## [0.2.4] - 2026-04-10

### Fixed
- **`compare` now finds new-format `nc-*` session folders** (#14). Since v0.2.2,
  `extract` saves sessions using the `nc-YYYY-MM-DD__hh-mm-ss` naming format,
  but session discovery still only matched the legacy `notepad-cleanup-*` pattern.
  As a result, any `nc-*` folders in search directories were silently skipped
  during compare, leading to missed duplicates
- `find_session_dirs()` now iterates both patterns (`notepad-cleanup-*` and `nc-*`)
  and validates each candidate by checking for `manifest.json`. This rejects false
  positives like `nc-backups`, `nc-scratch`, or any folder starting with `nc-`
  that isn't a real extraction
- `_get_session_dir()` helper now matches both formats when walking up from a file

### Changed
- `DEFAULT_SESSION_PATTERN` (single) is now `DEFAULT_SESSION_PATTERNS` (list).
  The singular constant is kept for backward compatibility
- Test helper `make_session()` now creates a `manifest.json` marker so test
  fixtures match the validation logic

### Tests
- `test_find_sessions_both_formats`: verifies both old and new formats discovered
- `test_find_sessions_rejects_false_positives`: verifies `nc-backups` and similar
  folders without `manifest.json` are not treated as sessions

## [0.2.3] - 2026-03-16

### Added
- **Link-aware organize**: `organize` now creates symlinks in `organized/` for
  dedup-linked files instead of copying data. Preserves the connection network
  so linked files point back to their canonical provenance root. Fallback chain:
  symlink -> hardlink -> dazzlelink -> copy
- **`links` command** with `separate` and `join` actions:
  - `links separate --last`: moves symlinked files from `organized/` into
    `organized-links/` preserving category structure. Shows only new files
  - `links join --last`: moves them back, restoring the full collection
  - Both support `--dry-run` and `--dir-name` for custom directory names
- **Organized link manifest** (`organized/_organized_links.json`): tracks which
  files in `organized/` are symlinks vs copies for reliable detection
- **Previous session reference** in AI prompt: when linked files exist, Claude
  receives a reference section with category names from previous sessions for
  naming consistency
- `load_link_manifest()` and `get_linked_paths()` in dedup.py as shared data
  layer for link-aware operations

### Changed
- `execute_plan()` now accepts `linked_paths` parameter; checks each file
  against the dedup link manifest before deciding to copy or symlink
- `generate_prompt()` now accepts `linked_paths` for reference section
- Organize summary shows separate counts for copied vs linked files
- Prompt template (`organize.md`) gains `{skip_section}` and
  `{reference_section}` template variables

## [0.2.2] - 2026-03-16

### Added
- docs/parameters.md: full command reference with all options, flags, and examples
- docs/install.md: installation guide (pip, venv, source, Claude CLI)
- Backfill script for ghtraf daily history (tests/one-offs/backfill_ghtraf_history.py)

### Changed
- README slimmed down: moved per-command details to docs/parameters.md, installation
  details to docs/install.md. Kept How It Works, Output Structure, and Features
- Restored tree-style output structure with visual hierarchy indicators

## [0.2.1] - 2026-03-16

### Added
- GitHub Traffic Tracker (ghtraf): badge gists, archive gist, traffic-badges
  workflow with CI trigger, stats dashboard at docs/stats/
- PyPI publishing via Trusted Publisher (OIDC): publish.yml workflow triggers
  on GitHub Release, builds and uploads automatically
- pyproject.toml (modern Python packaging metadata, replaces setup.py as primary)
- README badges: PyPI version, Release Date, Installs (via ghtraf endpoint)

### Changed
- setup.py updated with long_description, project_urls, additional classifiers
- README updated with v0.2.0 features, new workflow section, links to docs

## [0.2.0] - 2026-03-16

### Added
- **Deduplication system** (`compare` command): detect exact and near-duplicate files
  across historical extraction sessions before organizing with AI
  - Heuristic fuzzy matching with log-quadratic threshold curve (3.5% fit error
    across anchor points). See `docs/fuzzy-matching.md` for derivation
  - Configurable fuzzy modes: `--fuzzy small` (default, <50KB), `--fuzzy all`,
    `--fuzzy "lte 100KB"`, `--no-fuzzy`
  - Progress bar with per-file and per-candidate detail showing fuzzy pipeline
    stage (`[vs: filename [chk:4]]`)
  - Hash caching for fast repeat scans (mtime + size invalidation)
  - Compare results caching (`_compare_results.json`) with staleness detection
  - Historical session indexing: prefers `organized/` files over raw `window*/`
    when both exist; only indexes known text file extensions
- **Filesystem linking** (`--link` flag on `compare`): replace duplicates with
  hardlinks, symlinks, or DazzleLink JSON descriptors
  - Auto-detect best strategy per platform (`--link auto`)
  - Backup originals as `.orig` before linking
  - Confirmation prompt before modifying files
  - Link manifest (`_dedup_links.json`) tracks all operations
- **Diff script generation**: `compare` auto-generates `_compare_diffs.cmd`
  (Windows) / `_compare_diffs.sh` (Unix) to spot-check each matched pair in
  Beyond Compare, WinMerge, VS Code, or other configured diff tool
- **`diff` command**: find and launch the generated diff script (`diff --last`)
- **Configuration system** (`config` command, `~/.notepad-cleanup.json`):
  - Unified folder registry with `...` notation (`...` = output, `...1`/`...2` =
    other folders, `...-1`/`...-2` = recent extractions MRU)
  - `ConfigManager` class in dedicated `config.py` module
  - `config show`, `config add`, `config remove`, `config set`, `config unset`
  - Folder roles: output and search are independent assignments
  - Persistent diff tool, MRU depth, search dirs
  - `...` expansion in all path arguments (resolved at runtime, never stored)
  - `config show <...ref>` resolves any `...` reference for scripting
  - Windows case-insensitive path comparison (`_paths_equal`)
  - Environment variable expansion (`%USERPROFILE%`, `$HOME`)
  - Stray quote stripping for trailing-backslash shell escaping issues
  - Too-broad path detection (warns on home dir, drive roots)
- **`--last` flag** on `compare`, `organize`, and `diff` commands: auto-uses
  most recent extraction from MRU without copy-pasting paths
- **MRU (Most Recently Used)** extraction history: configurable depth (default
  10), referenced as `...-1`, `...-2`, etc.
- **Search dir composition**: `-s` for explicit-only search, `-ss` for additive
  (includes saved dirs), `-nsp` to exclude parent folder
- **`docs/fuzzy-matching.md`**: threshold formula derivation, customization via
  environment variables, fitting script reference
- **`docs/config.md`**: full configuration reference covering folders, roles,
  MRU, settings, `...` notation, and search behavior
- Path shortening in display (`~\Desktop` instead of `C:\Users\...\Desktop`)

### Changed
- Default output directory: `~/Desktop/notepad-cleanup/nc-TIMESTAMP` (was
  `~/Desktop/notepad-cleanup-TIMESTAMP`). Consolidates extractions into one folder
- Extract now auto-registers output parent as a search dir in folder registry
- Extract hints now show both `compare --last` and `organize --last` as next steps
- Help text updated across all commands to reflect new workflow:
  `extract -> compare -> organize`
- Config functions extracted from `dedup.py` into dedicated `config.py` module

## [0.1.4] - 2026-02-19

### Added
- `--dry-run` flag on `extract` — preview what would be extracted without saving files
- `-h` alias for `--help` on all commands
- `-V` alias for `--version`
- Detailed help text with examples for all commands (`extract`, `organize`, `run`)
- Auto-versioning system (ported from wingather): `_version.py` as canonical version
  source, pre-commit/post-commit hooks auto-stamp branch, build number, date, and
  commit hash into version string
- Version scripts: `scripts/update-version.sh`, `scripts/install-hooks.sh`,
  `scripts/paths.sh`, `scripts/hooks/` (pre-commit, post-commit, pre-push)
- CHANGELOG.md
- GitHub Discussions enabled

### Changed
- `setup.py` reads version from `_version.py` via `get_pip_version()` (PEP 440)
- `__init__.py` imports version from `_version.py` (single source of truth)
- README badges: added Discussions, Platform

### Fixed
- Phase 2 now correctly identifies newly loaded RichEditD2DPT controls by tracking
  handle snapshots before/after each `tab.select()`, instead of blindly reading the
  last handle (which often re-read an already-loaded tab)
- Increased Phase 2 tab switch delay from 0.08s to 0.15s for more reliable control loading

## [0.1.3] - 2026-02-14

### Added
- README with features, installation, usage, and architecture docs
- GPL-3.0 license
- FUNDING.yml (GitHub, Ko-fi, Buy Me A Coffee)
- Issue templates for bug reports and feature requests
- CONTRIBUTING.md with development setup guide

### Changed
- CI workflow switched to Windows runners (lint + build)
- CODEOWNERS updated to @djdarcy
- setup.py: added GPL-3.0 classifier, updated author

## [0.1.2] - 2026-02-14

### Fixed
- Phase 2 duplicate extraction: global dedup across all windows using normalized
  text hashing (line endings + trailing whitespace stripped)
- UIA cross-window bleed: use `app.window(handle=)` instead of `app.top_window()`
  since all Notepad instances share one PID
- Phase 2 reads via WM_GETTEXT (same as Phase 1) instead of UIA
  `Document.window_text()` — eliminates hash mismatch between methods
- Ctrl+C during Claude CLI: use `time.sleep()` + `process.poll()` instead of
  `thread.join()` which swallows KeyboardInterrupt on Windows

### Changed
- Each tab preserved as individual file — removed quick-notes.md compaction
- Output folder renamed from `_reorganized/` to `organized/`

## [0.1.1] - 2026-02-14

### Fixed
- `get_tab_count()` rewritten to use UIA `descendants(control_type="TabItem")`
  instead of NotepadTextBox child count, which only counted loaded tabs and
  prevented Phase 2 from triggering
- Phase 2 tab enumeration: use `descendants()` instead of `children()` chain
  since WinUI TabItems aren't direct children of the Tab control

### Changed
- Organizer switched from inline content embedding to Claude Read tool approach:
  short prompt with `--allowedTools Read,Grep`, Claude reads files from disk
- Removed `build_file_listing()` and stdin piping (no longer needed)
- Added threaded stdout reader for Ctrl+C support during Claude CLI subprocess

## [0.1.0] - 2026-02-14

### Added
- Two-phase extraction: silent WM_GETTEXT (Phase 1) + UIA tab switching (Phase 2)
- CLI with `extract`, `organize`, `run` commands (Click + Rich)
- AI organization via Claude Code CLI: returns JSON plan, Python executes file ops
- Manifest.json tracking for all extracted files
- Spike scripts in `tests/one-offs/` for UIA exploration
