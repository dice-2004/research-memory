---
name: clone-init
description: 同じリポジトリの clone を複数並べて1つのセッションで使い始めるときの初期設定。設定ファイル .multi-clone.local.json を作り、サブの clone をセッションのルートの .claude/settings.local.json に登録して新しいセッションに自動で加わるようにし、AGENTS.md・CONTRIBUTING.md などの規則を複数 clone の運用に合わせる案を出す（どれも承認してから書く）。
---

# Setting up several clones in one session

Goal: one Claude Code session, started in the main clone (the session root), with the other clones added as additional directories. Step 1 registers them in the session root's `.claude/settings.local.json` (`permissions.additionalDirectories`), so every new session started in the session root gets them automatically, however it is started (the `claude` CLI, Remote Control, the Claude desktop app). `--add-dir` or `/add-dir` is then only for a one-off extra folder. This plugin only needs to be enabled in the session root's project.

Nothing is changed without the user's approval. Talk to the user in Japanese.

## 1. Settings file

1. Find the session root with `git rev-parse --show-toplevel`.
2. Ask the user for each clone's name and path (relative paths are from the session root), e.g. A = `.`, B = `../B`. Check that each path is a git repository of the same project (`git -C <path> remote get-url origin` should match) and on a different branch.
3. Write `.multi-clone.local.json` at the session root:
   ```json
   { "clones": { "A": ".", "B": "../B" } }
   ```
   Optional keys (defaults are in `scripts/common.py`): `heavy_commands` (regexes of commands that need confirmation in other clones while a measurement runs), `measure_writable` (paths in the measured clone that Claude may still write; default logs, docs, MEMORY.md, results, outputs), `branch_number_pattern`. Propose adjustments to `heavy_commands` and `measure_writable` if the repository uses other script names or output folders.
4. Register the sub clones for new sessions. Run `python3 ${CLAUDE_SKILL_DIR}/scripts/add_dirs.py --root <session root>` (it only shows what it would change), show the user its output, and with approval run it again with `--apply`. It adds the sub clones' absolute paths to `permissions.additionalDirectories` in the session root's `.claude/settings.local.json`, keeping every other key and entry, and adds `.multi-clone.local.json` and `.claude/settings.local.json` to `.git/info/exclude` if Git does not ignore them yet. Both files are machine-specific: never commit them. If the script refuses (the file is tracked by Git or is not valid JSON), do not write the file yourself; tell the user why.
   - The setting takes effect in sessions started after it is written. For the current session, the user can run `/add-dir <path>` once, or start a new session.
   - If the user starts sessions through Remote Control, `claude remote-control` must run in the session root with `--spawn same-dir` (the default). With `--spawn worktree`, each session opens in a separate worktree where `.multi-clone.local.json` does not exist, so this plugin is off there (the session start says so).
   - If the clones change later (a clone renamed, moved or added), update `.multi-clone.local.json` and run the script again. It never removes entries: propose removing an old path from `.claude/settings.local.json` and edit it only with approval.
   - Alternative without the script: `/add-dir <path>` and choosing "Yes, and remember this directory" writes the same setting.
5. For each clone, check what is not in Git and needed to run (datasets, model caches, `.env`, local configs). Propose copies or symlinks; never move or delete the user's data.

## 2. Rules in the repository

Repositories often have rules written for a single folder (e.g. "Claude and the user work in the same folder and branch", "check `pwd` and the branch at session start", "the user does not edit while Claude works"). Adapt them for several clones:

1. Read `AGENTS.md`, `CONTRIBUTING.md` and `CLAUDE.md` (those that exist) and list the rules that assume a single folder. Rules that already cover several clones need no change: research-memory 0.4.3 or later templates do (「Claude Code との作業場所」 in CONTRIBUTING.md mentions clones). If the repository uses research-memory with an older template version, suggest updating its rules with `/research-memory:research-init` first.
2. Propose adding the section in `${CLAUDE_SKILL_DIR}/templates/rules.md` (Japanese) to the file where the repository keeps working rules (CONTRIBUTING.md if it exists, otherwise AGENTS.md or CLAUDE.md), leaving out items the existing rules already state, and, if AGENTS.md has a session-start checklist row, a one-line pointer to it. Fill in the `<...>` parts with the user.
3. Do **not** delete existing rules that still assume a single folder: add one line to them saying the multi-clone section takes priority while several clones are used. This keeps template upgrades of other tools from fighting with these rules.
4. Show each change as a short before/after and apply only what the user approves. Do not commit unless asked. Run this step while no measurement is recorded: the hooks block edits in a clone being measured.

## 3. With research-memory

If the clones have `MEMORY.md` and `logs/` (research-memory), also tell the user:
- MEMORY.md is updated only in the session root. Editing a sub clone's MEMORY.md asks for approval.
- Records about work in a sub clone go to that clone's `logs/` (a log belongs to its branch); the session start shows its branch and today's log. With research-memory 0.4.3 or later, its hooks also mark Claude's edits and check for missing records in each clone.
- When both branches wrote the same day's log, the merge conflicts; resolve it by keeping both blocks in time order (research-log Skill).

## 4. Finish

Ask the user to start a new session in the session root the way they usually do (e.g. from Remote Control or the desktop app) and check there that the session start shows every clone without a "Not registered for new sessions" line, and that the sub clones are among the session's working directories. Explain the measure and branch-number Skills in two lines.
