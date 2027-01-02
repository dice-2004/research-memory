# 開発の経緯

> research-memory プラグインを作った会話（2026-10 〜 2026-11-01、claude.ai のチャット）の要点。新しい会話はここから続きを始める。
> 「決めた人」は特記がなければユーザー。AI の提案をユーザーが採用したものは「提案を採用」と書く。

## 1. 目的（最初の依頼）

研究室の研究サーバーで、VS Code の Remote-SSH 経由で Claude Code を使って研究を進める。そのとき次を満たす仕組みを、再利用できる形（プラグイン）で作る。

1. 研究の記憶がセッションをまたいで失われない。人（自分・指導教員）も経緯を追える。
2. 研究に合った考え方のルール（公平な比較、データリーク、事実と推測の区別、最新情報の確認）。
3. 研究で AI を使っても問題にならない使い方（論文は書かせない、出典の明記など）。

## 2. 設計の決定（主なもの）

| 決定 | 理由 | いつ |
|---|---|---|
| AI は論文・原稿を書かない。調査と研究作業だけ | 研究での AI 利用として許される範囲に限る | 初期 |
| AGENTS.md は薄く（必ず守ること・いつ何を使うか）、詳細は Skill と hooks に | 毎回読まれる文を短く保つ | 初期 |
| 記憶の分担: AGENTS.md（ルール）／MEMORY.md（今の状態、編集は承認制）／logs/YYYY-MM-DD.md（経緯、1日1ファイル、目次付き、追記のみ）／docs/（研究の背景・データ・文献） | 状態と経緯を混ぜない。推測が確定事項として固定されるのを人の目で防ぐ | 初期 |
| hooks で強制: SessionStart で MEMORY.md と当日ログの目次を渡す、Stop で記録漏れを止める（スクリプト＋AI判定）、PreCompact で会話の控え（14日で削除）、PreToolUse で MEMORY.md を承認制 | ルールを書くだけでは守られないため | 初期 |
| hooks は MEMORY.md と logs/ があるリポジトリでだけ動く。導入は `--scope local` | 研究と関係ないリポジトリや研究室の人に影響させない | 初期 |
| 文献管理は claude-scholar（MIT）の文献部分を参考に取り込む（1論文1ノート、根拠の強さ、BibTeX は DOI/arXiv からのみ、目次は自動生成）。全体の乗り換えはしない | 必要な部分だけ。Obsidian 連携は今は不要 | 初期 |
| AI だけが読む文は英語、人が読むものと記録は日本語 | トークン節約。記録は日本語で残したい | 0.2.0 |
| 「根拠上の問題には同意せず指摘する」を AGENTS.md に | 迎合を防ぐ | 0.2.1 |
| 機密情報の技術的な遮断は今は入れない（ルールのみ） | ユーザーの判断（「一旦要らない」） | 2026-10-08 |
| claude.ai / Claude Code の Projects のメモリは研究の記憶に使わない | 自分のマシンで動くスレッドはプロジェクトメモリを読まない。研究リポジトリは GitLab なのでクラウドのスレッドも使えない。承認制・記録の強制・経緯も残らない | 2026-10-27 |
| 配布は zip ではなく GitHub リポジトリ（dice-2004/research-memory）。サーバーは clone して `git pull` で更新 | 更新と逆輸入（サーバーでの変更の取り込み）を楽にする | 2026-11-01 |
| vitcore-loco で育った運用を逆輸入（0.3.0〜0.3.4）: 食い違いの申告、コミットは依頼制、CONTRIBUTING.md・how_to_run.md・experiments.md・results.md・decisions.md、結果の索引、MEMORY.md の古い判断の退避、見積もりは実行しない、最小差分、変更前に結論を示す、足したものは伝える | 実際の運用で必要になったもの | 2026-11-01 |
| 研究リポジトリのアップグレードの仕組み（research-init のアップグレードモード、template_version、版のタグ、古いとセッション開始時に通知） | 今後も同じ手順で更新できるように | 0.3.2 |
| エージェントの編集の記録（PostToolUse）と、未コミットの変更への `[agent …]` の印 | コミットを依頼制にしたので、AI の変更とユーザーの変更を取り違えやすい（vitcore-loco 2026-10-25 19:33 の懸念） | 0.3.3 |
| ブランチは一切削除しない（不採用は archive/ タグ） | README と CONTRIBUTING.md の矛盾をユーザーが「削除しない」で決着 | 0.3.5 |
| **変更を加えて実験をやり直すときは、新しいブランチと実験ID**（結果は新しい `exp-NNN_<名前>/`）。変更なしのやり直しは同じIDで、上書きになるなら先に確認 | ユーザーの決定（vitcore-loco の `results/exp-NNN_<名前>/` の形が一番よい） | 0.3.6 |
| Claude Code（remote-control を含む）はユーザーと**同じフォルダ・同じブランチ**で作業する（remote-control は `--spawn same-dir`）。Claude の作業中はユーザーは編集・ブランチ切り替えをしない。誤って作られた worktree と使い捨てのブランチだけは削除してよい | vitcore-loco で決めた運用（2026-11-10）をユーザーが逆輸入。0.3.7 の worktree 方式を置き換え | 0.3.8 |
| vitcore-loco の 0.3.6 以降の変更から汎用の部分を逆輸入（圧縮時の要約の指示、本文を読む、テストの結果で決める主体と明記、都合の悪い結果、区切りのまとめ、相対リンクの決まり、`thesis`/`paper`、各ブランチの概要 など）。研究固有の部分（Docker・個人ノート・Obsidian の運用）は外した | 研究側の差分をユーザーが貼り、Claude が仕分けてユーザーが了承（2026-12-16） | 0.3.9 |
| ユーザーの指摘・好みは `docs/feedback.md` に1件1行（日付・指摘・理由・次からどうするか・状態・ログ）。同じ指摘は行を増やさず日付を足し、2回目か「今後も」と言われたら AGENTS.md などへの追記を提案（承認後に状態を「ルール化済み」）。セッション開始時は「様子見」の行だけを渡す（新しい行から 1500 字まで。ほかの部分を押し出さないよう残りの字数で入れる。15件以上で見直しを促す）。ルール化を見送られた行は、ユーザーが言うまで提案し直さない。環境のつまずきは `docs/how_to_run.md` の「注意」。手順は research-log Skill §6、Stop の AI 判定に (f) を追加 | 1回きりの鋭い指摘や「なぜ直されたか」を残す場所がなかった（ログでは埋もれ、AGENTS.md に全部入れると太る）。全部を毎回読ませるとトークンを使う。提案をユーザーが採用（2026-12-29） | 0.4.1 |
| `watch` の既定から `outputs/` を外す | 実験の実行中に変わり続け、Stop hook が毎回止めるため（`results/` を外したのと同じ理由） | 0.3.6 |
| テンプレートとの差分はスクリプト（`template_diff.py`）で機械的に出し、Claude はその出力をもとに取捨選択を提案するだけにする。比べる相手は研究リポジトリの `template_version` の版（タグ、無ければ履歴からその版の最後のコミット）。研究の中身のファイルは構成だけ、`.claude/` の JSON はキーだけ出す | Claude が目でファイルを比べると見落とす（2026-12-16 に AGENTS.md からルールが消えていたのに気づきにくかった）。ユーザーの提案（2026-12-18）に、逆輸入で使っていた rmdiff.py をプラグインに入れる形で応えた（2026-12-29 実装の依頼） | 0.4.0 |
| 自分の理解用の個人ノートを作る `personal-note` Skill を足す（呼んだときだけ動く）。保存先は `personal_notes_dir`（既定 `.local/obsidian`、Git 管理外）。結果ノートは1つの書式（一言でいうと → 何をしたか・なぜ → 結果 → 分かったこと → 成果と状態 → 次）。ノートは記録の写しで、数値は元の記録へたどれるようにし、研究判断の根拠に引用しない。Obsidian（wikilink など）は個人ノートにだけ使い、記録（logs/・docs/）は普通の Markdown リンクのまま | ユーザーが Obsidian で作っている理解用のノートを見本として提供（2026-12-29）。要望は「結果の書式がノートごとにバラバラなのは醜いので統一」「何をしたか・なぜか・どういうものかまで詳しく」。構成と書き方だけを取り込み、研究の中身は入れていない。research-memory の中に置くことはユーザーが決めた。骨子・「自分の考え」への統一・呼んだときだけ動く形はユーザーが了承し、「節の順はどちらでもよい。理解するのに不十分でなければよい」とした（2026-12-29）ので、Skill に「ノートだけで理解できるか」の基準を足した | 0.4.2 |
| 研究の記録はブランチごとのもの。clone を複数並べて使うとき（multi-clone の設定 `.multi-clone.local.json` があるとき）は、research-memory の hook がその `clones` を読み、ほかの clone の今日のログの場所と未コミットの変更を起動時に出し、編集の印（PostToolUse）と記録漏れの検出（Stop のスクリプト）を clone ごとに行う（B の変更は B の今日のログと比べる。B は Claude が触っていない間はユーザーが自由に使うので、Claude がファイル編集ツールで B の監視対象を変えたときだけ止める）。research-log Skill は、作業した clone のログに書かせる。MEMORY.md はセッションのルートだけ。ログの自動マージはしない。設定ファイルがなければ今までどおり | 2026-12-29 の自己点検で、research-log が「起動時に渡された今日のログ（A のもの）」に書かせる指示と、multi-clone の「B の作業は B の logs/ に」が食い違い、B の編集は記録漏れの検出の対象外（12-18 に見送り）と分かった。ユーザーの決定（2026-12-30）:「ログはそのブランチのものなので A・B それぞれに書くのが筋」「記録漏れの検出は動作に影響するので直す」 | 0.4.3 |
| CONTRIBUTING.md・AGENTS.md の「Claude Code との作業場所」の決まり（同じフォルダ・同じブランチ、開始時の pwd とブランチの確認、作業中はユーザーが触らない）を、1つの clone でも複数の clone でも通る書き方にする（clone ごとに別のブランチ、別の clone に移る前にも確認、Claude が触っていない clone はユーザーが使ってよい） | multi-clone の clone-init が「優先する節」を足す形だけだと、テンプレートの決まりと二重になる。ユーザー（2026-12-30）:「research-memory をできるだけ変えない」は「根幹の機能に影響するものは変えない。multi-clone に必要なら変えてよい」という意味 | 0.4.3 |
| 不採用のブランチも main（master）にマージする。不採用の印が要るときは `archive/` タグ | ユーザーの運用（2026-12-30「不採用ブランチも結局はメインにマージする。タグを付けるかもしれないくらい」）。CONTRIBUTING.md・experiments.md・README に、マージしない前提の記述（ログは手で main にコピー）があった | 0.4.3 |
| vitcore-loco の 0.3.6 以降の変更から汎用の部分を逆輸入（第4弾）: MR（PR）とそのためのプッシュも依頼制・マージはユーザー、hook や許可の設定で止められたら別の書き方で避けずに伝える、不慣れな分野は用語を並べるだけにしない、自分の実験のコードは前の実験IDの結果を読み自分の実験IDのフォルダに書く、目で確かめる図は見るためだけ（手法の選択に使わない）、results.md の列名を「何の結果か」に。研究固有の部分（Docker の手順・個人ノートの番号・用語集の運用）は外した | 研究側の差分（template_diff.py の出力）をユーザーが貼り、Claude が仕分けてユーザーが了承（2026-12-31） | 0.4.4 |
| 実験の結果が出たら、個人ノートは Claude が直接書かず、`/research-memory:personal-note` の実行を案内する（AGENTS.md §5、how_to_run.md §4、experiment Skill §7） | vitcore-loco は「Claude が個人ノートに必ず書く」運用だったが、テンプレートの personal-note は呼んだときだけ動く。違いはコマンドを1回打つ手間と、書式が Skill の見本にそろうこと。ユーザー「大差ないので、どちらでもよい」（2026-12-31）を受け、案内する形にした | 0.4.4 |
| 起動時の archive タグの確認で、MEMORY.md に加えて `docs/decisions.md` も見る（research-memory と multi-clone） | テンプレートの決まりどおり却下の行を decisions.md に移すと、毎回「未記録」と出ていた。vitcore-loco が CONTRIBUTING.md からこの説明を消していたことから気づいた（2026-12-30） | 0.4.4 |
| multi-clone の clone-init が、サブの clone の絶対パスをセッションのルートの `.claude/settings.local.json`（コミットしない）の `permissions.additionalDirectories` に書く（`add_dirs.py`、承認制、足すだけ）。以後、ルートで起動する新しいセッションに、CLI・Remote Control・デスクトップアプリのどれから起動してもサブが加わる。起動時に、登録されていないサブの clone と、worktree で開いたセッション（multi-clone が効かない）を知らせる | ユーザーはデスクトップアプリから Remote Control 経由でセッションを起動するので `--add-dir` を渡す場面がない。ユーザー（2027-01-01）:「今後も使うんだからそれは自動でやってほしい」「clone-init をやったら新しいセッションを作った時に二つ目のリポジトリが常に追加されるようにする」 | multi-clone 0.1.3 |
| MEMORY.md の見直し方を `docs/memory_rules.md`（テンプレート新設）に置く: 節ごとに「古くなったら書き換える・まとめる・消す・どこへ移す」の表。実験ごとの行は直近の2つまで詳しく、それより前は experiments.md・results.md を指す1行に。AGENTS.md §5 の長い1文はこのファイルを指す1行に置き換え、research-log Skill §4・decisions.md からも指す | vitcore-loco で 2026-12-16 に作り、12-29 に AGENTS.md から移したもの（記事の点検 #6「AGENTS.md の重複」と同じ方向）。研究固有の部分がほぼない。ユーザーが「両方入れる」を選んだ（2026-12-31） | 0.4.4 |
| 取り消せない操作は `.claude/settings.json` の deny、承認が要る操作は ask で止める（テンプレート `claude-settings.json`）。research-init が置き場所を研究に合わせ（data・結果の置き場・個人ノート、他人のコードのフォルダ）、既存の規則は消さずに足りない規則だけを承認つきで足す。template_diff.py は deny・ask の規則だけを比べる（allow はテンプレートの規則と同じものだけ、ほかのキーは出さない）。読み取りの禁止（機密の遮断）は入れない | 記事の点検 #1（取り消せない操作が文章のルールだけで守られている）。vitcore-loco が 12-29 に同じ方向の設定を入れていた。ask は auto mode でも確認を出す（code.claude.com/docs/en/permissions、12-31 確認）。vitcore-loco の `git * --hard*` は `*` がサブコマンドの前にあるので `git reset *--hard*` に、引数なしの `git push` は `git push *` が当たるので省いた。ユーザーが「両方入れる」を選んだ（2026-12-31） | 0.4.4 |

## 3. 検討して採らなかったもの

| 案 | 採らなかった理由 |
|---|---|
| claude-scholar への全面的な乗り換え | 研究記録の仕組みはこちらが合っている。文献部分だけ取り込んだ |
| すべてのファイルを英語で書く | 記録は日本語で残したい。AI だけが読む部分だけ英語にした |
| Projects のプロジェクトメモリで研究の記憶を持つ | 上の表のとおり |
| `watch` に `results/` を入れる | 実行中に変わり続ける（vitcore-loco 2026-10-25 19:42 の決定）。0.3.4 の提案から除外 |
| マージのたびに `exp-NNN` タグを機械的に付ける | 人が判断して付ける運用にした（2026-11-01） |
| マージ後・不採用でブランチを削除する | 一切削除しない（0.3.5） |
| Claude Code の worktree と使い捨てのブランチの上で作業し、規則どおりの名前に変える（0.3.7） | 使い捨てのブランチと取り違えやすい。同じフォルダ・同じブランチ方式に変更（0.3.8、2026-11-10） |
| 運用ルールを auto memory に置く | Git に残らず、ほかのサーバーや人に伝わらない。リポジトリに書く |
| 個人ノートの作り方を `research-log` に混ぜる | 記録は AI と共有する正本、ノートは自分の理解用で目的が違う。別の Skill（personal-note）にした（2026-12-29） |
| 個人ノートを別プラグインにする | `docs/results.md` などを元に書くので、同じプラグインのほうが管理が楽。呼んだときだけ動くので、使わなければ何も起きない（2026-12-29） |
| `scripts/save_run_info.sh`（vitcore-loco）の取り込み | Docker の運用に依存している。汎用化が必要になったら検討 |
| ログの `merge=union`（0.3.x まで research-init が `.gitattributes` に追加） | 両方のブランチが追記したブロックの末尾が同じだと、共通の行がまとめられ、片方の本文が黙って消える（2026-12-18 に実験で確認）。時刻順にもならない。0.4.0 で廃止し、衝突は手で解消する（ユーザーの決定） |
| 2つの clone の運用で、ログを clone ごとに別ファイルにする | ユーザーが「絶対になし」（2026-12-18）。同じ日のファイルを両方で書き、マージで両方残す |
| ログ専用のマージドライバ・目次を作り直す補助スクリプト | 衝突は手で直せる（ユーザー、2026-12-18）。手順は research-log Skill の 2a。面倒になったら再検討 |

- （2026-12-21）複数 clone の運用は research-memory の拡張だが別プラグイン（multi-clone）にする（ユーザーの方針）。research-memory を使わない人も単独で使える。research-memory はできるだけ変えない（残したのは merge=union の廃止と CLAUDE_PROJECT_DIR 優先だけ）。計測中の clone は、ファイル編集は止め、Bash は確認（ユーザーの決定）。
- （2026-12-30）「research-memory はできるだけ変えない」の真意は「根幹の機能に影響するものは変えない。multi-clone を使ううえで必要なら変えてよい」。ユーザーの言葉では「research-memory を複製しているような感じ。multi の下に research-memory がある」。0.4.3 で、ログ・編集の印・記録漏れの検出を clone ごとにした。research-memory が multi-clone の設定ファイルを読むが、ファイルがなければ何も変わらない。

## 4. 版の履歴

| 版 | コミット | 内容 |
|---|---|---|
| 0.1.0 | （zip 配布） | 記憶の仕組み（hooks・Skill・テンプレート） |
| 0.2.0 | （zip 配布） | literature Skill、AI だけが読む文を英語に |
| 0.2.1 | （zip 配布） | 同意せず指摘するルール |
| 0.3.0 | 71f216a | GitHub で配布、vitcore-loco からの逆輸入（第1弾） |
| 0.3.1 | e756a9b | テンプレートを vitcore-loco の実物に合わせる |
| 0.3.2 | 75cd063 | アップグレードの仕組み |
| 0.3.3 | 825a6af | ログからの教訓、エージェントの編集の記録、git status の不具合修正 |
| 0.3.4 | b3f80b4 | auto memory からの汎用ルール |
| 0.3.5 | ddf716c | ブランチは一切削除しない |
| 0.3.6 | 8a53de0 | サブエージェントのレビューで見つかった不具合の修正: hook の同時実行で state.json の記録が消える、日本語のファイル名に印が付かない、`outputs/` の監視、AI が勝手にコミットしうる手順、生成ファイルの統合、実験IDの決まり、古い README-use 等。試験を23項目に |
| 0.3.7 | c9f4506 | worktree の運用（AGENTS.md の表に1行、CONTRIBUTING.md に「Claude Code の作業場所」の節） |
| 0.3.8 | 7f4f9b7 | Claude Code の作業場所を同じフォルダ・同じブランチ方式に変更（worktree 方式を廃止） |
| 0.3.9 | f5ae922 | vitcore-loco からの逆輸入（第3弾）: CLAUDE.md の Compact instructions、AGENTS.md のルール5つ、CONTRIBUTING.md の種別とスコープ、experiments.md の「各ブランチの概要」、decisions.md・how_to_run.md の補足、research-init の `watch` の助言 |
| 0.4.0 | ed63d4c | ログの `merge=union` を廃止（アップグレード時に外すよう提案）し、research-log Skill にログの衝突の直し方（2a）。hook の基準を `CLAUDE_PROJECT_DIR` 優先に（追加ディレクトリやサブフォルダに cd しても基準が変わらない）。2つの clone の運用は別プラグイン multi-clone に分けた。テンプレートとの差分を出す `research-init/scripts/template_diff.py`（アップグレードの最初に実行。逆輸入にも使う。2026-12-29 追加、版は 0.4.0 のまま） |
| 0.4.1 | 41bfee0 | ユーザーの指摘・好みの記録 `docs/feedback.md`（テンプレート新設、AGENTS.md の §3・§5、CLAUDE.md の Compact instructions、how_to_run.md の「注意」の説明、research-log Skill §6、SessionStart で「様子見」の行を渡す、Stop の AI 判定に (f)、experiment Skill に環境のつまずきを how_to_run.md へ書く提案）。試験に9項目 |
| multi-clone 0.1.0 | ed63d4c | 新設。clone を複数並べて1セッションで使う: 起動時の表示、計測中の clone の保護（ファイル編集は deny、Bash は ask）、計測中のほかの clone の重い処理は ask、branch-number、clone-init（規則の書き換え案、承認制）、measure。research-memory と一緒ならサブのログ目次・MEMORY.md の承認・archive タグ |
| 0.4.2 | c47699f | `personal-note` Skill（個人ノート。templates/ に索引・用語集・結果・検討・調査・資料の解説の見本）、`.research-memory.json` の `personal_notes_dir`、AGENTS.md の「いつ何を使うか」に1行、Stop の AI 判定の対象外にノート作りを追加、literature Skill に個人ノートは別と一言 |
| 0.4.3 | ca9201a | 2つの clone の運用で、ログ・編集の印・記録漏れの検出を clone ごとに（common.py の `sub_roots`、record_edit.py・stop_check.py・session_start.py、research-log Skill §2）。CONTRIBUTING.md・AGENTS.md の「Claude Code との作業場所」を複数 clone でも通る形に。不採用のブランチも main にマージする運用に合わせる（CONTRIBUTING.md・experiments.md・README・README-use）。ほかの clone の失敗（.git に書けないなど）でセッションのルートの hook を止めない。試験に15項目 |
| multi-clone 0.1.1 | ca9201a | clone-init: research-memory 0.4.3 以上のテンプレートの決まりはそのまま使い、足りない項目だけ足す。計測中でないときに実行。README に research-memory 0.4.3 との分担 |
| 0.4.4 | 761ca26 | vitcore-loco からの逆輸入（第4弾）: AGENTS.md §2・§3・§4・§5、how_to_run.md §2〜§4、results.md の列名、`docs/memory_rules.md`（新設）、`claude-settings.json`（新設。research-init の C で `.claude/settings.json` に足す）、research-log Skill §4、decisions.md の冒頭。template_diff.py: settings.json の規則の比較、比べた版の後に増えたテンプレートが研究側にもとからあれば今のテンプレートと比べる。個人ノートは personal-note の実行を案内する形に（experiment Skill §7 も）。起動時の archive タグの確認で docs/decisions.md も見る（CONTRIBUTING.md・README・README-use の説明も）。試験に5項目 |
| multi-clone 0.1.2 | 761ca26 | サブの clone の archive タグの確認で、主の docs/decisions.md も見る。試験に1項目 |
| 0.4.5 | f2001cc | テンプレートの CONTRIBUTING.md「Claude Code との作業場所」: ほかの clone は `--add-dir` ではなく、multi-clone の clone-init でメインの clone の `.claude/settings.local.json` に登録して新しいセッションに自動で加える、と書き換え（この1文だけ） |
| multi-clone 0.1.3 | f2001cc | clone-init でサブの clone を `.claude/settings.local.json` の `permissions.additionalDirectories` に登録する（`skills/clone-init/scripts/add_dirs.py`。表示だけ→`--apply` で書く。`.git/info/exclude` にも足す）。起動時に、登録されていないサブの clone・信頼していないフォルダの可能性・worktree で開いたセッションを知らせる。README の導入を Remote Control・デスクトップアプリ向けに。試験に16項目 |
| 0.4.6 | 4902f3a | research-init の Upgrade（B-4）: CONTRIBUTING.md などに multi-clone の clone-init が足した節があれば、テンプレートの複数 clone の記述（CONTRIBUTING.md「Claude Code との作業場所」と、そこを指す AGENTS.md の行の括弧書き）はあるものとみなし、足す・戻す案に出さない（vitcore-loco は 12/31 の research-init でその1文を取り込まず、1/2 に clone-init が節を足したため、次のアップグレードで同じ中身を足す案が出うる）。試験に1項目（その節の見出しを research-init が名指ししているか） |

## 5. 未解決・未検証

- Stop の AI 判定の精度と負担（重ければ外す）。
- `fetch_bibtex.py` の実ネットワークでの動作。
- auto mode・Projects の「Work locally」での PreToolUse の承認の挙動。
- PostToolUse の印の、実際のセッションでの挙動。
- （2026-11-01 16:05 時点）vitcore-loco は 0.3.6 まで取り込み済みで、`chore/002_update-research-memory` は master にマージ済み（ユーザーの連絡）。マージ後の experiments.md の 002 の更新は、次のブランチ exp/003 の最初の作業（vitcore-loco 側の MEMORY.md に記載済み）。
- （2026-12-16）vitcore-loco の AGENTS.md から、テンプレートの「同意せず指摘する」ルール、冒頭の「黙って合わせず」、§6 の experiments.md のチェックが消えている。次のアップグレードで戻すことをユーザーに提案済み。vitcore-loco は template_version 0.3.6。（2026-12-30 の差分でも、前の2つは消えたまま。§6 は how_to_run.md §4 を指す形で戻っていた。ユーザーはわざと消したのではなく、ユーザーが押し通した場面で Claude が書き換えた可能性がある、とのこと。戻すことにユーザーが同意（2026-12-31）。次の research-init で戻す。）
- vitcore-loco の `.gitattributes` に `merge=union` の行が残っている（2026-12-30 の差分で確認）。次のアップグレードで外す（0.4.0）。2つの clone の運用（multi-clone）の未検証事項は `plugins/multi-clone/` 側に書く。
- clone ごとの記録漏れの検出・編集の印・ほかの clone のログの表示（0.4.3）は、hook のスクリプトを直接動かす試験だけ。実際のセッションでは未確認。
- Stop の AI 判定の (f)（ユーザーの指摘・好みの記録漏れ）の精度。判定のプロンプトは応答の文面（last_assistant_message）だけを読ませる（ユーザーの発言は読ませていない）ので、Claude が指摘を受け入れたと文面に出ないと検出できない（0.4.1）。
- `personal-note` で作ったノートが Obsidian で崩れずに読めるか、結果ノートの書式が実際のノートに合うか（実際のセッションで未確認）。
- 0.4.4 の `.claude/settings.json` の規則（`git reset *--hard*`・`git push * +*` など）が、実際のセッションで狙いどおりに当たるか。multi-clone のサブの clone では Edit の規則（`/data/**` など）は効かない見込み（Bash の規則は効く）【推測】。
- multi-clone 0.1.3 の自動の追加: A の `.claude/settings.local.json` の `additionalDirectories` で、Remote Control（デスクトップアプリから起動）の新しいセッションに B が加わるかは、実機で未確認。プロジェクトの設定のこのキーは信頼したフォルダでだけ効く（公式ドキュメント、開発環境の Claude Code 2.1.358 の表示でも確認）。ユーザーの設定に書けば信頼に関係なく加わる（同じく開発環境で確認）。
- `guard_memory.py` は `git pull` / `git switch` / `git cherry-pick` による MEMORY.md の変更を検出しない（レビューで指摘。実害は小さいので保留）。

## 6. やりたいこと（ユーザーが言えば着手。勝手には始めない）

- セッションの切り替えどきを知らせる仕組み（日付の変更・圧縮の発生・記録の完了を見て、Stop で1回だけ知らせる）。2026-10-27 に検討、手動運用で様子見。
- 機密の遮断（permissions.deny で .env・data/ の読み取り禁止、シークレットの検出 hook、研究リポジトリでの WebSearch の禁止、`sensitive_paths`）。2026-10-08 にユーザーが見送り。（取り消せない操作の deny・ask は 0.4.4 で入れた。読み取りの禁止は入れていない）
- 執筆の段階での `docs/claims.md`（論文・発表の数値 → 根拠の実験ID）。テンプレートは未作成。
- 外部 Skill の同梱（grill-me、skill-creator、verification-before-completion など）。提案したが未決定。
- claude-scholar の results-analysis・experiment-reproducibility などの取り込み（中身を読んでから）。
- 個人ノートの書式の確認スクリプト（結果ノートの見出しの順・wikilink の切れ・出典の抜けを検出）。personal-note を使ってみて、要れば作る（2026-12-29 に Claude が提案、未決定）。
