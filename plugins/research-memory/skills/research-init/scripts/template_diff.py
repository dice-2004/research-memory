#!/usr/bin/env python3
"""研究リポジトリのファイルと、research-memory のテンプレートとの差分を機械的に出す（読むだけ）。

使い方（研究リポジトリの中で実行する）:
  python3 template_diff.py [-o 出力ファイル] [--root 研究リポジトリ] [--ref 比べるテンプレートの版]

  -o      出力をファイルに書く（標準出力には行数だけ出す）。省略すると標準出力に出す。
  --root  研究リポジトリのルート（省略すると今いる場所の git のルート）。
  --ref   比べるテンプレートを、タグやコミットで指定する（例 v0.3.6）。省略すると自動で決める。

ファイルごとに次の2つを出す。
  研究側の変更      ＝ テンプレート（研究リポジトリの template_version の版）→ 今の研究側のファイル
  テンプレート側の変更 ＝ テンプレート（template_version の版）→ 今のプラグインのテンプレート
ルールのファイル（AGENTS.md など）は全文の差分、研究の中身のファイル（MEMORY.md・docs/ の多く）は
構成（見出し・> の行・表の見出し）だけの差分にする。研究の中身を外に出さずに済むようにするため。
.claude/settings.json（テンプレートでは claude-settings.json）は、permissions の deny・ask の規則だけを比べる
（allow はテンプレートの規則と同じものだけ。ほかのキーの値は出さない）。
比べた版のテンプレートに無く、研究側にもとからあるファイルは、今のテンプレートとの違いを出す。
ほかに、.gitattributes、テンプレートに無い docs/ のファイル（名前と見出し）、AI 向けの指示のファイル、
.claude/ の中身（JSON はキーだけ）、Claude Code の auto memory を出す。

比べるテンプレートの版は、プラグインのフォルダが git の clone なら、タグ v<版> を使う。タグが無ければ、
テンプレートの research-memory.json の履歴から、その版の最後のコミットを探す。
研究リポジトリには何も書かない（-o で指定したファイルだけを書く）。Python 3.9+、標準ライブラリのみ。
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.normpath(os.path.join(HERE, "..", "templates"))
PLUGIN_JSON = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".claude-plugin", "plugin.json"))

# 全文の差分を出すルールのファイル（テンプレートでの名前）。ほかは構成だけ。
RULES = {"AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "docs/how_to_run.md", "docs/memory_rules.md",
         "logs/_template.md", "docs/papers/_template.md", "research-memory.json"}
SETTINGS = "claude-settings.json"  # permissions の規則だけを比べる
DEST = {"research-memory.json": ".research-memory.json", SETTINGS: ".claude/settings.json"}
SKIP = {"docs/papers/README.md", "docs/references.bib"}  # 生成されるもの・中身が研究そのもの
EXCLUDE = ("datasets/", "results/", "models/", "model_cache/", "outputs/", ".git/", "logs/",
           "experiments/", ".claude/worktrees/")
CAP = 400          # 1つの差分の最大行数
COMMITS = 10       # ファイルごとに出すコミットの数
MAX_BYTES = 20000  # 全文を出すファイルの上限
MAX_ITEMS = 50     # 一覧ごとの最大件数
WORKTREE = "<worktree>"
SAME = ["（同じ）"]


def run(args, cwd=None):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout if p.returncode == 0 else None


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def dest(rel):
    return DEST.get(rel, rel)


def perm_rules(text):
    """{"deny": [...], "ask": [...], "allow": [...]}。JSON として読めなければ None。"""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return None
    perms = data.get("permissions") if isinstance(data, dict) else None
    perms = perms if isinstance(perms, dict) else {}
    return {k: [r for r in (perms.get(k) or []) if isinstance(r, str)] if isinstance(perms.get(k), list) else []
            for k in ("deny", "ask", "allow")}


def perm_view(text, tmpl_text=None):
    """deny・ask の規則を1行ずつ（並べ替えて）。allow は件数と、テンプレートの規則と同じものだけ（値に秘密が入りうるため）。"""
    rules = perm_rules(text)
    if rules is None:
        return "（JSON として読めない）"
    lines = [f"{k}: {r}" for k in ("deny", "ask") for r in sorted(rules[k])]
    if tmpl_text is not None and rules["allow"]:
        t = perm_rules(tmpl_text) or {"deny": [], "ask": []}
        same = sorted(set(rules["allow"]) & set(t["deny"] + t["ask"]))
        lines.append(f"allow: （{len(rules['allow'])} 件。テンプレートの deny・ask と同じものだけ下に出す）")
        lines += [f"allow（テンプレートの規則と同じ）: {r}" for r in same]
    return "\n".join(lines)


def json_get(text, key):
    try:
        return json.loads(text or "{}").get(key)
    except (ValueError, AttributeError):
        return None


class Templates:
    """テンプレートの1つの版。ref が WORKTREE なら今のファイル、それ以外は git の版から読む。"""

    def __init__(self, ref, top=None, prefix=""):
        self.ref, self.top, self.prefix = ref, top, prefix

    def files(self):
        if self.ref == WORKTREE:
            out = []
            for d, dirs, fs in os.walk(TEMPLATES):
                dirs[:] = [x for x in dirs if x != "__pycache__"]
                out += [os.path.relpath(os.path.join(d, f), TEMPLATES).replace(os.sep, "/") for f in fs]
            return sorted(out)
        ls = run(["git", "-C", self.top, "ls-tree", "-r", "-z", "--name-only", self.ref, "--", self.prefix]) or ""
        return sorted(x[len(self.prefix):] for x in ls.split("\0") if x.startswith(self.prefix))

    def read(self, rel):
        if self.ref == WORKTREE:
            return read(os.path.join(TEMPLATES, rel))
        return run(["git", "-C", self.top, "show", f"{self.ref}:{self.prefix}{rel}"])


def plugin_git():
    """(git のルート, テンプレートのフォルダのルートからのパス)。git の clone でなければ (None, "")。"""
    top = (run(["git", "-C", TEMPLATES, "rev-parse", "--show-toplevel"]) or "").strip()
    if not top:
        return None, ""
    prefix = (run(["git", "-C", TEMPLATES, "rev-parse", "--show-prefix"]) or "").strip()
    return top, prefix


def resolve_old(ver, cur_ver, top, prefix, ref_arg):
    """比べるテンプレートの版を決める。戻り値は (Templates または None, 説明)。None は「今のテンプレートで代用」。"""
    if ref_arg:
        if not top:
            return None, f"--ref {ref_arg} を指定したが、プラグインのフォルダが git の clone ではない"
        if not run(["git", "-C", top, "rev-parse", "-q", "--verify", ref_arg + "^{commit}"]):
            return None, f"--ref {ref_arg} がプラグインの git に見つからない"
        return Templates(ref_arg, top, prefix), f"{ref_arg}（--ref で指定）"
    if not ver:
        return None, "template_version が記録されていない（0.3.2 より前の初期設定）"
    if ver == cur_ver:
        return Templates(WORKTREE), f"{ver}（今のプラグインと同じ版）"
    if not top:
        return None, f"プラグインのフォルダが git の clone ではないので、{ver} のテンプレートを取り出せない"
    tag = f"v{ver}"
    if run(["git", "-C", top, "rev-parse", "-q", "--verify", tag + "^{commit}"]):
        short = (run(["git", "-C", top, "rev-parse", "--short", tag + "^{commit}"]) or "").strip()
        return Templates(tag, top, prefix), f"{ver}（タグ {tag}、{short}）"
    path = prefix + "research-memory.json"
    pat = '"template_version": *"' + re.escape(ver) + '"'
    hits = (run(["git", "-C", top, "log", "--format=%H", "-G", pat, "--", path]) or "").split()
    if hits:
        newest = hits[0]
        # その版を記録した行に最後に触れたコミット。そこで版が変わっていれば、その1つ前が「その版の最後」。
        still = json_get(run(["git", "-C", top, "show", f"{newest}:{path}"]), "template_version") == ver
        # 版が変わっていなければ（今のコミットもその版）、その版の最後は HEAD。
        ref = "HEAD" if still else newest + "^"
        short = (run(["git", "-C", top, "rev-parse", "--short", ref]) or "").strip()
        return Templates(ref, top, prefix), f"{ver}（タグ {tag} が無いので、履歴から探したその版の最後のコミット {short}）"
    return None, f"プラグインの git に {ver} の版が見つからない"


def is_table_sep(line):
    t = line.strip()
    return t.startswith("|") and "-" in t and set(t) <= set("|:- ")


def structure(text):
    """見出し・> の行・表の見出しの行だけを残す。コードブロックの中は見ない（# のコメントを拾わないため）。"""
    lines = (text or "").splitlines()
    out, fence = [], False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        if re.match(r"#{1,6}(\s|$)", s) or s.startswith(">") or (
                s.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1])):
            out.append(line)
    return "\n".join(out)


def udiff(a, b, name_a, name_b, n=1):
    d = list(difflib.unified_diff((a or "").splitlines(), (b or "").splitlines(), name_a, name_b, n=n, lineterm=""))
    if not d:
        return SAME
    if len(d) > CAP:
        return d[:CAP] + [f"…（{len(d) - CAP} 行省略）"]
    return d


def research_files(root):
    """(Git で見えるファイル, .gitignore で除外されたもの)。除外されたものは名前の一覧にだけ使う。"""
    def z(*args):
        return [x for x in (run(["git", "-C", root, *args, "-z"]) or "").split("\0") if x]
    seen = set(z("ls-files")) | set(z("ls-files", "--others", "--exclude-standard"))
    ignored = set(z("ls-files", "--others", "--ignored", "--exclude-standard", "--directory"))
    keep = lambda names: sorted(f for f in names if not f.startswith(EXCLUDE))
    return keep(seen), keep(ignored)


def main():
    ap = argparse.ArgumentParser(description="研究リポジトリとテンプレートの差分を出す（読むだけ）")
    ap.add_argument("-o", "--output")
    ap.add_argument("--root")
    ap.add_argument("--ref")
    a = ap.parse_args()

    start = a.root or os.getcwd()
    root = (run(["git", "-C", start, "rev-parse", "--show-toplevel"]) or "").strip()
    if not root:
        print(f"git のリポジトリではありません: {start}", file=sys.stderr)
        return 1

    cfg_text = read(os.path.join(root, ".research-memory.json"))
    cfg_note = None
    try:
        cfg = json.loads(cfg_text) if cfg_text is not None else {}
    except ValueError:
        cfg, cfg_note = {}, ".research-memory.json が JSON として読めない"
    ver = cfg.get("template_version") if isinstance(cfg, dict) else None
    if ver is not None and not isinstance(ver, str):
        cfg_note, ver = f"template_version が文字列でない（{ver!r}）", None
    cur_ver = json_get(read(PLUGIN_JSON), "version")
    top, prefix = plugin_git()
    old, how = resolve_old(ver, cur_ver, top, prefix, a.ref)
    if cfg_note and old is None:
        how = cfg_note
    old_label = a.ref or ver
    new = Templates(WORKTREE)
    fallback = old is None
    if fallback:
        old = new
    show_tmpl_changes = not fallback and old.ref != WORKTREE

    out = []
    p = out.append
    gitr = ["git", "-C", root]
    branch = (run(gitr + ["branch", "--show-current"]) or "").strip() or "（detached）"
    head = (run(gitr + ["rev-parse", "--short", "HEAD"]) or "").strip() or "（コミットなし）"
    last_up = (run(gitr + ["log", "-n1", "--format=%h %ad %s", "--date=short", "-G", "template_version",
                           "--", ".research-memory.json"]) or "").strip()
    p("# research-memory のテンプレートとの差分（template_diff.py の出力）")
    p("")
    p(f"- 研究リポジトリ: {os.path.basename(root)}（ブランチ {branch}、HEAD {head}）")
    p(f"- 研究リポジトリの template_version: {ver or '記録なし'} / 今のプラグインの版: {cur_ver or '不明'}")
    if cfg_text is None:
        p("- 注意: .research-memory.json が無い（research-init の初期設定をしていない可能性）")
    elif cfg_note:
        p(f"- 注意: {cfg_note}")
    p(f"- 比べたテンプレート: {how}" if not fallback else
      f"- 比べたテンプレート: 今のテンプレート（{how}。そのため「研究側の変更」には、版の間のテンプレートの変更も混ざる。"
      "「テンプレート側の変更」は出せない）")
    p(f"- 最後のアップグレードのコミット（.research-memory.json の template_version が変わったもの）: {last_up or '不明'}")
    p("- 貼る前に、秘密（トークン・パスワード）や個人的な内容が入っていないか確かめてください。")
    p("- 見方: 「研究側の変更」の - はテンプレートにあって研究側に無い行、+ は研究側で足した行。"
      "「テンプレート側の変更」の + はその後のテンプレートで増えた行。")

    old_files, new_files = old.files(), new.files()
    for rel in sorted(set(old_files) | set(new_files)):
        if rel in SKIP:
            continue
        path = dest(rel)
        full = rel in RULES
        perm = rel == SETTINGS
        cur = read(os.path.join(root, path))
        kind = ("permissions の deny・ask の規則だけの差分" if perm else
                "全文の差分" if full else "構成（見出し・> の行・表の見出し）だけの差分")
        p("")
        p(f"## {path} [{kind}]")
        if rel not in old_files:
            p("- テンプレート: 比べた版の後に増えたファイル")
        elif rel not in new_files:
            p("- テンプレート: 今のテンプレートでは無くなったファイル")
        if cur is None:
            p("- 研究側: 無い")
        else:
            st = (run(gitr + ["--no-optional-locks", "status", "--short", "--ignored", "--", path]) or "").strip()
            p(f"- 状態: {st or '変更なし（コミット済み）'}")
            # 比べた版のテンプレートに無いファイルが研究側にもとからあれば、今のテンプレートと比べる
            base = old if rel in old_files else new
            label = "研究側の変更" if rel in old_files else "今のテンプレートとの違い"
            tname = ("template/" if rel in old_files else f"template-{cur_ver}/") + path
            t = base.read(rel)
            d = (udiff(perm_view(t), perm_view(cur, t), tname, path, n=0) if perm else
                 udiff(t, cur, tname, path) if full else
                 udiff(structure(t), structure(cur), tname, path, n=0))
            if d == SAME:
                p(f"- {label}: なし（" + ("規則はテンプレートと同じ）" if perm else "テンプレートと同じ）" if full
                                         else "構成はテンプレートと同じ。中身は比べていない）"))
            else:
                if full or perm:  # 研究の中身のファイルは、コミットの題名も出さない
                    lg = (run(gitr + ["log", "--format=  %h %ad %s", "--date=short", "-n", str(COMMITS),
                                      "--", path]) or "").rstrip()
                    p(f"- コミット（新しい順、最大{COMMITS}）:")
                    p(lg or "  なし")
                p("")
                p(f"### {label}（" + ("テンプレート → 研究側" if rel in old_files
                                      else "今のテンプレート → 研究側。比べた版のテンプレートには無かったファイル") + "）")
                p("```diff")
                out.extend(d)
                p("```")
        if show_tmpl_changes:
            a_t = old.read(rel) if rel in old_files else ""
            b_t = new.read(rel) if rel in new_files else ""
            if perm:
                a_t, b_t = (perm_view(a_t) if a_t else ""), (perm_view(b_t) if b_t else "")
            d = udiff(a_t, b_t, f"template-{old_label}/{path}", f"template-{cur_ver}/{path}")
            if d == SAME:
                p(f"- テンプレート側の変更（{old_label} → {cur_ver}）: なし")
            else:
                p("")
                p(f"### テンプレート側の変更（{old_label} → {cur_ver}）")
                p("```diff")
                out.extend(d)
                p("```")

    p("")
    p("## .gitattributes")
    ga = read(os.path.join(root, ".gitattributes"))
    p("```")
    p((ga or "（無い）").rstrip())
    p("```")

    files, ignored = research_files(root)
    known = {dest(r) for r in set(old_files) | set(new_files)}
    p("")
    p("## テンプレートに無い docs/ のファイル（名前と見出しだけ）")
    extra = [f for f in files if f.startswith("docs/") and f.endswith(".md") and f not in known
             and not f.startswith("docs/papers/")]
    for f in extra[:MAX_ITEMS]:
        hs = [ln.lstrip("# ").strip() for ln in (read(os.path.join(root, f)) or "").splitlines() if ln.startswith("#")][:12]
        p(f"- {f}: " + " / ".join(hs))
    if not extra:
        p("- なし")
    elif len(extra) > MAX_ITEMS:
        p(f"- …（ほか {len(extra) - MAX_ITEMS} 件）")
    others = [f for f in files if f.startswith("docs/") and not f.endswith(".md") and f not in known
              and not f.startswith("docs/papers/")]
    if others:
        p("- .md 以外（名前だけ）: " + " ".join(others[:MAX_ITEMS]) + (" …" if len(others) > MAX_ITEMS else ""))
    papers = [f for f in files if f.startswith("docs/papers/") and f.endswith(".md")
              and os.path.basename(f) not in ("README.md", "_template.md")]
    p(f"- （docs/papers/ の論文ノート: {len(papers)} 件。中身は出さない）")

    p("")
    p("## AI 向けの指示のファイル（テンプレートに無いもの。全文）")
    instr = [f for f in files if os.path.basename(f.rstrip("/")) in ("CLAUDE.md", "AGENTS.md", "CLAUDE.local.md")
             and f not in known and not f.startswith(".claude/")]
    for f in instr[:MAX_ITEMS]:
        text = read(os.path.join(root, f))
        p("")
        p(f"### {f}")
        p("```")
        p("（20KB を超えるので省略）" if text and len(text.encode()) > MAX_BYTES else (text or "（読めない）").rstrip())
        p("```")
    if not instr:
        p("- なし")

    p("")
    p("## .claude/ の中身（.md は全文、.json はキーだけ、ほかは名前だけ。worktrees/ は除く）")
    croot = os.path.join(root, ".claude")
    listed = 0
    is_link = os.path.islink(croot)
    if is_link:
        p("- .claude はシンボリックリンクなので、たどらない")
    for d, dirs, fs in ([] if is_link else os.walk(croot)):
        rel_d = os.path.relpath(d, root).replace(os.sep, "/")
        dirs[:] = sorted(x for x in dirs if not (rel_d == ".claude" and x == "worktrees"))
        for name in sorted(fs):
            f = f"{rel_d}/{name}"
            listed += 1
            if listed > 200:
                break
            full_path = os.path.join(d, name)
            if name.endswith(".md"):
                text = read(full_path)
                p("")
                p(f"### {f}")
                p("```")
                p("（20KB を超えるので省略）" if text and len(text.encode()) > MAX_BYTES else (text or "（読めない）").rstrip())
                p("```")
            elif name.endswith(".json"):
                try:
                    data = json.loads(read(full_path) or "")
                    keys = ", ".join(data.keys()) if isinstance(data, dict) else type(data).__name__
                except ValueError:
                    keys = "（JSON として読めない）"
                p(f"- {f}: キー {keys}（値は出さない。必要なら見て貼る）")
            else:
                p(f"- {f}")
    if listed == 0:
        p("- なし")
    elif listed > 200:
        p("- …（200 件を超えるので省略）")

    p("")
    cdir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    enc = re.sub(r"[^A-Za-z0-9]", "-", root)
    md = os.path.join(cdir, "projects", enc, "memory")  # このリポジトリのルートで起動したセッションのもの
    try:
        mem = [os.path.join(md, f) for f in sorted(os.listdir(md)) if f.endswith(".md")][:MAX_ITEMS]
    except OSError:
        mem = []
    p("## Claude Code の auto memory（全文）" if mem else "## Claude Code の auto memory: 見つからない")
    for f in mem:
        text = read(f)
        p("")
        p(f"### {os.path.relpath(f, cdir)}")
        p("```")
        p("（20KB を超えるので省略）" if text and len(text.encode()) > MAX_BYTES else (text or "（読めない）").rstrip())
        p("```")

    p("")
    tops = sorted({f.rstrip("/").split("/")[0] for f in files + ignored})
    p("## そのほか（ルートにある名前だけ）: " + " ".join(tops))

    text = "\n".join(out) + "\n"
    if a.output:
        os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"書き出しました: {a.output}（{text.count(chr(10))} 行）")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
