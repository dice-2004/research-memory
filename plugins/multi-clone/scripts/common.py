"""multi-clone プラグインの hook とスクリプトで共有する処理。

Python 標準ライブラリのみを使う（Python 3.9+）。research-memory がなくても動く。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

CONFIG_NAME = ".multi-clone.local.json"

DEFAULT_CONFIG = {
    # clone の名前 → パス（相対パスはセッションのルートから見たパス）
    "clones": {},
    # 計測中に、ほかの clone で Claude が実行しようとしたら確認を求めるコマンド（正規表現）
    "heavy_commands": [
        r"\bpython3?\b",
        r"\bpytest\b",
        r"\btorchrun\b",
        r"\baccelerate\s+launch\b",
        r"\bdeepspeed\b",
        r"\b(ba|z)?sh\s+\S+\.sh\b",
        r"(^|[\s;&|(])\./\S+",
        r"\b(uv|poetry|conda|pipenv)\s+run\b",
        r"\bnohup\b",
        r"\bjupyter\s+(nbconvert|execute)\b",
        r"\bdocker\s+(run|exec)\b",
        r"\bdocker\s+compose\s+(up|run|exec)\b",
        r"\bmake\b",
    ],
    # 計測中の clone でも Claude が書いてよいパス（clone のルートからの相対パス。ディレクトリかファイル）
    "measure_writable": ["logs", "docs", "MEMORY.md", "results", "outputs"],
    # ブランチ名から通し番号を取り出す正規表現（グループ1が番号）
    "branch_number_pattern": r"^(?:[^/]+/)+(\d{3})_",
}

# zoneinfo のデータ（tzdata）がない環境でも日付がずれないための固定オフセット
FIXED_OFFSETS = {"Asia/Tokyo": 9, "UTC": 0, "Etc/UTC": 0}


def read_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def run_git(args, cwd, timeout=10):
    try:
        out = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
        if out.returncode != 0:
            return None
        return out.stdout
    except Exception:
        return None


def git_toplevel(path):
    top = run_git(["rev-parse", "--show-toplevel"], path)
    return top.strip() if top else None


def session_root(data):
    """セッションのルート（起動したフォルダの git のルート）。

    hook の入力の cwd は Claude の cd に合わせて変わるので、CLAUDE_PROJECT_DIR を優先する。
    """
    start = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    return git_toplevel(start) or start


def load_config(root):
    """設定を読む。(設定, 問題の一覧) を返す。設定ファイルがなければ (None, [])。

    壊れた設定で保護が黙って外れないよう、問題があれば SessionStart で知らせる。
    """
    path = os.path.join(root, CONFIG_NAME)
    if not os.path.isfile(path):
        return None, []
    try:
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
    except Exception as e:
        return None, [f"{CONFIG_NAME} could not be read as JSON ({e.__class__.__name__}: {e})"]
    if not isinstance(user, dict):
        return None, [f"{CONFIG_NAME} must be a JSON object"]
    cfg = dict(DEFAULT_CONFIG)
    problems = []
    for key, default in DEFAULT_CONFIG.items():
        if key not in user:
            continue
        val = user[key]
        if isinstance(default, dict):
            ok = isinstance(val, dict)
        elif isinstance(default, list):
            ok = isinstance(val, list) and all(isinstance(x, str) for x in val)
        else:
            ok = isinstance(val, str)
        if ok and key in ("heavy_commands", "branch_number_pattern"):
            for pat in val if isinstance(val, list) else [val]:
                try:
                    re.compile(pat)
                except re.error:
                    ok = False
        if ok:
            cfg[key] = val
        else:
            problems.append(f"{CONFIG_NAME}: '{key}' is invalid; the default is used instead")
    if not cfg["clones"]:
        problems.append(f"{CONFIG_NAME}: 'clones' is empty")
    return cfg, problems


def clones(root, cfg):
    """[(名前, 絶対パス, 主か)] を返す。主＝セッションのルート。存在しない clone は除く。"""
    out = []
    real_root = os.path.realpath(root)
    found_primary = False
    for name, p in (cfg.get("clones") or {}).items():
        if not isinstance(p, str) or not p.strip():
            continue
        path = os.path.normpath(os.path.join(root, os.path.expanduser(p.strip())))
        if not os.path.isdir(path):
            continue
        top = git_toplevel(path) or path
        primary = os.path.realpath(top) == real_root
        found_primary = found_primary or primary
        out.append((str(name), top, primary))
    if not found_primary:
        out.insert(0, ("main", root, True))
    return out


def clone_of(path, clone_list):
    """path が入っている clone を返す（なければ None）。"""
    real = os.path.realpath(path)
    best = None
    for c in clone_list:
        base = os.path.realpath(c[1])
        if real == base or real.startswith(base + os.sep):
            if best is None or len(base) > len(os.path.realpath(best[1])):
                best = c
    return best


def find_clone(name, clone_list):
    for c in clone_list:
        if c[0] == name:
            return c
    return None


def is_research_root(path):
    """research-memory で管理しているリポジトリか（MEMORY.md と logs/ がある）。"""
    return os.path.isfile(os.path.join(path, "MEMORY.md")) and os.path.isdir(os.path.join(path, "logs"))


def branch(path):
    return (run_git(["branch", "--show-current"], path) or "").strip() or "(detached)"


def state_path(root):
    gd = run_git(["rev-parse", "--absolute-git-dir"], root)
    base = gd.strip() if gd else os.path.join(root, ".git")
    return os.path.join(base, "multi-clone", "state.json")


def load_state(root):
    try:
        with open(state_path(root), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(root, state):
    path = state_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def now_in(tzname):
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo(tzname))
    except Exception:
        if tzname in FIXED_OFFSETS:
            return datetime.now(timezone(timedelta(hours=FIXED_OFFSETS[tzname])))
        return datetime.now()


def research_timezone(path):
    """research-memory の設定のタイムゾーン（なければ Asia/Tokyo）。"""
    try:
        with open(os.path.join(path, ".research-memory.json"), encoding="utf-8") as f:
            return json.load(f).get("timezone") or "Asia/Tokyo"
    except Exception:
        return "Asia/Tokyo"


# サブの clone を新しいセッションに自動で加えるための登録先（Claude Code の設定。コミットしない）
SETTINGS_LOCAL = os.path.join(".claude", "settings.local.json")


def _dirs_in(settings_path):
    """設定ファイルの permissions.additionalDirectories を絶対パスの一覧で返す。"""
    try:
        with open(settings_path, encoding="utf-8") as f:
            data = json.load(f)
        dirs = (data.get("permissions") or {}).get("additionalDirectories") or []
    except Exception:
        return []
    out = []
    for d in dirs if isinstance(dirs, list) else []:
        if isinstance(d, str) and d.strip():
            # 相対パスの基準は公式ドキュメントに書かれていないので、絶対パスの項目だけを数える
            d = os.path.expanduser(d.strip())
            if os.path.isabs(d):
                out.append(os.path.normpath(d))
    return out


def registered_dirs(root):
    """新しいセッションに加わる追加のディレクトリ（ルートの settings.local.json・settings.json とユーザーの設定）。"""
    user_dir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    paths = [
        os.path.join(root, SETTINGS_LOCAL),
        os.path.join(root, ".claude", "settings.json"),
        os.path.join(user_dir, "settings.json"),
    ]
    out = []
    for p in paths:
        out.extend(_dirs_in(p))
    return out


def is_covered(path, dirs):
    """path が dirs のどれか（またはその下）に入っているか。"""
    real = os.path.realpath(path)
    for d in dirs:
        base = os.path.realpath(d)
        if real == base or real.startswith(base.rstrip(os.sep) + os.sep):
            return True
    return False


def main_worktree(root):
    """root が git の追加の worktree なら、メインの worktree のパスを返す（そうでなければ None）。"""
    gd = run_git(["rev-parse", "--absolute-git-dir"], root)
    common = run_git(["rev-parse", "--git-common-dir"], root)
    if not gd or not common:
        return None
    gd = os.path.realpath(gd.strip())
    common = os.path.realpath(os.path.join(root, common.strip()))
    if gd == common or os.path.basename(common) != ".git":
        return None
    return os.path.dirname(common)
