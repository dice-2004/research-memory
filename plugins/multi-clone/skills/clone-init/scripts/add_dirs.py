"""サブの clone を、新しいセッションに自動で加わるよう登録する（multi-clone の clone-init）。

使い方:
  python3 add_dirs.py --root <セッションのルート>           何を変えるかを表示するだけ（書かない）
  python3 add_dirs.py --root <セッションのルート> --apply   書き込む

セッションのルートの .claude/settings.local.json（Claude Code のこのマシンだけの設定。コミットしない）の
permissions.additionalDirectories に、サブの clone の絶対パスを足す。以後、セッションのルートで起動する
新しいセッション（CLI・Remote Control・デスクトップアプリ）に、--add-dir なしでサブの clone が加わる。
足すだけで、ほかのキーと既にある項目は変えない。あわせて、.multi-clone.local.json と
.claude/settings.local.json が Git で無視されていなければ、.git/info/exclude に足す。
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from common import (  # noqa: E402
    CONFIG_NAME,
    SETTINGS_LOCAL,
    clones,
    is_covered,
    load_config,
    run_git,
    session_root,
)


def ignored(root, rel):
    # git check-ignore は無視されていれば終了コード 0（run_git は 0 以外で None を返す）
    return run_git(["check-ignore", "-q", "--", rel], root) is not None


def tracked(root, rel):
    return run_git(["ls-files", "--error-unmatch", "--", rel], root) is not None


def main():
    ap = argparse.ArgumentParser(description="サブの clone を新しいセッションに自動で加わるよう登録する")
    ap.add_argument("--root", help="セッションのルート（省略時は CLAUDE_PROJECT_DIR か今のフォルダ）")
    ap.add_argument("--apply", action="store_true", help="書き込む（付けなければ表示だけ）")
    a = ap.parse_args()
    if a.root:
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    root = session_root({"cwd": a.root} if a.root else {})
    cfg, problems = load_config(root)
    if not cfg:
        why = "; ".join(problems) or "見つかりません"
        print(f"設定ファイル {os.path.join(root, CONFIG_NAME)} を使えません（{why}）。先に clone-init の手順1で作ってください。")
        return 1
    cl = clones(root, cfg)
    names = {c[0] for c in cl}
    for name, p in (cfg.get("clones") or {}).items():
        if str(name) not in names:
            print(f"注意: clone「{name}」（{p}）が見つからないので飛ばします。")
    subs = [c for c in cl if not c[2]]
    if not subs:
        print("サブの clone がありません（設定の clones にセッションのルート以外の clone を書いてください）。")
        return 1

    # 設定ファイルを読む（壊れていたら書かない）
    path = os.path.join(root, SETTINGS_LOCAL)
    if tracked(root, SETTINGS_LOCAL):
        print(f"{SETTINGS_LOCAL} が Git で管理されているので、書きません（このマシンのパスがコミットされ、"
              "Claude Code も Git で管理された settings.local.json の追加のディレクトリは使わない場合があるため）。"
              f"`git rm --cached {SETTINGS_LOCAL}` で管理から外すかを、ユーザーが決めてください。")
        return 1
    data = {}
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"{path} を JSON として読めないので、書きません（{e.__class__.__name__}: {e}）。")
            return 1
    perms = data.get("permissions", {}) if isinstance(data, dict) else None
    current = perms.get("additionalDirectories", []) if isinstance(perms, dict) else None
    if not isinstance(current, list):
        print(f"{path} の形が想定と違う（permissions.additionalDirectories が配列でない）ので、書きません。")
        return 1
    resolved = [
        os.path.normpath(os.path.join(root, os.path.expanduser(d))) for d in current if isinstance(d, str) and d.strip()
    ]
    add = [(c[0], os.path.realpath(c[1])) for c in subs if not is_covered(c[1], resolved)]
    excl = [rel for rel in (CONFIG_NAME, SETTINGS_LOCAL) if not ignored(root, rel)]

    print(f"セッションのルート: {root}")
    if add:
        print(f"{path} の permissions.additionalDirectories に足す:")
        for name, p in add:
            print(f"  + {p}（{name}）")
    else:
        print("サブの clone はすべて登録済みです（足すものはありません）。")
    for d in current:
        print(f"  （既にある: {d}）")
    if excl:
        print(".git/info/exclude に足す（Git で無視されていないため）: " + ", ".join(excl))
    if not add and not excl:
        return 0
    if not a.apply:
        print("\n書き込むには --apply を付けて、もう一度実行してください。")
        return 0

    if add:
        data.setdefault("permissions", {})
        data["permissions"]["additionalDirectories"] = list(current) + [p for _, p in add]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
        print(f"{path} に書きました。")
    if excl:
        ex = run_git(["rev-parse", "--git-path", "info/exclude"], root)
        ex = os.path.join(root, ex.strip()) if ex else os.path.join(root, ".git", "info", "exclude")
        os.makedirs(os.path.dirname(ex), exist_ok=True)
        with open(ex, "a+", encoding="utf-8") as f:
            f.seek(0)
            body = f.read()
            if body and not body.endswith("\n"):
                f.write("\n")
            for rel in excl:
                f.write("/" + rel.replace(os.sep, "/") + "\n")
        print(f"{ex} に足しました。")
    if add:
        print("次に起動するセッションから、サブの clone が自動で加わります。"
              "今のセッションで使うなら `/add-dir <パス>` を実行してください。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
