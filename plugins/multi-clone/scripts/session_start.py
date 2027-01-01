"""SessionStart hook: 複数の clone の状態と決まりをセッション冒頭で渡す。

標準出力のテキストがそのまま Claude のコンテキストに入る（AI だけが読むので英語で書く）。
設定ファイル（.multi-clone.local.json）がなければ何も出さない。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import (  # noqa: E402
    CONFIG_NAME,
    SETTINGS_LOCAL,
    branch,
    clones,
    is_covered,
    is_research_root,
    load_config,
    load_state,
    main_worktree,
    now_in,
    read_input,
    registered_dirs,
    research_timezone,
    run_git,
    session_root,
)

MAX_TOTAL = 6000


def toc_of(path, limit=20):
    """ログファイルの見出し（## ）を返す。research-memory の session_start.py と同じ考え方。"""
    try:
        with open(path, encoding="utf-8") as f:
            heads = [l.rstrip() for l in f if l.startswith("## ") and l.strip() != "## 目次"]
        return heads[-limit:]
    except Exception:
        return []


def main():
    data = read_input()
    root = session_root(data)
    cfg, problems = load_config(root)
    if not cfg and not problems:
        # Remote Control の --spawn worktree などで worktree に開くと、設定ファイル（Git 管理外）が無い
        main = main_worktree(root)
        if main and os.path.isfile(os.path.join(main, CONFIG_NAME)):
            print(
                f"# multi-clone: this session runs in a git worktree ({root}), not in the main folder ({main})\n"
                f"The multi-clone settings ({CONFIG_NAME}) are in the main folder, so clone protection is OFF here "
                "and the other clones may not be added to this session.\n"
                "Tell the user this in Japanese in your first reply: start sessions in the main folder "
                "(for Remote Control, run `claude remote-control` there with `--spawn same-dir`, the default; "
                "not `--spawn worktree`)."
            )
        return 0
    if not cfg:
        if problems:
            print(
                "# multi-clone: the settings file is broken, so clone protection is OFF\n"
                + "\n".join(f"- {p}" for p in problems)
                + "\nTell the user this in Japanese in your first reply and offer to fix the file."
            )
        return 0
    cl = clones(root, cfg)
    st = load_state(root)
    measuring = st.get("measuring") or {}
    if len(cl) < 2:
        problems.append("fewer than two existing clones are configured; nothing to coordinate")
    if measuring.get("clone") and not any(c[0] == measuring["clone"] for c in cl):
        problems.append(
            f"a measurement is recorded for clone '{measuring['clone']}', which is not in the settings; "
            "protection cannot apply. Ask the user, then fix the settings or run the measure Skill's stop"
        )

    out = ["# multi-clone: several clones of this repository are used in this session"]
    out.append(
        f"Session root: {root} (pass `--root {root}` to the multi-clone Skill scripts)."
    )
    if problems:
        out.append("Settings problems (tell the user in Japanese in your first reply):")
        out.extend(f"- {p}" for p in problems)
    if len(cl) < 2:
        print("\n".join(out))
        return 0
    for name, path, primary in cl:
        role = "session root" if primary else "sub clone"
        mark = ""
        if measuring.get("clone") == name:
            mark = f"  ** MEASURING since {measuring.get('since', '?')}"
            if measuring.get("note"):
                mark += f" ({measuring['note']})"
            mark += " **"
        out.append(f"- {name}: {path} [{role}] branch {branch(path)}{mark}")

    # サブの clone が新しいセッションに自動で加わるか（ルートの .claude/settings.local.json などに登録済みか）
    dirs = registered_dirs(root)
    missing = [c for c in cl if not c[2] and not is_covered(c[1], dirs)]
    if missing:
        out.append(
            "\nNot registered for new sessions: "
            + ", ".join(f"{c[0]} ({c[1]})" for c in missing)
            + f". They are not in permissions.additionalDirectories of {os.path.join(root, SETTINGS_LOCAL)} "
            "(or other settings), so a new session does not include them automatically. "
            "Tell the user in Japanese in your first reply and offer to run the clone-init Skill's registration step "
            "(scripts/add_dirs.py). If one is not among your working directories now, you cannot edit it in this session "
            "until the user runs `/add-dir <path>` or starts a new session after registering."
        )
    # 設定は起動時に読まれるので、/clear・/compact の後（clone-init の直後など）には出さない
    if len(missing) < len(cl) - 1 and data.get("source") in (None, "startup", "resume"):
        out.append(
            "Registered sub clones should be among your working directories. If one is not, tell the user in Japanese: "
            "Claude Code applies additionalDirectories from the project's settings files only in a trusted folder, "
            "so run `claude` once in the session root and accept the trust prompt (or put the path in ~/.claude/settings.json)."
        )

    out.append(
        "\nRules (follow them; they override any 'same folder, same branch' rule in AGENTS.md / CONTRIBUTING.md):\n"
        "- Before working in a clone, check `pwd` and `git branch --show-current` there. Never open the same branch in two clones.\n"
        "- To choose the next branch number, run the branch-number Skill (it looks at every clone and origin).\n"
        "- Results (results/, outputs/) and records belong to the clone (branch) where the work or measurement ran. Do not copy or share them between clones.\n"
        "- Use the measure Skill to record when a measurement starts and ends in a clone."
    )
    if measuring.get("clone"):
        out.append(
            f"- A measurement is running in {measuring['clone']}: do not edit its code "
            f"(writing records/results there is fine: {', '.join(cfg.get('measure_writable') or [])}), "
            "and do not run heavy work (GPU trial runs, tests, training, benchmarks) in any other clone on this machine, "
            "because it would change the measured speed. Hooks enforce this. If unsure whether it is still running, ask the user."
        )
    else:
        out.append("- No measurement is recorded as running.")

    # research-memory と一緒に使うときだけ（MEMORY.md と logs/ がある clone）
    primary = next(c for c in cl if c[2])
    if any(is_research_root(c[1]) for c in cl):
        out.append(
            "\n## research-memory in the sub clones\n"
            f"MEMORY.md is maintained only in the session root ({primary[1]}); never edit a sub clone's MEMORY.md "
            "(a hook asks the user). Record events about work done in a sub clone in that clone's own "
            "logs/YYYY-MM-DD.md (absolute path, same format and 目次 rule as the research-log Skill); records about the session root "
            "go to its logs/. Write records in Japanese."
        )
        # 却下の行は MEMORY.md から docs/decisions.md に移すことがあるので、両方を見る
        memory = ""
        for rel in ("MEMORY.md", os.path.join("docs", "decisions.md")):
            try:
                with open(os.path.join(primary[1], rel), encoding="utf-8") as f:
                    memory += f.read() + "\n"
            except Exception:
                pass
        root_tags = set((run_git(["tag", "-l", "archive/*"], primary[1]) or "").split())
        for name, path, is_primary in cl:
            if is_primary or not is_research_root(path):
                continue
            log = os.path.join(path, "logs", now_in(research_timezone(path)).strftime("%Y-%m-%d") + ".md")
            out.append(f"\n### {name}: today's log")
            if os.path.isfile(log):
                out.append(f"Table of contents of {log}:")
                out.extend(toc_of(log) or ["(no blocks)"])
            else:
                out.append(f"No log for today yet ({log}).")
            tags = (run_git(["tag", "-l", "archive/*"], path) or "").split()
            missing = [
                t for t in tags
                if t not in root_tags and not re.search(re.escape(t) + r"(?![\w./-])", memory)
            ]
            if missing:
                out.append(
                    f"Archive tags that exist only in {name} and are not listed in the session root's MEMORY.md "
                    "(「検討したが却下した選択肢」) or docs/decisions.md. Mention this briefly to the user and offer to record them: "
                    + ", ".join(missing)
                )

    out.append(f"\n(Settings: {os.path.join(root, CONFIG_NAME)})")
    text = "\n".join(out)
    if len(text) > MAX_TOTAL:
        text = text[:MAX_TOTAL] + "\n(Output truncated.)"
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
