"""Stop hook（方法A: 機械的チェック）

研究に影響するファイル（src/ configs/ scripts/ outputs/ など）が変更されたのに、
今日のログがその後に更新されていなければ、終了をブロックしてログを書かせる。

- stop_hook_active が true（直前にブロック済み）のときは通す（無限ループ防止）
- 同じ変更に対しては1回しかブロックしない（記録不要と判断された場合に繰り返さないため）
- clone を複数並べて使うとき（multi-clone の設定があるとき）は、clone ごとに、その clone の変更と
  その clone の今日のログを比べる（ログはブランチごとのものなので、B の変更は B のログに書かせる）
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import (  # noqa: E402
    find_root,
    load_config,
    load_state,
    read_input,
    mtime,
    newest_change,
    save_state,
    state_lock,
    sub_roots,
    today_log_rel,
)


def check(root):
    """root の監視対象の変更が今日のログより新しく、まだ知らせていなければ (変更のパス, ログの相対パス)。"""
    cfg = load_config(root)
    watch = [w for w in cfg.get("watch", []) if os.path.exists(os.path.join(root, w))]
    if not watch:
        return None
    changed_at, changed_path = newest_change(root, watch)
    log_rel = today_log_rel(cfg)
    log_at = mtime(os.path.join(root, log_rel))
    with state_lock(root):
        state = load_state(root)
        if changed_at <= log_at or changed_at <= state.get("last_notified_change", 0.0):
            return None
        state["last_notified_change"] = changed_at
        save_state(root, state)
    return changed_path, log_rel


def main():
    data = read_input()
    if data.get("stop_hook_active"):
        return 0
    root = find_root(data)
    if not root:
        return 0
    hits = []
    for r in [root, *sub_roots(root)]:
        h = check(r)
        if h:
            hits.append((r, *h))
    if not hits:
        return 0
    # Claude に渡す理由文（AI だけが読むので英語。記録そのものは日本語で書かせる）
    if len(hits) == 1 and hits[0][0] == root:
        _, changed_path, log_rel = hits[0]
        reason = (
            f"A change that may affect the research (e.g., {changed_path}) is newer than the last update of today's log {log_rel}. "
            "If this change is a research event (running an experiment or its results, a change to evaluation or preprocessing, "
            "a code change that affects results, etc.), append a block to today's log following the research-log Skill "
            "(in Japanese) and propose a MEMORY.md update if needed. "
            "If it does not affect the research (typo fix, refactoring, etc.), say in one line (in Japanese) that no record "
            "is needed and finish; the same change will not block again."
        )
    else:
        lines = [
            f"- {'session root' if r == root else 'clone'} {r}: a change (e.g., {path}) is newer than "
            f"its today's log {os.path.join(r, log_rel)}"
            for r, path, log_rel in hits
        ]
        reason = (
            "Changes that may affect the research are newer than the last update of the log of the clone where they were made:\n"
            + "\n".join(lines)
            + "\nA log belongs to its clone's branch. For each change that is a research event (running an experiment or its "
            "results, a change to evaluation or preprocessing, a code change that affects results, etc.), append a block to "
            "that clone's log (the absolute path above) following the research-log Skill (in Japanese), and propose a "
            "MEMORY.md update (session root only) if needed. "
            "If a change does not affect the research (typo fix, refactoring, etc.), say in one line (in Japanese) that no "
            "record is needed and finish; the same change will not block again."
        )
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
