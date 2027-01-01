# research-memory プラグインの開発

> このリポジトリで作業する AI とユーザーのための開発メモ。**最初にこのファイル、次に `docs/dev/history.md`（経緯・決定・未解決）を読む。**
> 使い方（利用者向け）は `README.md`（導入・更新）と `README-use.md`（日々の使い方）。

## これは何か

研究リポジトリで Claude Code を使うときに、研究の記憶（今の状態・判断の経緯・ミーティングの決定）をセッションをまたいで失わず、研究として許される AI の使い方（論文は書かない・事実と推測を分ける・公平な比較・リーク防止・最新情報の確認）を守らせるための Claude Code プラグインと、そのマーケットプレイス。

- 利用者: ユーザー本人（学部4年、修士へ進学予定。研究は ViT-Core 系の異常検知）。研究室の GitLab で研究コードを管理している。
- 利用先: 研究サーバー Europa の `~/research-memory-marketplace`（このリポジトリの clone）→ 研究リポジトリ `~/research/vitcore-loco`（GitLab）で `--scope local` で有効化。
- 研究リポジトリの中身（研究内容・データ・結果）は、このリポジトリには置かない。

## 構成

```
.claude-plugin/marketplace.json            マーケットプレイス（名前 research-tools）
plugins/research-memory/
  .claude-plugin/plugin.json               プラグイン（version はここ）
  hooks/hooks.json                         SessionStart / Stop（スクリプト＋AI判定）/ PreCompact / PreToolUse / PostToolUse
  scripts/                                 hook のスクリプト（標準ライブラリのみ、Python 3.9+）
    common.py session_start.py stop_check.py pre_compact.py guard_memory.py record_edit.py
  skills/
    research-init/   初期設定とアップグレード（templates/ が研究リポジトリに配るファイル、scripts/template_diff.py がテンプレートとの差分を出す）
    research-log/    logs/YYYY-MM-DD.md への記録と MEMORY.md の更新、docs/feedback.md（ユーザーの指摘・好み）への記録
    meeting-note/    ミーティング・ゼミの記録
    experiment/      実験の計画・実行・報告
    lit-check/       最新情報の単発確認
    literature/      体系的な文献調査（scripts/: fetch_bibtex / build_index / check_papers、references/）
    personal-note/   自分の理解用の個人ノート（Obsidian、呼んだときだけ。templates/ が書式の見本）
  THIRD_PARTY_NOTICES.md                   claude-scholar（MIT）の出典
plugins/multi-clone/                       拡張: clone を複数並べて1セッションで使う（単独でも動く。README.md あり）
  hooks/hooks.json                         SessionStart / PreToolUse
  scripts/                                 common.py session_start.py guard.py
  skills/                                  clone-init（設定・サブの clone の登録・規則の書き換え案）/ branch-number / measure
tests/smoke_test.py                        動作確認（後述）
tests/multi_clone_test.py                  multi-clone の動作確認
docs/dev/history.md                        開発の経緯・決定・却下・未解決・やりたいこと
```

## 開発のルール

### 進め方
- 会話は日本語。結論から、平易に説明する。ユーザーは Web 開発は得意、研究の専門分野は勉強中。
- 変更の前に「何をどこにどう変えるか」を先に示す。依頼の意図が曖昧なら先に質問する（多くても3つ）。選ばれなかった案を出し直さない。
- 見積もりを聞かれたら、実行せずに推測で答える（推測と明記）。
- このリポジトリでは、変更をコミットして `main` に push してよい（ユーザー了承済み）。研究リポジトリ側（vitcore-loco）は逆で、コミットもプッシュも依頼されるまでしない。
- ユーザーが研究リポジトリの差分やファイルを貼ってくれたら、**研究固有でない部分だけ**をテンプレートに取り込む（逆輸入）。研究の中身は取り込まない。
- 逆輸入の差分は、研究リポジトリで `template_diff.py` を実行してもらって受け取る（コマンドは README.md の「更新と逆輸入」）。出力の「研究側の変更」から汎用の部分を選び、「テンプレート側の変更」（版の間にテンプレートで変えた分）は差し引いて考える。

### 版とタグ
- multi-clone の版は `plugins/multi-clone/.claude-plugin/plugin.json` だけで管理する（研究リポジトリに配るテンプレートの版はない）。
- 変更を出すたびに版を上げる。`plugins/research-memory/.claude-plugin/plugin.json` の `version` と、`plugins/research-memory/skills/research-init/templates/research-memory.json` の `template_version` を**同じ値**にする（`tests/smoke_test.py` が確かめる）。
- 版のタグ（`vX.Y.Z`、注釈付き）は、アップグレード時の差分の一覧に使う。**クラウドの作業環境からはタグを push できない**（プロキシに拒否される）ので、push 後にユーザーへ次を伝える:
  `cd ~/research-memory-marketplace && git pull && git tag -a vX.Y.Z <commit> -m "X.Y.Z" && git push origin vX.Y.Z`、その後 Claude Code で `/reload-plugins`、研究リポジトリで `/research-memory:research-init`。

### 言語
- **AI だけが読む文は英語**（Skill の本文と references、hook が Claude に渡す文、Stop の AI 判定プロンプト）。トークン節約のため。ただし記録に使う日本語の見出し・ラベルは英文の中でもそのまま書く。
- **人が読むものは日本語**（テンプレート、Skill の description、承認メッセージ、スクリプトの出力、README、このファイル）。
- 研究リポジトリの記録（logs/・MEMORY.md・docs/）は必ず日本語で書かせる。

### テンプレートを変えるとき
- 研究リポジトリへは `research-init` の**アップグレード**で取り込まれる。研究固有の内容を上書きしない形で書き、埋める所は `<...>` にする。
- vitcore-loco の実物（運用の正本に近い）と食い違わないかを考える。食い違ったらユーザーに確認する（例: ブランチ削除の扱いで README と CONTRIBUTING.md が矛盾していた → 「一切削除しない」に統一）。
- ルールは AGENTS.md を薄く保ち、手順は Skill・docs/ に置く。

### 試験
- 変更したら必ず実行する:
  ```bash
  python3 tests/smoke_test.py && python3 tests/multi_clone_test.py
  claude plugin validate . && claude plugin validate plugins/research-memory && claude plugin validate plugins/multi-clone
  ```
- hook や文献スクリプトの挙動を変えたら、`tests/smoke_test.py` に項目を足す。
- 実際の Claude Code のセッションでしか確かめられないもの（下の「未検証」）は、ユーザーに確かめ方を伝える。

### 外部のコード・Skill を取り込むとき
- ライセンスを確かめ、`THIRD_PARTY_NOTICES.md` に出典を書く。中身（スクリプト・隠し文字）を読んでから取り込む。

## 変えてはいけない前提（ユーザーの決定）

- AI は論文・原稿の文章を書かない。手伝うのは調査と研究作業だけ。
- エージェントは Claude Code だけ。研究リポジトリの記憶は MEMORY.md（今の状態、編集は承認制）＋ logs/（1日1ファイル、目次付き、追記のみ）＋ docs/。
- 記憶の正本はリポジトリ（Git）。auto memory やプロジェクトメモリに運用ルールを置かない。
- ブランチは一切削除しない（Claude Code が誤って作った使い捨てのブランチ `worktree-bridge-*` などだけは例外）。不採用のブランチも main（master）にマージし、不採用の印が要るときは `archive/<ブランチ名>` タグ（2026-12-30）。
- AI は研究リポジトリで依頼されるまでコミット・プッシュしない。
- 研究リポジトリの記録（logs/・MEMORY.md・docs/）は GitLab で読むので、普通の Markdown リンクで書く（wikilink は使わない）。Obsidian は個人ノート（`personal-note` Skill、既定 `.local/obsidian/`、Git 管理外）にだけ使う（2026-12-29 に「今は不要」から変更）。
- 個人ノートは記録の写し。研究判断や数値の根拠に引用しない。数値は元の記録（`docs/results.md`・原本・ログ）へたどれるようにする。
- 機密情報の技術的な遮断（.env などの読み取り禁止、シークレットの検出）は「今は」入れない（AGENTS.md のルールのみ）。取り消せない操作（強制プッシュ・`git reset --hard`・`git clean` など）は止める: research-init が研究リポジトリの `.claude/settings.json` に deny・ask を承認つきで足す（2026-12-31、ユーザーの決定）。

## 現状（最終確認: 2027-01-01）

- 版: 0.4.6（2027-01-01、下書き PR・未マージ。research-init のアップグレードで、multi-clone の節があればテンプレートの複数 clone の記述を足す案に出さない、と決まりを1行足した）。0.4.5（2027-01-01、PR 8・9 を main にマージ、f2001cc。テンプレートの「Claude Code との作業場所」で、ほかの clone は clone-init の登録で新しいセッションに自動で加える、と1文だけ変更。multi-clone 0.1.3 と同じ PR）。0.4.4（2026-12-31、PR 6・7 を main にマージ、761ca26。vitcore-loco からの逆輸入の第4弾: MEMORY.md の見直し方 `docs/memory_rules.md`、操作の許可 `.claude/settings.json`（research-init が承認つきで足す）ほか。archive タグの確認で docs/decisions.md も見る直し）。0.4.3（2026-12-30、PR 5 を main にマージ、ca9201a。2つの clone の運用で、ログ・編集の印・記録漏れの検出を clone ごとに。「Claude Code との作業場所」を複数 clone でも通る形に。不採用のブランチも main にマージ）。0.4.2（2026-12-29、PR 2〜4 を main にマージ）。0.4.0 はログの merge=union の廃止・hook の基準を CLAUDE_PROJECT_DIR 優先に・テンプレートとの差分を出す template_diff.py、0.4.1 はユーザーの指摘・好みの記録 `docs/feedback.md`、0.4.2 は個人ノートの `personal-note` Skill。0.3.9 は vitcore-loco からの逆輸入の第3弾（0.3.8 で Claude Code の作業場所を「ユーザーと同じフォルダ・同じブランチ」に変更し、worktree 方式は廃止）。タグ v0.3.0〜v0.3.6 はユーザーがサーバーで付けて GitHub に push 済み（clone したら `git fetch --tags` で取れる）。v0.3.9・v0.4.0〜v0.4.3 も GitHub にある（2026-12-31 に確認）。v0.4.4・v0.4.5 は未付与（2027-01-01 マージ時点。v0.4.4=761ca26、v0.4.5=f2001cc）。v0.3.7・v0.3.8 は無い（付けるコミットは docs/dev/history.md の版の表）。
- Europa の `~/research-memory-marketplace` はこのリポジトリの clone。プラグインはこのフォルダから直接読み込まれる（`/reload-plugins` の表示で確認済み）。アップグレード時のタグを使った差分も、Europa で動いた（v0.3.1→v0.3.4）。
- vitcore-loco は 2026-12-31 に research-init でアップグレード済み（そのときの版は未確認。テンプレートの複数 clone の1文は取り込まなかった）。2027-01-02 に clone-init で multi-clone の節を追加（どちらもユーザーの連絡、2027-01-01）。`chore/002_update-research-memory` は MR で master にマージ済み（2026-11-01 16:05 にユーザーから完了の連絡）。マージ後の `docs/experiments.md` の 002 の状態の更新は、vitcore-loco の次のブランチ exp/003 の最初の作業（vitcore-loco の MEMORY.md に記載済み）。
- multi-clone 0.1.3（2027-01-01、PR 9 を main にマージ、f2001cc。clone-init がサブの clone をセッションのルートの `.claude/settings.local.json` の `permissions.additionalDirectories` に登録し、以後の新しいセッションに自動で加える。ユーザーはデスクトップアプリから Remote Control でセッションを起動するため）。0.1.0 は 2026-12-21 新設。research-memory の拡張で、単独でも動く。research-memory との連携は「clone に MEMORY.md と logs/ があるか」で判定する。research-memory 0.4.3 以上は multi-clone の設定ファイル（`.multi-clone.local.json`）の `clones` を読み、ログ・編集の印・記録漏れの検出を clone ごとに行う（ファイルがなければ何もしない）。「research-memory をできるだけ変えない」は「根幹の機能に影響するものは変えない。multi-clone に必要なら変えてよい」という意味（ユーザー、2026-12-30）。
- 古くなりやすいので、この節は作業のたびに確かめて日付を更新する。

## 未検証（実際のセッションでしか確かめられないもの）

- Stop の AI 判定（prompt 型 hook）の精度と、トークン・待ち時間の負担。重ければ hooks.json から外してよいとユーザーに伝えてある。
- `fetch_bibtex.py` の実ネットワークでの取得（研究サーバーから doi.org / arxiv.org）。
- `personal-note` Skill で作ったノートが、Obsidian で崩れずに読めるか（callout・wikilink・図の埋め込み）。結果ノートの書式が実際のノートに合うか。
- Claude Code の auto mode や Projects の「Work locally」スレッドで、PreToolUse の承認（MEMORY.md）が確認を出すか。
- PostToolUse（record_edit.py）の印が、実際のセッションで期待どおりに付くか。
- Stop の AI 判定の (f)（ユーザーの指摘・好みが `docs/feedback.md` に未記録）が、応答の文面だけで拾えるか（0.4.1）。
- 0.4.3 の clone ごとの記録漏れの検出・編集の印（試験はスクリプトを直接動かしたものだけ）。
- 0.4.4 の `.claude/settings.json` の規則（`git reset *--hard*` など）が、実際のセッションで狙いどおりに当たるか（試験は JSON と template_diff.py の表示だけ）。
- 0.4.6 の research-init の決まり（multi-clone の節があれば複数 clone の記述を足す案に出さない）が、実際のアップグレードで効くか（試験は見出しの名指しだけ）。
- multi-clone 0.1.3 の自動の追加（`.claude/settings.local.json` の `additionalDirectories`）が、Remote Control の新しいセッションで効くか。このキーは信頼したフォルダでだけ効く。
- multi-clone 全体（実際のセッションでは未確認）。特に、`--add-dir` で加えた B への編集・コマンドで A の hook が呼ばれること（公式ドキュメントの「matcher はツール名で判定」「cwd は Claude の cd に追従、CLAUDE_PROJECT_DIR は起動フォルダのまま」からの推測）。
