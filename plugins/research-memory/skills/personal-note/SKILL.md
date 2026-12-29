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
   - Every number comes from an original record and carries its origin: the experiment ID and the file path (`docs/results.md` and the original table), or the log date and time when the number exists only in a log. Copy numbers as written; do not re-round.
   - Differences and averages: copy them if the record has them. Otherwise simple arithmetic on copied numbers is allowed (no code, no new measurement); say so once, in 表の読み方 or next to the value (「差はノートで計算」). An expectation is 「（推測）」; a value not measured is 「未測定」.
   - Do not run experiments, scripts, or evaluations to fill a note.
   - If a note and the record disagree, the record wins: tell the user and fix the note. If the record itself looks wrong, do not fix it silently; raise it and fix it through research-log / experiment.
2. **Explain in detail.** The user writes these to understand, not to summarize. For each experiment, idea, or document, write what was done, why, how it works, and what it is: start from the prerequisites, use one concrete example (one data item, e.g., one image), define each term at first use or link to the glossary, and say what every table column and figure shows. Do not shorten for brevity, and do not pad. **The test: from the note alone (plus the glossary and notes it links to), the user understands it without opening logs, code, or the source document.** For a result note: what was done, why, how it works, and what the results mean. For an explainer note: what the document says, what each part means, and the background needed to follow it. This matters more than the order of sections.
3. **One format.** Every note of a type uses the same headings, order, and table shape (the templates). Where the folder's index (`00_索引.md`) sets its own rules (naming, target order, main metric, decimals), follow the index. A heading may carry a short note in its parentheses (e.g., `## 5. 次（未決定。YYYY-MM-DD）`), but its number and words stay.
4. **Facts vs. inference, and who thought what.** Mark 確かなこと, 「〜と考えられる（推測）」, and 「未確認」. Attribute ideas with a date: 自分の考え (the user; keep their words), 指導教員の助言, Claude の考え. Write unfavorable results plainly. Say when something was chosen after looking at test results.
5. **Status, not decisions.** State 採用 / 不採用 / 保留 / 未決定 with the date and who decided, as recorded in logs/. A note never makes a decision.
6. **Not a manuscript.** Notes are for understanding. Do not write them as drafts of thesis or paper text.
7. **Private and outside Git.** Notes may hold half-formed thoughts; the repository is visible to the lab. No secrets or personal data.

## 1. Find the notes folder

1. Read `personal_notes_dir` from `.research-memory.json` at the repository root (`git rev-parse --show-toplevel`); default `.local/obsidian`. A relative path is from the repository root; an absolute path or `~/...` is also allowed.
2. If the folder is inside the repository, check that Git ignores it: `git check-ignore -q <dir>/x.md` (exit 0 = ignored, 1 = not ignored). If not ignored, tell the user and propose adding the folder to `.git/info/exclude` (local only) or `.gitignore`; change nothing without approval. Skip this check for a folder outside the repository.
3. If the folder does not exist, ask before creating it. Then create `00_索引.md` from `index.md` and `05_用語集.md` from `glossary.md`, plus `attachments/`. Fill the `<...>` fields with the user; never fill them with your own guesses. Tell the user to open the folder itself as the Obsidian vault (Obsidian hides folders whose names start with `.`, so opening the repository root would hide `.local/`).
4. Before writing, read `00_索引.md` and the notes you will link to, plus one recent note of the same type (tags, link style). If the index has no 「書き方の決まり」 block, propose one drawn from the most recent result notes and add it once the user agrees, before writing a result note.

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
- Frontmatter: `tags`, `source` (originals, log times), `created`, `updated`（what changed）. Do not put `: ` (colon + space) inside a value; it breaks Obsidian's properties.
- Under the title, one navigation line: `← [[親]] ／ 前の実験・前: … ／ 関連: …`. The parent is the idea list (案の目次) if the folder has one, otherwise `[[00_索引]]`.
- Links between notes: Obsidian wikilinks (`[[ノート名]]`, `[[ノート名#見出し|表示名]]`). A heading link needs the heading's full text. Inside a table, escape the pipe: `[[ノート名\|表示名]]`.
- Files in the repository: the repository-relative path in backticks (`docs/results.md`, `logs/YYYY-MM-DD.md` HH:MM), not a link; they are outside the vault.
- Callouts: `[!summary] 一言でいうと`, `[!info] このノートについて`, `[!info] <用語> とは`, `[!warning]`, `[!note] 訂正（YYYY-MM-DD）`.
- Notes may be edited in place (unlike logs/). When a fix changes a conclusion, add a dated 訂正 callout instead of silently rewriting.

**結果 notes** (`result.md`) — fixed sections, always in this order: `[!summary] 一言でいうと` → `## 1. 何をしたか・なぜ` (`### 1.1 きっかけと目的`, `### 1.2 前提`, `### 1.3 やり方`) → `## 2. 結果（<主な指標>、括弧は <基準> との差）` → `## 3. 分かったこと（推測を含む）` → `## 4. 成果と状態` → `## 5. 次（未決定）` → `出典:` → `→ 次の実験:`. Keep every section; write 「なし」 if empty.
- Inside §2, blocks in this order (drop a block that has nothing): `**何をしたか**` (multi-stage only) → `**表の読み方**` → `**結果**` → `**内訳（目安）**` → `**図**` → `**読み取り**` → `**原本**`.
- Several stages: `### 2.0 全部を同じ表で比べる` (one table for the stages that measured the same quantity; a stage that measured something else gets its own table in its section), then `### 2.N 第N段階: <名前>（<学習用データだけ / テストデータも>）` with the blocks above.
- Tables: rows are conditions. Columns: describing columns first if needed (e.g., stage, method, parameter), then the targets in the index order, then the average if the metric has one. Same decimals as the original; differences in parentheses; the baseline and reference rows at the bottom; **bold** the chosen row; 「未測定」 / 「—」; numeric columns right-aligned (`---:`). Name the main metric in the heading; other metrics are 「参考」, breakdowns 「目安」 with their denominator.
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

- Re-read the note as the user would, against the test in ground rule 2: add whatever is missing for understanding (an undefined term, a step without its reason, a number without what it measures or compares with).
- Check: every number traces to an original; result-note sections and §2 blocks are in the fixed order; facts, inferences, and attributions are marked; wikilinks point to existing notes and full heading text, with `\|` inside tables; repository paths exist; no `: ` inside frontmatter values.
- Tell the user the paths of the notes you created or changed, and anything you could not confirm.
- Writing a note is not a research event: do not add a log block for it. If the Stop hook asks you to record and the note only restated recorded content, answer in one line that it was personal-note work. If the work surfaced a new decision, interpretation, or an error in the record, record that with research-log.
- The user's preferences about how notes are written go to the index's 「書き方の決まり」 (with their agreement), not to `docs/feedback.md`.
- Do not commit (the notes are outside Git).
