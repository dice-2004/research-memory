---
name: personal-note
description: 自分の理解のための個人ノート（Obsidian。既定の保存先は .local/obsidian/）を作る・直す。実験の結果ノート・検討・調査・資料の解説・用語集・索引を、決まった書式で、何をしたか・なぜか・どういうものかまで詳しく書く。ノートは研究の記録の写しで、研究判断の根拠にはしない。呼んだときだけ動く。
argument-hint: "[作るノート（例: exp-003 の結果 / readme.md の解説 / 用語集に〇〇を足す / 索引を直す / 結果ノートの書式をそろえる）]"
disable-model-invocation: true
---

# Personal understanding notes

**Language: write notes in Japanese** and talk to the user in Japanese. The templates in `${CLAUDE_SKILL_DIR}/templates/` are Japanese on purpose; keep their headings and labels exactly as written.

These notes are the user's own notes for understanding the research, read in Obsidian. They are **not** the research record. The record is the repository: `MEMORY.md`, `logs/`, `docs/` (numbers: `docs/results.md` and the original files it points to).

## Ground rules

1. **A note is a copy, never a source.**
   - Never cite a note as grounds for a research decision or a number: not in logs/, MEMORY.md, docs/, commits, or your answers. Cite the original record.
   - Every number comes from an original record and carries its origin (experiment ID and file path; log date and time for decisions). Copy numbers as written: do not recompute or re-round. A number made for the note (an average, a difference) is marked 「（ノートで計算）」; an expectation 「（推測）」. A value not measured is 「未測定」.
   - Do not run experiments or computations to fill a note.
   - If a note and the record disagree, the record wins: tell the user and fix the note. If the record itself looks wrong, do not fix it silently; raise it and fix it through research-log / experiment.
2. **Explain in detail.** The user writes these to understand, not to summarize. For each experiment, idea, or document, write what was done, why, how it works, and what it is: start from the prerequisites, use one concrete example (one data item, one image), define each term at first use or link to the glossary, and say what every table column and figure shows. Do not shorten for brevity, and do not pad.
3. **One format.** Every note of a type uses the same headings, order, and table shape (the templates). Where the folder's index (`00_索引.md`) sets its own rules (naming, target order, main metric, decimals), follow the index.
4. **Facts vs. inference, and who thought what.** Mark 確かなこと, 「〜と考えられる（推測）」, and 「未確認」. Attribute ideas with a date: 自分の考え (the user; keep their words), 指導教員の助言, Claude の考え. Write unfavorable results plainly. Say when something was chosen after looking at test results.
5. **Status, not decisions.** State 採用 / 不採用 / 保留 / 未決定 with the date and who decided, as recorded in logs/. A note never makes a decision.
6. **Private and outside Git.** Notes may hold half-formed thoughts; the repository is visible to the lab. No secrets or personal data.

## 1. Find the notes folder

1. Read `personal_notes_dir` from `.research-memory.json` at the repository root (`git rev-parse --show-toplevel`); default `.local/obsidian`. The path is relative to the repository root.
2. Check that Git ignores it: `git check-ignore -q <dir>/x.md`. If not, tell the user and propose adding the folder to `.git/info/exclude` (local only) or `.gitignore`. Change nothing without approval.
3. If the folder does not exist, ask before creating it. Then create `00_索引.md` from `index.md` and `05_用語集.md` from `glossary.md`, plus `attachments/`. Fill the `<...>` fields with the user (especially 「書き方の決まり」); never fill them with your own guesses.
4. Before writing, read `00_索引.md` (naming and 書き方の決まり), the notes you will link to, and one recent note of the same type (tags, link style).

## 2. Note types

| Type | File name (default) | Template |
|---|---|---|
| 索引 | `00_索引.md` | `index.md` |
| 用語集 | `05_用語集.md` | `glossary.md` |
| 結果 (one per experiment ID) | `exp-NNN_結果_<名前>.md` | `result.md` |
| 検討 | `exp-NNN_検討_<名前>.md`, or `1NN_検討_<名前>.md` if not tied to an experiment | `study.md` |
| 調査 | `exp-NNN_調査_<名前>.md` / `1NN_調査_<名前>.md` | `survey.md` |
| 資料の解説 | `NN_解説_<資料名>.md` (10–99, reading order) | `explainer.md` |
| 疑問と回答 | `03_疑問と回答.md` | none: `## ① <疑問>`, then the answer in **bold** first, then the explanation |
| 確認したいこと | `04_確認したいこと.md` | none: each item with **なぜ気になるか** / **分かったこと** / **確認したいこと** |

If the argument does not make the type and target clear, ask one question.

## 3. Read the originals

- **結果**: the `docs/results.md` row for the experiment and the original table it points to; the `docs/experiments.md` row; the log blocks of the experiment (design, the reading decided before the results, results, decisions, who decided); MEMORY.md for the current status; the code or config only as far as needed to explain how it works; the previous result note.
- **解説**: the whole document, with line numbers.
- **検討・調査**: the log blocks; `docs/papers/`, `docs/literature/`.
- If an original is missing (e.g., results not committed), say so in the note and to the user.

## 4. Write

Common to all notes:
- Frontmatter: `tags`, `source` (originals, log times), `created`, `updated`（what changed）.
- Under the title, one navigation line: `← [[親]] ／ 前の実験・前: … ／ 関連: …`.
- Links between notes: Obsidian wikilinks (`[[ノート名]]`, `[[ノート名#見出し|表示名]]`). Files in the repository: the repository-relative path in backticks (`docs/results.md`, `logs/YYYY-MM-DD.md` HH:MM); they are outside the vault, so a link would break.
- Callouts: `[!summary] 一言でいうと`, `[!info] このノートについて`, `[!info] <用語> とは`, `[!warning]`, `[!note] 訂正（YYYY-MM-DD）`.
- Notes may be edited in place (unlike logs/). When a fix changes a conclusion, add a dated 訂正 callout instead of silently rewriting.

**結果 notes** (`result.md`) — fixed sections, always in this order: 一言でいうと → `## 1. 何をしたか・なぜ` (1.1 きっかけと目的, 1.2 前提, 1.3 やり方) → `## 2. 結果（<主な指標>、括弧は <基準> との差）` → `## 3. 分かったこと（推測を含む）` → `## 4. 成果と状態` → `## 5. 次（未決定）` → 出典 → 次の実験. Keep every section; write 「なし」 if empty.
- Inside §2, blocks in this order: 何をしたか (multi-stage only) → 表の読み方 → 結果 (table) → 内訳（目安） → 図 → 読み取り → 原本.
- Several stages: `### 2.0 全部を同じ表で比べる` (one table, same columns for every stage), then `### 2.N 第N段階: <名前>（<正常データだけ / テスト>）` with the blocks above.
- Tables: rows are conditions; columns are the targets in the index order, then the average. Same decimals as the original; differences in parentheses; the baseline and reference rows at the bottom; **bold** the chosen row; 「未測定」 / 「—」; numeric columns right-aligned (`---:`). Name the main metric in the heading; other metrics are 「参考」, breakdowns 「目安」 with their denominator.
- Figures: copy (never move) from the results into `<dir>/attachments/exp-NNN/`, with names prefixed `exp-NNN_`. Embed with `![[<file>]]` and an italic caption: what it shows, axes and colors, where to look, what it tells. Choose only figures that help understanding; ask if there are many.
- 一言でいうと: 2–4 sentences: the result next to what it is compared with, the caveat, the status with its date.

## 5. Update the surrounding notes

- `00_索引.md` §4: one line, in order: `[[ノート名]] — exp-NNN: <何をしたか>。<一言の結論>（<状態>、YYYY-MM-DD）`.
- `05_用語集.md`: a heading for each new term (詳しい説明, 出てくるノート).
- The previous result note: add `→ 次の実験: [[…]]`. An idea list (案の目次), if any: its status line.
- Renaming or renumbering: never reuse a number; update every link (search the folder for the old name); add a row to the index's 旧名との対応.

## 6. Reformatting existing notes

When asked to bring old notes into the current format: one note at a time; show which headings move or merge before changing; keep the content and every number as is; record the change in `updated`.

## 7. Finish

- Check: every number traces to an original; result-note sections are in the fixed order; facts, inferences, and attributions are marked; wikilinks point to existing notes and headings; repository paths exist.
- Tell the user the paths of the notes you created or changed, and anything you could not confirm.
- Writing a note is not a research event: do not add a log block for it. If the work surfaced a decision or an error in the record, handle that separately with research-log.
- Do not commit (the notes are outside Git).
