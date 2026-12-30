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
| AGENTS.md・CONTRIBUTING.md などの規則を、複数 clone の運用に合わせる案を出す（clone-init、承認制） | ○ | ○ |
| 起動時に、サブの clone の当日のログの目次を表示し、サブの記録はサブの logs/ に書かせる | － | ○ |
| サブの clone の MEMORY.md の編集で承認を求める | － | ○ |
| サブの clone にだけある、未記録の archive タグを知らせる | － | ○ |
| サブの clone での Claude の編集に印を付け、記録漏れをサブの logs/ と比べて検出する（research-memory 0.4.3 以上の hook が、この設定ファイルを読んで行う。サブは Claude がファイル編集ツールで変えたときだけ対象。ユーザーの作業では止めない） | － | ○ |

research-memory と一緒かどうかは、その clone に `MEMORY.md` と `logs/` があるかで判断します（research-memory の hook と同じ条件です）。research-memory 0.4.3 以上は、この設定ファイルの `clones` を読んで、ログ・編集の印・記録漏れの検出を clone ごとに行います（ログはブランチごとのものなので）。MEMORY.md はセッションのルートの clone だけで更新します。

## 導入

1. マーケットプレイス（research-tools）から `multi-clone` を、**セッションを起動する clone（A）だけ**に入れます。例: A で `claude plugin install multi-clone@research-tools --scope local`。
2. A でセッションを起動し、B を加えます: `claude --add-dir ../B`（起動後なら `/add-dir ../B`）。
3. `/multi-clone:clone-init` を実行します。設定ファイル `.multi-clone.local.json` を A に作り、規則の書き換え案を出します。

```json
{ "clones": { "A": ".", "B": "../B" } }
```

設定ファイルがないリポジトリでは、このプラグインは何もしません。

### hook はどこで動くか

hook は、プラグインを有効にしたプロジェクト（A）で起動したセッションの中で動きます。そのセッションで Claude が B のファイルを編集したり、B でコマンドを実行したりしたときも、A の hook が受け取って判定します（hook は操作の対象のフォルダではなく、ツールの種類で呼ばれるため）。B で別にセッションを起動したときは、B でプラグインを有効にしていなければ動きません。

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

- 実際の Claude Code のセッションでの動作（試験は hook のスクリプトを直接動かしたものだけ）。特に、`--add-dir` で加えた B への編集・コマンドで、A の hook が呼ばれること（公式ドキュメントの記述からの推測）。
- Skill のスクリプトの実行（Bash）に `CLAUDE_PROJECT_DIR` が渡るかは未確認のため、Skill では `--root` でセッションのルートを渡しています。
- research-memory 0.4.3 との連携（サブの clone のログの表示・編集の印・記録漏れの検出）も、hook のスクリプトを直接動かす試験だけです。Claude が Bash だけでサブのコードを変えた場合は、記録漏れの検出の対象になりません。
