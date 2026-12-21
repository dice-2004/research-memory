"""計測の開始・終了を記録する（multi-clone）。

使い方:
  python3 measure.py status
  python3 measure.py start <clone の名前> [--note "<何を計測しているか>"]
  python3 measure.py stop
状態はセッションのルートの .git/multi-clone/state.json に置く（コミットされない）。
"""
import argparse
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from common import CONFIG_NAME, clones, find_clone, load_config, load_state, save_state, session_root  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="計測の開始・終了を記録する")
    ap.add_argument("action", choices=["status", "start", "stop"])
    ap.add_argument("clone", nargs="?")
    ap.add_argument("--note", default="")
    ap.add_argument("--root", help="セッションのルート（省略時は CLAUDE_PROJECT_DIR か今のフォルダ）")
    a = ap.parse_args()
    if a.root:
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    root = session_root({"cwd": a.root} if a.root else {})
    cfg, problems = load_config(root)
    if not cfg:
        why = "; ".join(problems) or "見つかりません"
        print(f"設定ファイル {os.path.join(root, CONFIG_NAME)} を使えません（{why}）。--root にセッションのルートを渡すか、clone-init Skill で作ってください。")
        return 1
    cl = clones(root, cfg)
    st = load_state(root)
    cur = st.get("measuring") or {}
    if a.action == "status":
        if cur.get("clone"):
            print(f"計測中: {cur['clone']}（{cur.get('since', '?')} から）{cur.get('note', '')}")
        else:
            print("計測中の clone はありません。")
        return 0
    if a.action == "start":
        c = find_clone(a.clone, cl)
        if not c:
            print(f"clone「{a.clone}」が設定にありません。設定の名前: {', '.join(x[0] for x in cl)}")
            return 1
        if cur.get("clone") and cur["clone"] != c[0]:
            print(f"すでに {cur['clone']} で計測中として記録されています。先に stop してください。")
            return 1
        st["measuring"] = {"clone": c[0], "since": datetime.now().astimezone().isoformat(timespec="minutes"), "note": a.note}
        save_state(root, st)
        print(f"{c[0]}（{c[1]}）で計測中として記録しました。")
        return 0
    if not cur.get("clone"):
        print("計測中の記録はありません。")
        return 0
    st.pop("measuring", None)
    save_state(root, st)
    print(f"{cur['clone']} の計測の記録を終了しました。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
