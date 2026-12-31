"""SessionStart hook: 研究の記憶をセッション冒頭で自動的に読み込ませる。

標準出力のテキストがそのまま Claude のコンテキストに入る（AI だけが読むので英語で書く）。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import (  # noqa: E402
    cleanup_transcripts,
    find_root,
    load_config,
    load_state,
    git_status,
    newest_change,
    read_input,
    run_git,
    save_state,
    state_lock,
    sub_roots,
    today_log_rel,
)

MAX_TOTAL = 9000  # hook 出力の上限(10,000字)より少し小さく
FEEDBACK_REL = "docs/feedback.md"
FEEDBACK_MAX_CHARS = 1500  # 「様子見」の行に使う文字数の上限
FEEDBACK_FIXED_CHARS = 900  # 「様子見」の節の説明文・見出しの行・省略と見直しの案内に取っておく文字数
FEEDBACK_ROW_CHARS = 300  # 1行あたりの上限
FEEDBACK_REVIEW_AT = 15  # 「様子見」がこれ以上あれば見直しを提案させる
SUB_STATUS_LINES = 15  # ほかの clone ごとに出す未コミットの変更の行数
MARK_NOTE = (
    "[agent ...] = edited by the agent's file tools at that time and unchanged since. "
    "[agent ..., changed since] = the agent edited it, then something else changed it. "
    "Lines without a mark were not edited by the agent's file tools: they may be the user's changes, "
    "or the agent's shell commands (check 「変更したファイル・コード」 in recent logs). "
    "For changes that are not the agent's, do not guess the intent: ask the user, and record the answer in the log."
)


def toc_of(path, limit=40):
    """ログファイルの目次（## 見出し）を返す。"""
    try:
        with open(path, encoding="utf-8") as f:
            heads = [l.rstrip() for l in f if l.startswith("## ") and l.strip() != "## 目次"]
        return heads[-limit:]
    except Exception:
        return []


def split_row(line):
    """Markdown の表の行をセルに分ける（`\\|` はセルの区切りとみなさない）。"""
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def is_pending(cell):
    """状態の欄が「様子見」か。`様子見`・**様子見**・「様子見」のような飾りは外して比べる。"""
    return cell.strip("`*_「」 ").startswith("様子見")


def pending_feedback(root):
    """docs/feedback.md の一覧の表から、状態が「様子見」の行を返す。

    一覧の表 = 見出しに「日付」と「状態」の列がある最初の表（後ろの表は見ない）。
    戻り値は (見出しの行, [行, ...])。ファイルや一覧の表がなければ (None, [])。
    テンプレートの例の行（状態が `<...>`）は「様子見」で始まらないので含まれない。
    欄の中に `\\|` にしていない `|` があって列の数が見出しと違う行は、状態の列を末尾から数える
    （最後の「ログ」の列はリンクなので `|` を含まない想定）。
    """
    try:
        with open(os.path.join(root, FEEDBACK_REL), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except Exception:
        return None, []
    header, col, width, rows = None, None, 0, []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if col is not None:
                break  # 一覧の表が終わった
            continue
        cells = split_row(s)
        if col is None:
            if "状態" in cells and "日付" in cells:
                header, col, width = s, cells.index("状態"), len(cells)
            continue
        i = col if len(cells) == width else col - width
        if -len(cells) <= i < len(cells) and is_pending(cells[i]):
            rows.append(s)
    return header, rows


def feedback_section(root, budget, source):
    """「様子見」の行を新しい（表の下の）ものから budget 文字まで選び、表の順に並べて返す。なければ []。"""
    header, rows = pending_feedback(root)
    if not rows:
        return []
    if budget <= 0:  # ほかの部分で出力の上限に近い: 件数だけ伝える
        return [f"\n## {len(rows)} 様子見 row(s) in {FEEDBACK_REL} (the user's corrections and preferences) "
                "were not shown because the output is too long. Read the file before starting work."]
    picked, used = [], 0
    for r in reversed(rows):
        r = r if len(r) <= FEEDBACK_ROW_CHARS else r[:FEEDBACK_ROW_CHARS] + " …"
        if used + len(r) + 1 > budget:
            break
        picked.append(r)
        used += len(r) + 1
    picked.reverse()
    out = [
        f"\n## The user's corrections and preferences under observation ({FEEDBACK_REL}, 状態: 様子見)",
        "Follow these in this session; the user's current request takes precedence, and if a row conflicts with it, "
        "ask whether to update the row. If one comes up again, or the user says it applies from now on, follow "
        "section 6 of the research-log Skill (append the date; propose moving it into AGENTS.md or the matching file).",
    ]
    if picked:
        out += [header, *picked]
    omitted = len(rows) - len(picked)
    if omitted:
        out.append(f"... {omitted} earlier 様子見 row(s) not shown: read {FEEDBACK_REL}.")
    if len(rows) >= FEEDBACK_REVIEW_AT and source != "compact":
        out.append(
            f"There are {len(rows)} 様子見 rows. Offer the user once, in Japanese, to review them "
            "(promote each to a rule or withdraw it)."
        )
    return out


def plugin_version():
    """プラグインの版（plugin.json の version）。読めなければ空文字。"""
    path = os.path.join(os.path.dirname(__file__), "..", ".claude-plugin", "plugin.json")
    try:
        import json

        with open(path, encoding="utf-8") as f:
            return str(json.load(f).get("version", ""))
    except Exception:
        return ""


def version_tuple(v):
    """'0.3.2' -> (0, 3, 2)。読めない版は (0,) 扱い。"""
    parts = re.findall(r"\d+", v or "")
    return tuple(int(p) for p in parts) if parts else (0,)


def annotate_status(root, entries):
    """git status の各項目を表示用の行にし、エージェントが編集したファイルには印を付ける。

    entries は common.git_status() の結果 [(XY, パス), ...]。
    record_edit.py（PostToolUse）が残した記録と、今の更新時刻を比べる。
    未コミットでなくなったファイルの記録は消す。
    """
    with state_lock(root):
        st = load_state(root)
        edits = st.get("agent_edits", {})
        seen = set()
        out = []
        for xy, rel in entries:
            line = f"{xy} {rel}"
            if rel.endswith("/"):  # 未追跡のディレクトリ
                inside = [k for k in edits if k.startswith(rel)]
                seen.update(inside)
                if inside:
                    line += f"  [contains {len(inside)} file(s) edited by the agent]"
            elif rel in edits:
                seen.add(rel)
                e = edits[rel]
                full = os.path.join(root, rel)
                cur = os.path.getmtime(full) if os.path.exists(full) else None
                if cur is not None and abs(cur - e.get("mtime", 0)) < 1.0:
                    line += f"  [agent {e.get('at', '')}]"
                else:
                    line += f"  [agent {e.get('at', '')}, changed since]"
            out.append(line)
        pruned = {k: v for k, v in edits.items() if k in seen}
        if pruned != edits:
            st["agent_edits"] = pruned
            save_state(root, st)
    return out


def latest_log(root, exclude):
    logs = os.path.join(root, "logs")
    files = sorted(
        f
        for f in os.listdir(logs)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", f) and f != exclude
    )
    return files[-1] if files else None


def main():
    data = read_input()
    root = find_root(data)
    if not root:
        return 0
    cfg = load_config(root)
    cleanup_transcripts(root, cfg)
    out = []

    # Stop hook の基準点: セッション開始前の変更は対象外にする
    # （開始前の変更は記録済みか、ユーザーの変更として下の git status で意図を確認する）
    # clone を複数並べて使うとき（multi-clone の設定があるとき）は、ほかの clone も同じように扱う
    subs = sub_roots(root)
    if data.get("source") != "compact":
        for r in [root, *subs]:
            try:
                rcfg = cfg if r == root else load_config(r)
                watch = [w for w in rcfg.get("watch", []) if os.path.exists(os.path.join(r, w))]
                if watch:
                    changed = newest_change(r, watch)[0]
                    with state_lock(r):
                        st = load_state(r)
                        st["last_notified_change"] = max(st.get("last_notified_change", 0.0), changed)
                        save_state(r, st)
            except Exception:
                if r == root:
                    raise
                # ほかの clone の失敗（.git に書けないなど）で、セッションのルートの読み込みを止めない

    out.append("# research-memory: research project memory (loaded automatically)")
    today_rel = today_log_rel(cfg)
    # clone を複数使うときは、どの clone のログか取り違えないよう絶対パスで渡す
    shown = os.path.join(root, today_rel) if subs else today_rel
    out.append(
        f"Today's log file (今日のログファイル): {shown} (time zone {cfg['timezone']}). "
        "Follow the research-log Skill when recording. Write all records in Japanese."
    )

    # 0. テンプレートの版: プラグインより古ければ更新を知らせる
    plugin_ver = plugin_version()
    repo_ver = str(cfg.get("template_version") or "")
    if plugin_ver and version_tuple(repo_ver) < version_tuple(plugin_ver):
        shown = repo_ver or "not recorded"
        out.append(
            f"\nNote: this repository's research-memory files follow template version {shown}, "
            f"but the plugin is {plugin_ver}. Tell the user once, in Japanese, that they can run "
            "/research-memory:research-init to review the template changes (nothing is changed without approval)."
        )

    # 1. MEMORY.md
    with open(os.path.join(root, "MEMORY.md"), encoding="utf-8") as f:
        memory = f.read()
    limit = int(cfg.get("memory_max_chars", 6000))
    out.append("\n## MEMORY.md (current state of the research)")
    if len(memory) > limit:
        out.append(memory[:limit])
        out.append(f"\n(MEMORY.md has {len(memory)} characters and was truncated here. Read the rest with the Read tool.)")
    else:
        out.append(memory)

    # 1b. ユーザーの指摘・好み（docs/feedback.md の「様子見」の行だけ）。
    # ほかの部分を押し出さないよう、全部を組み立てた後に残りの文字数で入れる（下の 6.）
    feedback_at = len(out)

    # 2. 当日（なければ直近）のログの目次
    today_abs = os.path.join(root, today_rel)
    if os.path.isfile(today_abs):
        heads = toc_of(today_abs)
        out.append(f"\n## Table of contents of {today_rel} (blocks already recorded today)")
        out.extend(heads or ["(no blocks)"])
    else:
        last = latest_log(root, os.path.basename(today_rel))
        if last:
            out.append(f"\n## Table of contents of the latest log logs/{last}")
            out.extend(toc_of(os.path.join(root, "logs", last)) or ["(no blocks)"])

    # 3. archive/ タグのうち MEMORY.md にも docs/decisions.md にも載っていないもの
    #    （却下の行は、今の作業に効かなくなると MEMORY.md から docs/decisions.md に移すため、両方を見る）
    tags = (run_git(["tag", "-l", "archive/*"], root) or "").split()
    recorded = memory
    try:
        with open(os.path.join(root, "docs", "decisions.md"), encoding="utf-8") as f:
            recorded += "\n" + f.read()
    except Exception:
        pass
    # 部分一致で誤って「記録済み」としないよう、タグ名の直後が名前の続きでないことを確かめる
    missing = [t for t in tags if not re.search(re.escape(t) + r"(?![\w./-])", recorded)]
    if missing:
        out.append("\n## Unrecorded archive tags")
        out.append(
            "These tags are not listed under 「検討したが却下した選択肢」 in MEMORY.md "
            "(nor in docs/decisions.md, where old rows are moved). "
            "Mention this briefly to the user in your first reply and offer to record the tag name and why it was rejected: "
            + ", ".join(missing)
        )

    # 4. 作業ツリーの変更（ユーザーによるコード変更の検出用）
    status = git_status(root)
    if status:
        lines = annotate_status(root, status)
        out.append("\n## Uncommitted changes (git status)")
        out.extend(lines[:30])
        if len(lines) > 30:
            out.append(f"... and {len(lines) - 30} more")
        out.append(MARK_NOTE)
    elif status is not None:
        annotate_status(root, [])  # 作業ツリーがきれいなら、編集の記録を消す
    log = run_git(["log", "-5", "--format=%h %ad %s", "--date=short"], root)
    if log and log.strip():
        out.append("\n## Recent commits")
        out.append(log.strip())

    # 5. コンテキスト圧縮の直後
    if data.get("source") == "compact":
        st = load_state(root)
        saved = st.get("last_transcript_backup")
        out.append("\n## The context was compacted")
        msg = "Details of the conversation before compaction are lost. "
        if saved:
            msg += f"The full pre-compaction transcript is saved at {saved}. "
        msg += (
            "If research events (decisions, experiments, discussion, meeting reports, etc.) happened before compaction "
            "and are not yet in the log, read the saved transcript as needed and record them with the research-log Skill."
        )
        out.append(msg)

    # 5b. ほかの clone（multi-clone）: ログの置き場所と未コミットの変更。ログはブランチごとのもの
    if subs:
        out.append("\n## Other clones in this session (multi-clone settings)")
        out.append(
            "Each clone keeps its own logs/ (a log belongs to its branch). Record work done in a clone (its code changes, "
            "experiments, measurements) in that clone's log, using the absolute path below (research-log Skill, section 2). "
            "MEMORY.md is maintained only in the session root. Logs are not merged automatically."
        )
        sub_changes = False
        for r in subs:
            rlog = os.path.join(r, today_log_rel(load_config(r)))
            exists = "exists" if os.path.isfile(rlog) else "not created yet"
            out.append(f"- {r}: today's log file {rlog} ({exists})")
            try:
                rstatus = git_status(r)
                if rstatus:
                    rlines = annotate_status(r, rstatus)
                    out.append("  Uncommitted changes (git status):")
                    out.extend("  " + l for l in rlines[:SUB_STATUS_LINES])
                    if len(rlines) > SUB_STATUS_LINES:
                        out.append(f"  ... and {len(rlines) - SUB_STATUS_LINES} more")
                    sub_changes = True
                elif rstatus is not None:
                    annotate_status(r, [])
            except Exception:
                out.append("  (could not read this clone's state)")
        if sub_changes and not status:  # 印の説明は1回だけ（上で出していなければ）
            out.append(MARK_NOTE)

    # 6. 指摘・好み: 出力の上限から、ほかの部分と説明文の分を引いた残りで行を選ぶ
    room = MAX_TOTAL - len("\n".join(out)) - FEEDBACK_FIXED_CHARS
    out[feedback_at:feedback_at] = feedback_section(root, min(FEEDBACK_MAX_CHARS, room), data.get("source"))

    text = "\n".join(out)
    if len(text) > MAX_TOTAL:
        text = text[:MAX_TOTAL] + "\n(Output truncated because it was too long. Read the needed files with the Read tool.)"
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
