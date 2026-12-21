"""PreToolUse hook: 計測中の clone を守り、計測中の重い処理と別の clone の MEMORY.md の編集で確認を求める。

- ファイル編集ツールで、計測中の clone のコードを書き換えようとしたら止める（deny）。
  記録・結果の置き場（measure_writable）は書いてよい。
- Bash で、計測中の clone を変更しそうなコマンドは確認を求める（ask）。中身を完全には判定できないため。
- Bash で、計測中にほかの clone で重い処理（heavy_commands）を実行しようとしたら確認を求める。
- research-memory を使っている別の clone（MEMORY.md と logs/ がある）の MEMORY.md の編集は確認を求める。
  主の clone の MEMORY.md は research-memory 自身の hook が扱う。
設定ファイル（.multi-clone.local.json）がなければ何もしない。
"""
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import (  # noqa: E402
    clone_of,
    clones,
    find_clone,
    is_research_root,
    load_config,
    load_state,
    read_input,
    session_root,
)

FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# 作業ツリーを変えうる Bash（判定は大まか。確認を出すだけなので広めに取る。リダイレクトは別に判定する）
GIT_OPTS = r"(?:\s+(?:-[cC]\s+\S+|--?[\w-]+(?:=\S+)?))*"
BASH_WRITE = re.compile(
    r"(\btee\b|\bsed\s+(-\S*\s+)*-i|\bperl\s+-[a-z]*i|\bmv\b|\bcp\b|\brm\b|\brmdir\b|\btruncate\b|"
    r"\btouch\b|\bmkdir\b|\brsync\b|\bln\b|\binstall\b|\bdd\b|\bchmod\b|\bunzip\b|\btar\b|"
    r"\bpython3?\b|\bpip3?\b|\bmake\b|\bpatch\b|"
    r"\bgit" + GIT_OPTS + r"\s+(checkout|switch|restore|reset|stash|apply|am|merge|rebase|pull|commit|"
    r"cherry-pick|revert|clean|branch|mv|rm)\b)"
)
REDIRECT = re.compile(r"(?:\d|&)?>>?\s*(&?\S+)")
PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEASURE_PY = os.path.join(PLUGIN_ROOT, "skills", "measure", "scripts", "measure.py")


def writes(cmd):
    """作業ツリーを変えそうなコマンドか（/dev/null・&1 へのリダイレクトは除く）。"""
    if BASH_WRITE.search(cmd):
        return True
    for target in REDIRECT.findall(cmd):
        if not (target.startswith("&") or target.startswith("/dev/null")):
            return True
    return False


def is_measure_call(cmd):
    """このプラグインの measure.py だけを実行するコマンドか（つなげたコマンドは対象外）。"""
    if re.search(r"[;&|`$<>\n]", cmd):
        return False
    try:
        toks = shlex.split(cmd)
    except ValueError:
        return False
    if len(toks) < 2 or not re.fullmatch(r"(\S*/)?python3?", toks[0]):
        return False
    t = os.path.expanduser(toks[1])
    return os.path.isabs(t) and os.path.realpath(t) == os.path.realpath(MEASURE_PY)


def touched_clones(cmd, cwd, clone_list):
    """コマンドが触りそうな clone の名前の集合（cwd・cd の先・git -C・パスらしい引数から推定）。"""
    names = set()
    c = clone_of(cwd, clone_list)
    if c:
        names.add(c[0])
    try:
        toks = shlex.split(cmd, comments=False)
    except ValueError:
        toks = cmd.split()
    bases = [cwd]
    for i, t in enumerate(toks):
        if t in ("cd", "pushd", "-C") and i + 1 < len(toks):
            d = os.path.expanduser(toks[i + 1])
            bases.append(d if os.path.isabs(d) else os.path.join(cwd, d))
    for t in toks:
        for part in re.split(r"[=:]", t):
            part = part.strip("'\"")
            if not part or ("/" not in part and part not in (".", "..") and not part.startswith("~")):
                continue
            part = os.path.expanduser(part)
            cands = [part] if os.path.isabs(part) else [os.path.join(b, part) for b in bases]
            for cand in cands:
                hit = clone_of(cand, clone_list)
                if hit:
                    names.add(hit[0])
    return names


def decide(kind, reason):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": kind,
                    "permissionDecisionReason": reason,
                }
            },
            ensure_ascii=False,
        )
    )


def writable(path, clone_path, cfg):
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(clone_path)).replace(os.sep, "/")
    for w in cfg.get("measure_writable") or []:
        w = w.strip("/")
        if w and (rel == w or rel.startswith(w + "/")):
            return True
    return False


def main():
    data = read_input()
    root = session_root(data)
    cfg, _ = load_config(root)
    if not cfg:
        return 0
    cl = clones(root, cfg)
    if len(cl) < 2:
        return 0
    measuring = find_clone((load_state(root).get("measuring") or {}).get("clone"), cl)
    tool = data.get("tool_name", "")
    tin = data.get("tool_input") or {}
    cwd = data.get("cwd") or root

    if tool in FILE_TOOLS:
        path = (tin.get("file_path") or tin.get("notebook_path") or "").replace("\\", "/")
        if not path:
            return 0
        if not os.path.isabs(path):
            path = os.path.join(cwd, path)
        c = clone_of(path, cl)
        if not c:
            return 0
        if measuring and c[0] == measuring[0] and not writable(path, c[1], cfg):
            decide(
                "deny",
                f"clone {c[0]}（{c[1]}）は計測中なので、コードは編集できません。"
                "記録・結果の置き場は書けます。編集が必要なら、ユーザーに計測が終わったかを確かめ、"
                "measure Skill で終了を記録してから行ってください。",
            )
            return 0
        if (
            not c[2]
            and os.path.realpath(path) == os.path.realpath(os.path.join(c[1], "MEMORY.md"))
            and is_research_root(c[1])
        ):
            decide(
                "ask",
                f"サブの clone {c[0]} の MEMORY.md を編集しようとしています。"
                "MEMORY.md はセッションのルートの clone だけで更新する決まりです。本当に必要か確認してください。",
            )
        return 0

    if tool in ("Bash", "PowerShell"):
        cmd = tin.get("command") or ""
        if not cmd or is_measure_call(cmd):
            return 0
        touched = touched_clones(cmd, cwd, cl)
        is_write = writes(cmd)
        if measuring:
            if measuring[0] in touched and is_write:
                decide(
                    "ask",
                    f"clone {measuring[0]} は計測中です。このコマンドは計測中の clone を変更したり、"
                    "計測に影響したりする可能性があります。実行してよいか確認してください。",
                )
                return 0
            for pat in cfg.get("heavy_commands") or []:
                try:
                    hit = re.search(pat, cmd)
                except re.error:
                    continue
                if hit:
                    decide(
                        "ask",
                        f"clone {measuring[0]} で計測中です。同じマシンで重い処理を動かすと計測結果が変わります。"
                        f"このコマンド（「{hit.group(0).strip()}」を含む）を今実行してよいか確認してください。",
                    )
                    return 0
        if "MEMORY.md" in cmd and is_write:
            for name, path, primary in cl:
                if not primary and name in touched and is_research_root(path):
                    decide(
                        "ask",
                        f"サブの clone {name} の MEMORY.md を変更しそうなコマンドです。"
                        "MEMORY.md はセッションのルートの clone だけで更新する決まりです。本当に必要か確認してください。",
                    )
                    return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
