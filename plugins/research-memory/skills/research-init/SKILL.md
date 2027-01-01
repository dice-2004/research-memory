---
name: research-init
description: 研究プロジェクトのリポジトリに、研究の記憶の仕組み（AGENTS.md・MEMORY.md・docs/・logs/ など）を初期設定する。プラグインを更新した後にもう一度使うと、テンプレートの変更点を既存のファイルに取り込む（アップグレード。承認したものだけ反映）。
disable-model-invocation: true
---

# Initializing or upgrading a research project

**Language: talk to the user in Japanese.** Copy the template files as they are (they are written in Japanese on purpose; do not translate them).

Templates live in `${CLAUDE_SKILL_DIR}/templates/`. The plugin version is `version` in `${CLAUDE_SKILL_DIR}/../../.claude-plugin/plugin.json`.

## File map

| In templates/ | Destination |
|---|---|
| `AGENTS.md` | `AGENTS.md` |
| `CLAUDE.md` | `CLAUDE.md` (loads AGENTS.md via `@AGENTS.md`, plus 「Compact instructions」 for what a compaction summary must keep) |
| `MEMORY.md` | `MEMORY.md` |
| `CONTRIBUTING.md` | `CONTRIBUTING.md` (branch naming and tags) |
| Everything under `docs/` (`research_context.md`, `datasets.md`, `related_work.md`, `references.bib`, `how_to_run.md`, `experiments.md`, `results.md`, `decisions.md`, `memory_rules.md`, `feedback.md`, `papers/_template.md`, `papers/README.md` (index), `literature/*.md`) | `docs/` (same layout) |
| `logs/_template.md` | `logs/_template.md` |
| `research-memory.json` | `.research-memory.json` |
| `claude-settings.json` | `.claude/settings.json` (permission rules). **Never copied as is**: follow section C |

First, find the repository root with `git rev-parse --show-toplevel`. If this is not a git repository, stop and tell the user. Then choose the mode: **Initial setup** if neither `MEMORY.md` nor `logs/` exists, **Upgrade** if both exist. If only one of them exists, ask the user which they intend before doing anything.

## A. Initial setup

1. Copy every file in the file map except `claude-settings.json`. **Never overwrite an existing file**; if one exists, tell the user and ask whether to merge or keep it. Then set up the permission rules with section C.
2. Do **not** add `merge=union` for `logs/` to `.gitattributes`. A union merge can silently drop lines when two branches append blocks that end the same way; log conflicts are resolved by hand instead (research-log Skill, 2a).
3. Set `"template_version"` in `.research-memory.json` to the plugin version.
4. Check that `watch` in `.research-memory.json` (paths whose changes count as research-relevant; files are allowed) matches the actual layout. If not, propose paths that exist. Include files that define the run environment (e.g., `compose.yaml`, `Dockerfile*`, `requirements.txt`, lock files) and directories holding experiment code (e.g., `experiments/`), not only `src/`. Do **not** include the experiment output directory (e.g., `outputs/`, `results/`): it changes continuously while an experiment runs, and the Stop hook would block on every response.
5. If `.gitignore` excludes the results directory, ask whether to commit only small metadata (configs, CSV/JSON metrics, run records).
6. Do not commit on your own. Show this command (leave out `.claude/settings.json` if it was not created) and commit only if the user asks:
   ```bash
   git add AGENTS.md CLAUDE.md CONTRIBUTING.md MEMORY.md docs/ logs/_template.md .research-memory.json .claude/settings.json
   git commit -m "notes: 研究の記憶の仕組みを初期設定"
   ```
7. Tell the user what to fill in next (the `<...>` fields in AGENTS.md, CONTRIBUTING.md and docs/how_to_run.md, docs/research_context.md, docs/datasets.md). They may fill them in together with you, but never fill them with your own guesses; the user confirms the content.

## B. Upgrade (existing repository)

Goal: bring in the **generic** improvements of the new templates without touching project-specific content. Nothing is changed without the user's approval.

1. **Check the starting state.** If `git status` shows uncommitted changes to the files in the file map, ask the user to commit or stash them first (so the upgrade diff stays readable). If `CONTRIBUTING.md` defines a branch for this kind of work (e.g., `chore/NNN_...`), suggest creating it.
2. **Get the differences mechanically.** Run `python3 "${CLAUDE_SKILL_DIR}/scripts/template_diff.py" -o "$(git rev-parse --absolute-git-dir)/research-memory/template_diff.md"` and read that file (in parts if it is long). It only reads; it writes nothing in the working tree. For each template file it shows:
   - 研究側の変更: how the project's file differs from the template of its `template_version` (what the project customized, added, or dropped). Rule files show a full diff; content files (MEMORY.md, most of docs/) show only their structure.
   - テンプレート側の変更: what the template changed since that version. This is the authoritative list of changes to consider.
   - For a template file that is newer than `template_version` but already exists in the project (e.g., the project wrote its own `docs/memory_rules.md`), it shows 今のテンプレートとの違い instead; propose merges from it the same way.
   - For `.claude/settings.json` it shows only the `deny` and `ask` rules (and `allow` rules that equal a template rule), never other keys.
   - It also lists template files the project lacks, `.gitattributes`, docs/ files not in the template, AI instruction files, `.claude/` (JSON keys only), and Claude Code's auto memory.
   Base every proposal on this output, not on your own reading of the files. If the header says it fell back to the current templates (no git history, or no `template_version`), tell the user that テンプレート側の変更 is unavailable and that 研究側の変更 then also contains template changes between versions; compare section by section in that case.
3. **Add missing files** from the file map (never overwrite). For `claude-settings.json`, use section C instead, whether or not `.claude/settings.json` exists.
4. **Propose merges, one file at a time.** Skip generated files (`docs/papers/README.md` is generated by `build_index.py`; regenerate it at the end instead of merging). For each other existing file, show only the generic parts that the template has and the file lacks (rules, table rows, sections, columns, structure lines), as a short before/after list, and ask which to apply. Rules:
   - Keep everything project-specific: filled-in `<...>` fields, the project's own paths, commands, examples, and extra rules the user added. Never replace them with template placeholders.
   - When the project's version of a section is more detailed than the template, keep the project's version.
   - When a template change conflicts with something the user decided (e.g., a rule in AGENTS.md or a decision in MEMORY.md), do not resolve it silently; show both and ask.
   - MEMORY.md edits require approval through the hook, as usual. Never change its contents beyond structural template changes (e.g., a new section heading).
   - Lines that the project removed from a template rule (`-` lines in 研究側の変更 of a rule file) may be deliberate or accidental. List them and ask whether to restore each; do not restore silently.
   - If CONTRIBUTING.md, AGENTS.md or CLAUDE.md has the section that multi-clone's clone-init adds (heading `## 複数の clone での作業（multi-clone）`, or another heading naming multi-clone), treat the template's statements about several clones as already present: those in 「Claude Code との作業場所」 in CONTRIBUTING.md, and the clone clause of the AGENTS.md row that points to it. Do not propose adding or restoring them, even when 研究側の変更 or テンプレート側の変更 shows them; that section covers them and takes priority. Propose the other changes in those places as usual.
   - If the existing `docs/related_work.md` has old-format entries (sections starting with `### <論文タイトル>`), propose moving each entry into `docs/papers/<citekey>.md`.
5. **Check other places where rules may live.** The output's `.claude/` and auto memory sections show project rules or preferences that live outside the repository files; propose copying the generic ones into AGENTS.md / CONTRIBUTING.md (preferences that are not settled rules yet go to `docs/feedback.md` as 様子見 rows; research-log Skill, section 6). If no auto memory was found, ask the user whether it holds any (open it with `/memory`).
6. **Check `.research-memory.json` and `.gitattributes`**: `watch` matches the layout (step A-4). If `.gitattributes` has a `merge=union` line for `logs/` (added by templates before 0.4.0), propose removing that line (ask first): a union merge can silently drop lines from log blocks, so log conflicts are now resolved by hand (research-log Skill, 2a). If the file becomes empty, propose deleting it.
7. **Finish.** Regenerate the paper index: `python3 "${CLAUDE_SKILL_DIR}/../literature/scripts/build_index.py" "$(git rev-parse --show-toplevel)"`. Set `"template_version"` to the plugin version. Record one block in today's log with the research-log Skill (種類: コード変更; which template version, what was applied, what was declined). Then show `git diff --stat` and this command (leave out paths that do not exist), and commit only if the user asks:
   ```bash
   git add AGENTS.md CLAUDE.md CONTRIBUTING.md MEMORY.md docs/ logs/ .research-memory.json .gitattributes .claude/settings.json
   git commit -m "notes: research-memory のテンプレートを <版> に更新"
   ```

## C. Permission rules (`.claude/settings.json`)

`claude-settings.json` holds `deny` rules for operations that cannot be undone (force push, `git reset --hard`, `git clean`, editing the data and manuscript folders) and `ask` rules for operations that need the user's OK (push, deleting a branch, discarding changes, removing data, results or personal notes). They back up AGENTS.md §4 and CONTRIBUTING.md with a mechanism. They do not block reading files: blocking secrets is out of scope for now (the user's decision).

1. **Adapt the paths to the layout** before showing anything: `Edit(/data/**)` and `Bash(rm *data*)` to the real data directory (e.g., `datasets/`), `Bash(rm *outputs*)` to the real experiment output directory (e.g., `results/`), `Bash(rm *.local*)` to `personal_notes_dir` if it is elsewhere. Drop `Edit(/manuscript/**)` only if the user says there is no manuscript folder and none is planned. If AGENTS.md or CONTRIBUTING.md names folders that hold someone else's code (a supervisor's or co-author's), propose an `ask` rule `Edit(/<folder>/**)` for each.
2. **Compare with the existing file.** If `.claude/settings.json` does not exist, the whole adapted list is the proposal. If it exists, propose only the rules missing from its `permissions.deny` / `permissions.ask` (compare exact strings; a template `ask` rule already in `deny` counts as present). If a template rule is in the project's `allow`, show it and ask what to do. Never remove or reorder existing rules, and never touch other keys.
3. **Ask before writing.** Show the rules to add as a list (deny and ask separately, one line each on what it stops) and apply only the approved ones. Keep the file valid JSON with 2-space indentation and check it with `python3 -m json.tool .claude/settings.json`.
4. **Tell the user** that the file is committed with the repository, so its rules also apply to anyone else who runs Claude Code here (rules only for themselves go in `.claude/settings.local.json`), and that when a rule stops you, you tell them instead of trying another way (AGENTS.md §4).
