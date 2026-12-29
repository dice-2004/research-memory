"""次のブランチの通し番号を出す（multi-clone）。

すべての clone のローカルのブランチ・リモート追跡ブランチ・タグと、origin の実際のブランチ一覧
とタグ（git ls-remote）を見て、使われている最大の番号に1を足す。
使い方: python3 next_number.py [--no-remote] [--root <セッションのルート>]
設定ファイルがなければ、今のリポジトリだけを見る。
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from common import DEFAULT_CONFIG, clones, load_config, run_git, session_root  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="次のブランチの通し番号を出す")
    ap.add_argument("--no-remote", action="store_true", help="origin に問い合わせない")
    ap.add_argument("--root")
    a = ap.parse_args()
    if a.root:
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    root = session_root({"cwd": a.root} if a.root else {})
    cfg, problems = load_config(root)
    if not cfg:
        cfg = dict(DEFAULT_CONFIG)
        print(f"注意: 設定ファイル（{root}/.multi-clone.local.json）を使えないため、このリポジトリだけを見ています。"
              "複数の clone を見るには --root にセッションのルートを渡してください。" + (f"（{'; '.join(problems)}）" if problems else ""))
    pat = re.compile(cfg.get("branch_number_pattern") or DEFAULT_CONFIG["branch_number_pattern"])
    if pat.groups < 1:
        print("branch_number_pattern にグループ（番号の部分）がありません。設定を直してください。")
        return 1
    cl = clones(root, cfg)
    found = {}  # 番号 → [(どこで, 名前)]
    warn = []

    def add(n_src, name):
        short = re.sub(r"^(refs/heads/|refs/remotes/[^/]+/|refs/tags/archive/|refs/tags/|archive/)", "", name)
        m = pat.search(short)
        if m:
            found.setdefault(int(m.group(1)), []).append((n_src, name))

    for cname, path, _ in cl:
        refs = run_git(["for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags"], path) or ""
        for r in refs.split():
            add(cname, r)
    if not a.no_remote:
        out = run_git(["ls-remote", "--heads", "--tags", "origin"], cl[0][1], timeout=30)
        if out is None:
            warn.append("origin のブランチ一覧を取得できませんでした（ネットワークか認証）。手元の情報だけで数えています。")
        else:
            for line in out.splitlines():
                parts = line.split()
                if len(parts) == 2 and not parts[1].endswith("^{}"):
                    add("origin", parts[1])
    for w in warn:
        print("注意: " + w)
    if not found:
        print("番号付きのブランチは見つかりませんでした。次の番号: 000")
        return 0
    top = max(found)
    print(f"使われている最大の番号: {top:03d}（{', '.join(sorted({f'{s}:{n}' for s, n in found[top]}))}）")
    print(f"次の番号: {top + 1:03d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
