---
name: research-log
description: 研究上のイベント（意思決定・実験の実施や結果・考察・データや評価方法の変更・研究に影響するコード変更・ユーザーのコード変更の意図確認・関連研究の重要な知見）が起きたとき、logs/YYYY-MM-DD.md にブロックを追記し、必要なら MEMORY.md を更新する手順。ユーザーに作業のしかたを指摘・訂正されたときや好みを言われたときに docs/feedback.md へ記録する手順も含む。Stop hook から記録を求められたときも使う。
---

# Recording the research log

**Language: write every record (logs/, MEMORY.md, docs/) in Japanese.** Keep the Japanese headings and field labels shown below exactly as written; other files and the user rely on them.

This procedure keeps the research memory from being lost. **logs/ is the chronological record of *why* things were done; MEMORY.md is a snapshot of *where things stand now*.** Do not mix the two roles.

## 1. Decide whether to record

Record when any of the following happens. If only part of the conversation qualifies, record only that part.

- A research decision (research question, hypothesis, metric, baseline, data split, adopting or rejecting a method)
- Running an experiment, its results, or discussion of the results
- A change to the dataset, preprocessing, or evaluation method
- A code change that affects results or experimental conditions
- Confirming the intent of a code change the user made (question, answer, follow-up)
- A research-relevant finding from the literature
- Research information that the next session needs

Do not record general programming questions, fixes that do not affect the research, or small talk. **When in doubt, record.**

A correction or preference about how you work goes to `docs/feedback.md` (section 6); it needs a log block only if it also changed a research decision.

## 2. Log file

- One file per day: `logs/YYYY-MM-DD.md`. Use the "今日のログファイル" given at session start (it uses the configured time zone even if the server clock is UTC).
- **Several clones in one session (multi-clone).** A log belongs to its branch, so write each block in the log of the clone where the work happened (its code changes, experiments, measurements and results), using the absolute path that the session start lists under "Other clones in this session". Events not tied to one clone's work go to the session root's log. MEMORY.md is updated only in the session root. Logs are never merged automatically; when a merge conflicts, follow 2a.
- If the file does not exist, create it following the top of `logs/_template.md` (title and the `## 目次` heading).
- **Never rewrite existing blocks.** Append new blocks at the end of the file.
- After appending a block, **add one line to the 目次 at the top**: `- [HH:MM 短い要約](#hhmm-短い要約)`
- Block heading: `## HH:MM 短い要約` (time in the same time zone as the file name).
- **Following up on earlier blocks.** Because blocks are never rewritten, when an earlier 「次にやること・申し送り」 is done or withdrawn, an earlier （未決定） item is decided, or an earlier block turns out to be wrong, say so in the new block and name the earlier one by date and time (e.g., 「2026-10-20 17:02 の申し送りは取り下げ」「2026-10-29 10:15 の案は採らない」「2026-10-20 17:02 の記録では 01・03 だけと書いたが、02 も同じだった」).
- A proposal waiting for the user's answer is recorded with 種類 「意思決定（未決定）」 and 決めた人 「（未決定。ユーザーの返事待ち）」; the answer gets its own block that names the proposal.

## 2a. Resolving a merge conflict in a log

When two branches both wrote the same day's log, `git merge` stops with a conflict in that file. The user may resolve it by hand; if asked to resolve it:

- Keep **every block from both sides, unchanged**. Do not merge, shorten, or reword blocks.
- Order the blocks by their `HH:MM` (keep the existing order for equal times), with one `---` line between blocks.
- Keep one title line and one `## 目次`; rebuild the 目次 so it lists every block heading once, in the same order as the blocks.
- Leave no conflict markers. Show the user the result before `git add`; do not commit unless asked.

## 3. Block contents (write only the fields that apply)

```markdown
## HH:MM 短い要約

**種類**: 意思決定 / 実験 / 考察 / ミーティング / コード変更 / 意図確認 / 文献
**決めた人**: ユーザー / 指導教員 / ゼミでの指摘 / エージェントの提案をユーザーが採用 / （未決定）

**目的・きっかけ**
**変更したファイル・コード**
- `<パス>`: <何をどう変えたか>
- 挙動への影響: <計算・結果が変わるか>
**経緯・判断根拠**
- 観測した事実:
- 確認したこと: <実行・照合して確かめたこと。確かめていないことは「未確認」>
- 採用した判断とその理由:
- 却下した選択肢とその理由:
**ユーザーとのやり取り**
- 相談 / 質問:
- 回答・決定:
**参照した外部情報**（出典・確認日）
**実験**（実験ID・設定・結果・考察）
**次にやること・申し送り**
```

Rules:
- **Separate observed facts from inference and interpretation.** Write "〜と考えられる" when it is an inference; never state it as fact.
- Do not dump your whole thought process. Write the research decision and its grounds.
- Never write secrets (passwords, API keys), personal information, or raw data contents (lab members can see the repository).
- Always write numbers together with the experiment ID.
- Record only what has happened. Something the user plans (a merge, a push, a meeting) is written as 予定, not as done; when MEMORY.md or docs/ are written ahead of time on the user's instruction, say so and correct them once the real state is known.
- When the user states a standing preference or rule (e.g., "don't run anything when I ask for an estimate"), follow section 6: record it in `docs/feedback.md` and propose adding it to AGENTS.md. A rule that exists only in a log is easily lost.

## 4. Updating MEMORY.md

When the *current state* of the research changes (experiment status, hypotheses, settled design decisions, rejected options, open problems, next steps), update the matching section of MEMORY.md (sections such as 「現在の実験状態」「現在の仮説」「確定した設計判断」「検討したが却下した選択肢」「未解決の問題」「次にやること」).

- **MEMORY.md holds only current facts.** When something changes, rewrite it; do not narrate history there, link to the log date instead.
- In 「確定した設計判断」 and 「検討したが却下した選択肢」, write **who decided** (決めた人).
- Never record your own guesses as settled. Put anything undecided under 「未解決の問題」 or 「現在の仮説」.
- A hook requires the user's approval for every MEMORY.md edit. Keep changes minimal so the user can review the diff on the approval screen.
- Keep MEMORY.md short. When an experiment ends, a phase of experiments ends, or MEMORY.md exceeds about 5000 characters, review it with the table in `docs/memory_rules.md` (for each section: rewrite, summarize, delete, or move, and where to). If that file does not exist, propose moving overturned or finished decisions from 「確定した設計判断」「検討したが却下した選択肢」 to `docs/decisions.md` (with the date and a link to the log). Move or delete rows only after approval.

## 5. Commit (only when the user asks)

**Do not commit unless the user asks** (it clutters the history). At a natural stopping point, you may suggest the commit below in one line. When the user asks, commit only the record files, never mixed with research code changes:

```bash
git add logs/ MEMORY.md docs/
git commit -m "notes: <短い要約>"
```

- Do not push (the user does).
- Never use `git add -A` or `git add .`, so the user's uncommitted code changes are not swept in.

## 6. Recording corrections and preferences (docs/feedback.md)

`docs/feedback.md` keeps the user's corrections and preferences that should change how you work next time, one table row each, so the reason for a correction is not lost. Rows whose 状態 is 様子見 are given to you at session start: follow them, but the user's current request takes precedence (if a row conflicts with it, ask whether to update the row).

- **Record** when the user corrects your work or approach, points out something you missed or got wrong, or states a preference about how you should work (format, wording, order of steps, what to check first), and it implies doing something differently next time.
- **Do not record here**: research decisions themselves (log blocks), problems with the run environment or commands (add 症状・原因・直し方 to 「注意」 in `docs/how_to_run.md`), instructions only for the current task, or praise.
- **New row**, appended at the bottom of the table:
  - 日付: today.
  - 指摘・好み: close to the user's own words.
  - 理由: only the reason the user gave; otherwise （未確認）. Never invent one.
  - 次からどうするか: a concrete action.
  - 状態: 様子見, as plain text (no backticks, bold, or brackets; the session-start hook reads this cell).
  - ログ: a relative link to the log block if the context was recorded there, e.g. `[2026-12-29 14:05](../logs/2026-12-29.md#1405-短い要約)`; otherwise —.
  - Write a `|` inside a cell as `\|`. Tell the user in one line what you added.
- **Same point again**: do not add a row; append the date to that row's 日付. If that row is ルール化済み, also tell the user the rule was not followed, and suggest rewording or moving it if it keeps happening. If it is 取り下げ, set it back to 様子見.
- **Promote to a rule** when a 様子見 row has two or more dates, or the user says it applies from now on (「今後も」「毎回」「常に」): propose the exact line and where it goes, `AGENTS.md` for a rule or the matching file in `CONTRIBUTING.md`/`docs/` for a procedure. Add it only after the user approves, then set 状態 to ルール化済み（<移した先>）. If the user declines, set 状態 to 様子見（ルール化は見送り YYYY-MM-DD） and do not propose it again unless the user brings it up.
- If the user withdraws a point or it no longer applies, set 状態 to 取り下げ. Never delete rows.
- When there are many 様子見 rows (about 15 or more), propose reviewing them: promote or withdraw each.
- If `docs/feedback.md` does not exist, create it from `${CLAUDE_SKILL_DIR}/../research-init/templates/docs/feedback.md`.
- Never write secrets or personal information.
