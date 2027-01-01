<!-- multi-clone の clone-init が提案する節の見本。<...> を埋めて、規則を置いているファイルに足す。 -->

## 複数の clone での作業（multi-clone）

同じリポジトリの clone を複数並べて使うときの決まり。使っている間は、「同じフォルダ・同じブランチで作業する」などの1つのフォルダを前提にした決まりより、この節を優先する。

- **clone と役割**: <A（`<パス>`）: セッションのルート>、<B（`<パス>`）: サブ>。一覧はセッションのルートの `.multi-clone.local.json`（Git では管理しない）。Claude のセッションはルートで1つだけ起動する。サブはルートの `.claude/settings.local.json`（Git では管理しない）の `permissions.additionalDirectories` に登録してあるので、新しいセッションに自動で加わる（clone-init で設定。Remote Control は `--spawn same-dir` で起動する）。
- **ブランチ**: clone ごとに別のブランチで作業する。同じブランチを2つの clone で開かない。新しいブランチの番号は、すべての clone と origin を見て決める（branch-number Skill）。
- **作業の前の確認**: Claude は、clone に入って作業する前に、その clone で `pwd` と `git branch --show-current` を確かめる。
- **計測中**: どの clone で計測しているかを記録する（measure Skill）。計測中の clone のコードは編集しない（結果と記録は書いてよい）。ほかの clone では、GPU を使う試し実行・テスト・学習など重い処理をしない。同じマシンで動かすと計測結果が変わるため。
- **結果と記録**: results/ などの結果と記録は clone ごとに持ち、共有しない。計測・作業をした clone（ブランチ）に書く。
- **同時に触らない**: Claude が作業している clone では、ユーザーはファイルの編集とブランチの切り替えをしない（見るのはよい）。Claude が触っていない clone は、ユーザーが自由に使ってよい。
- **research-memory を使う場合**（使わないなら消す）: MEMORY.md はセッションのルートの clone だけで更新する。ログは作業した clone の `logs/` に書く。同じ日のログを両方のブランチで書くとマージで衝突するので、両方のブロックを残して時刻順に並べ、目次もそろえる。
- **Git 管理外のもの**: <datasets/・モデルのキャッシュなど> は、clone ごとにコピーかシンボリックリンクで用意する。
