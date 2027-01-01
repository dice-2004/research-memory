# multi-clone

同じリポジトリの clone を複数（例: A と B）並べて、1つの Claude Code セッションで扱うためのプラグインです。A で実験を計測している間に、B で次の実装を進める、といった使い方を想定しています。

- 単独で使えます。research-memory と一緒に入れると、B のログの表示などの連携も働きます。
- Python 3.9 以上の標準ライブラリだけで動きます。

## できること

| 機能 | 単独 | research-memory と一緒 |
|---|---|---|
| 起動時に、全部の clone のパス・ブランチ・計測中かを表示し、決まりを Claude に伝える | ○ | ○ |
| 計測中の clone のコードを Claude が編集しようとしたら止める（結果・記録の置き場は書ける） | ○ | ○ |
| 計測中に、ほかの clone で重い処理（学習・テスト・GPU の試し実行など）を実行する前に確認を求める | ○ | ○ |
| 次のブランチの通し番号を、全部の clone と origin から出す（branch-number） | ○ | ○ |
| サブの clone を、新しいセッションに自動で加わるよう登録する（clone-init、承認制。起動時に、登録されていない clone と、worktree で開いたセッションを知らせる） | ○ | ○ |
| AGENTS.md・CONTRIBUTING.md などの規則を、複数 clone の運用に合わせる案を出す（clone-init、承認制） | ○ | ○ |
| 起動時に、サブの clone の当日のログの目次を表示し、サブの記録はサブの logs/ に書かせる | － | ○ |
| サブの clone の MEMORY.md の編集で承認を求める | － | ○ |
| サブの clone にだけある、未記録の archive タグを知らせる | － | ○ |
| サブの clone での Claude の編集に印を付け、記録漏れをサブの logs/ と比べて検出する（research-memory 0.4.3 以上の hook が、この設定ファイルを読んで行う。サブは Claude がファイル編集ツールで変えたときだけ対象。ユーザーの作業では止めない） | － | ○ |

research-memory と一緒かどうかは、その clone に `MEMORY.md` と `logs/` があるかで判断します（research-memory の hook と同じ条件です）。research-memory 0.4.3 以上は、この設定ファイルの `clones` を読んで、ログ・編集の印・記録漏れの検出を clone ごとに行います（ログはブランチごとのものなので）。MEMORY.md はセッションのルートの clone だけで更新します。

## 導入

1. マーケットプレイス（research-tools）から `multi-clone` を、**セッションを起動する clone（A）だけ**に入れます。例: A で `claude plugin install multi-clone@research-tools --scope local`。
2. A でセッションを起動し（`claude`・Remote Control・デスクトップアプリのどれでも）、`/multi-clone:clone-init` を一度だけ実行します。承認すると、次の3つを書きます。
   - 設定ファイル `.multi-clone.local.json`（A に置く）
   - A の `.claude/settings.local.json` の `permissions.additionalDirectories` に B の絶対パス（ほかの設定はそのまま）
   - `.git/info/exclude` に上の2つのファイル（どちらもこのマシンだけの設定なので、コミットしない）
3. 以後、A で起動する新しいセッションには、B が自動で加わります。`--add-dir` や `/add-dir` は要りません。clone-init を実行したセッションにはまだ加わっていないので、そのセッションで B を使うなら `/add-dir ../B` を一度実行するか、新しいセッションを起動します。
4. clone-init は、AGENTS.md・CONTRIBUTING.md などの規則の書き換え案も出します（承認してから書きます）。

```json
{ "clones": { "A": ".", "B": "../B" } }
```

A の `.claude/settings.local.json`（clone-init が足す部分）:

```json
{ "permissions": { "additionalDirectories": ["/home/<user>/research/B"] } }
```

設定ファイルがないリポジトリでは、このプラグインは何もしません。clone を増やす・移すときは、`.multi-clone.local.json` を直して clone-init をもう一度実行します（登録は足すだけで、古いパスは消しません。消すときは `.claude/settings.local.json` から手で消します）。

### Remote Control・デスクトップアプリから使うとき

- `claude remote-control` は A で起動し、`--spawn same-dir`（既定）のままにします。`--spawn worktree` にすると、セッションごとに別の worktree で開き、そこには `.multi-clone.local.json` がないので、このプラグインは働きません（起動時にそう知らせます）。
- デスクトップアプリや claude.ai から Remote Control 経由で起動したセッションも、A で起動したセッションなので、A の `.claude/settings.local.json` が読まれ、B が加わります【推測: 公式ドキュメントには「プロジェクトの設定は Remote Control でも使える」としか書かれていません。下の「未検証」】。
- プロジェクトの設定ファイルの `additionalDirectories` は、Claude Code で**信頼したフォルダでだけ**効きます（公式ドキュメント）。A で一度 `claude` を起動して信頼の確認に答えてあれば大丈夫です（Remote Control を A で起動できているなら、信頼済みのはずです）。それでも B が加わらないときは、B のパスを `~/.claude/settings.json`（ユーザーの設定）の `permissions.additionalDirectories` に書けば加わります。ただし、その場合はどのフォルダで起動したセッションにも B が加わります。

### hook はどこで動くか

hook は、プラグインを有効にしたプロジェクト（A）で起動したセッションの中で動きます。そのセッションで Claude が B のファイルを編集したり、B でコマンドを実行したりしたときも、A の hook が受け取って判定します（hook は操作の対象のフォルダではなく、ツールの種類で呼ばれるため）。B を設定（`additionalDirectories`）で加えても、`--add-dir` で加えても同じです。B で別にセッションを起動したときは、B でプラグインを有効にしていなければ動きません。

## 計測の記録

計測を始めるときに Claude に「A で計測を始める」と伝えると、measure Skill で記録します。終わったら「計測が終わった」と伝えます。状態は A の `.git/multi-clone/state.json` に置かれ、コミットされません。

## 設定（`.multi-clone.local.json`）

| キー | 既定値 | 意味 |
|---|---|---|
| `clones` | （必須） | clone の名前 → パス。相対パスはセッションのルートから見たパス |
| `heavy_commands` | python・pytest・torchrun・`bash *.sh`・docker run など | 計測中に、ほかの clone で実行する前に確認を求めるコマンド（正規表現） |
| `measure_writable` | logs・docs・MEMORY.md・results・outputs | 計測中の clone でも Claude が書いてよいパス |
| `branch_number_pattern` | `^(?:[^/]+/)+(\d{3})_` | ブランチ名から通し番号を取り出す正規表現 |

## 限界

- Bash の判定は、コマンドの文字列から大まかに推定しています（cd の先・`git -C`・パスらしい引数を見る）。変数や別のスクリプトの中で clone を触る場合は見逃します。確認が多すぎる・少なすぎるときは `heavy_commands` を調整してください。
- research-memory 0.4.2 以前と一緒に使うと、記録漏れの検出と編集の印はセッションのルート（A）だけです。
- 設定ファイルが壊れていると保護は外れます（起動時に知らせます）。

## 未検証

- 実際の Claude Code のセッションでの動作（試験は hook のスクリプトを直接動かしたものだけ）。特に、追加のディレクトリとして加えた B への編集・コマンドで、A の hook が呼ばれること（公式ドキュメントの記述からの推測）。
- A の `.claude/settings.local.json` の `additionalDirectories` で、Remote Control（デスクトップアプリ・claude.ai から起動したもの）の新しいセッションに B が加わること。確かめたのは次のところまで（2027-01-01）。公式ドキュメント: 「設定ファイルの `permissions.additionalDirectories` で追加のディレクトリを指定できる」「プロジェクトの設定のこのキーは信頼したフォルダでだけ効く」「プロジェクトの設定は Remote Control でも使える」。Claude Code 2.1.358 を開発環境で `claude -p` で動かした結果: ユーザーの設定に書くと `--add-dir` と同じく加わる。`.claude/settings.local.json` に書いたものは読まれるが、その環境はフォルダの信頼を無視する設定だったため「信頼がないので無視する」と出た（信頼したフォルダでの動作は未確認）。
- 追加のディレクトリからは、B の CLAUDE.md は読まれません（公式ドキュメントでは、環境変数 `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1` のときだけ）。A と B は同じリポジトリなので、A の CLAUDE.md・AGENTS.md が使われます。ブランチで規則が違うときは注意してください。
- 逆に、B の `.claude/skills/`・`.claude/commands/`・`.claude/agents/` は読まれます（公式ドキュメント。設定で加えた場合は `.claude/settings.local.json` に書いたときだけ）。研究リポジトリがこれらを持っていると、A と B の同じ名前の Skill が2つ並ぶかもしれません（未確認。`--add-dir` でも同じ）。
- Skill のスクリプトの実行（Bash）に `CLAUDE_PROJECT_DIR` が渡るかは未確認のため、Skill では `--root` でセッションのルートを渡しています。
- research-memory 0.4.3 との連携（サブの clone のログの表示・編集の印・記録漏れの検出）も、hook のスクリプトを直接動かす試験だけです。Claude が Bash だけでサブのコードを変えた場合は、記録漏れの検出の対象になりません。
