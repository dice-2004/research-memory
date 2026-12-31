"""research-memory プラグインの動作確認（開発用）。

使い方: python3 tests/smoke_test.py
テンプレートから一時的な研究リポジトリを作り、各 hook と文献スクリプトを実際に動かして結果を確かめる。
標準ライブラリだけで動く。ネットワークは使わない（fetch_bibtex.py の通信は試さない）。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "research-memory")
SCRIPTS = os.path.join(PLUGIN, "scripts")
LIT = os.path.join(PLUGIN, "skills", "literature", "scripts")
TEMPLATES = os.path.join(PLUGIN, "skills", "research-init", "templates")
NOTE_SKILL = os.path.join(PLUGIN, "skills", "personal-note")

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else f"\n     {detail}"))


def hook(script, payload, cwd=None, env=None):
    e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    e.update(env or {})
    p = subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, script)],
        input=json.dumps(payload), capture_output=True, text=True, cwd=cwd, timeout=30, env=e,
    )
    return p.returncode, p.stdout, p.stderr


def git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo,
                   check=True, capture_output=True)


def make_repo(base, name="repo"):
    repo = os.path.join(base, name)
    shutil.copytree(TEMPLATES, repo)
    os.rename(os.path.join(repo, "research-memory.json"), os.path.join(repo, ".research-memory.json"))
    os.makedirs(os.path.join(repo, ".claude"))
    os.rename(os.path.join(repo, "claude-settings.json"), os.path.join(repo, ".claude", "settings.json"))
    os.makedirs(os.path.join(repo, "src"))
    with open(os.path.join(repo, "src", "a.py"), "w") as f:
        f.write("a\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    return repo


def main():
    # 0. 版の整合
    with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")) as f:
        pver = json.load(f)["version"]
    with open(os.path.join(TEMPLATES, "research-memory.json")) as f:
        tver = json.load(f).get("template_version")
    check("plugin.json の version と template_version が同じ", pver == tver, f"{pver} != {tver}")

    # 0b. personal-note Skill（個人ノート）
    with open(os.path.join(NOTE_SKILL, "SKILL.md"), encoding="utf-8") as f:
        skill = f.read()
    front = skill.split("---")[1]
    check("personal-note: 呼んだときだけ動く（disable-model-invocation）", "disable-model-invocation: true" in front)
    tdir = os.path.join(NOTE_SKILL, "templates")
    have = set(os.listdir(tdir))
    named = set(re.findall(r"`([a-z]+\.md)`", skill))
    check("personal-note: SKILL.md が挙げる見本と templates/ のファイルが一致", named == have, f"{sorted(named)} != {sorted(have)}")
    with open(os.path.join(tdir, "result.md"), encoding="utf-8") as f:
        tpl_heads = [l.rstrip() for l in f if l.startswith("## ")]
    result_para = [l for l in skill.splitlines() if l.startswith("**結果 notes**")][0]
    skill_heads = re.findall(r"`(## \d\. [^`]+)`", result_para)
    check("personal-note: 結果ノートの節が SKILL.md と見本で同じ順", tpl_heads == skill_heads, f"{tpl_heads} != {skill_heads}")
    with open(os.path.join(tdir, "result.md"), encoding="utf-8") as f:
        tpl = f.read()
    sub_tpl = [l.split("：")[0].split(":")[0] for l in tpl.splitlines() if l.startswith("### 1.")]
    sub_skill = [h.split(":")[0] for h in re.findall(r"`(### 1\.\d [^`]+)`", result_para)]
    check("personal-note: 結果ノートの 1.1〜1.3 が SKILL.md と見本で同じ順", sub_tpl == sub_skill, f"{sub_tpl} != {sub_skill}")
    blocks_skill = re.findall(r"`(\*\*[^`*]+\*\*)`", skill.split("Inside §2")[1].split("\n")[0])
    sec2 = tpl.split("\n## 2.")[1].split("\n## 3.")[0]
    blocks_tpl = [b for b in re.findall(r"^(\*\*[^*]+\*\*)", sec2, re.M)]
    check("personal-note: 結果ノートの §2 のブロックが SKILL.md の順（何をしたか以外）",
          blocks_tpl == [b for b in blocks_skill if b != "**何をしたか**"], f"{blocks_tpl} != {blocks_skill}")
    check("personal-note: 結果ノートの見本に 一言でいうと・出典・次の実験がある",
          "> [!summary] 一言でいうと" in tpl and "\n出典: " in tpl and "\n→ 次の実験: " in tpl)
    bad = []
    for n in sorted(have):
        with open(os.path.join(tdir, n), encoding="utf-8") as f:
            fm = f.read().split("---")[1]
        bad += [n for l in fm.strip().splitlines() if ": " in l.split(": ", 1)[1]]
    check("personal-note: 見本の frontmatter の値に「: 」がない（Obsidian のプロパティが崩れる）", not bad, str(bad))
    with open(os.path.join(PLUGIN, "hooks", "hooks.json"), encoding="utf-8") as f:
        stop_prompts = [h["prompt"] for e in json.load(f)["hooks"]["Stop"] for h in e["hooks"] if h.get("type") == "prompt"]
    check("Stop の AI 判定: personal-note のノート作りは記録を求めない", bool(stop_prompts) and all("personal-note" in p for p in stop_prompts), str(len(stop_prompts)))
    with open(os.path.join(TEMPLATES, "research-memory.json")) as f:
        check("設定の見本に personal_notes_dir がある", "personal_notes_dir" in json.load(f))
    with open(os.path.join(TEMPLATES, "claude-settings.json")) as f:
        perms = json.load(f).get("permissions", {})
    check("操作の許可の見本: JSON として読め、deny と ask だけがある（allow は配らない）",
          set(perms) == {"deny", "ask"} and "Bash(git reset *--hard*)" in perms["deny"]
          and "Bash(git push *)" in perms["ask"], str(perms)[:300])
    with open(os.path.join(TEMPLATES, "AGENTS.md"), encoding="utf-8") as f:
        agents_t = f.read()
    check("AGENTS.md の見本が docs/memory_rules.md と .claude/settings.json を指す",
          "docs/memory_rules.md" in agents_t and ".claude/settings.json" in agents_t
          and os.path.isfile(os.path.join(TEMPLATES, "docs", "memory_rules.md")))
    wl = []
    for d, _, fs in os.walk(TEMPLATES):
        for n in fs:
            with open(os.path.join(d, n), encoding="utf-8") as f:
                if "[[" in f.read():
                    wl.append(n)
    check("研究リポジトリに配るテンプレートは wikilink を使わない（GitLab で読むため）", not wl, str(wl))

    base = tempfile.mkdtemp(prefix="rm-smoke-")
    try:
        repo = make_repo(base)

        # 1. SessionStart
        rc, out, err = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: MEMORY.md を渡す", rc == 0 and "MEMORY.md (current state" in out, err)
        check("SessionStart: 版が同じなら更新の通知を出さない", "template version" not in out)
        cfg_path = os.path.join(repo, ".research-memory.json")
        with open(cfg_path) as f:
            cfg = json.load(f)
        cfg.pop("template_version", None)
        with open(cfg_path, "w") as f:
            json.dump(cfg, f)
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: 版が記録されていなければ通知する", "template version not recorded" in out)

        # 1b. docs/feedback.md の「様子見」の行
        fb_head = "under observation (docs/feedback.md"
        check("SessionStart: テンプレートのままの feedback.md では何も渡さない", fb_head not in out, out[:800])
        fb = os.path.join(repo, "docs", "feedback.md")
        with open(fb, encoding="utf-8") as f:
            fb_orig = f.read()
        table = fb_orig[: fb_orig.index("| <YYYY-MM-DD>")]
        pre = "| 状態 | 意味 |\n|---|---|\n| 様子見 | 前の表の行 |\n\n"
        with open(fb, "w", encoding="utf-8") as f:
            f.write(pre + table
                    + "| 2026-12-01 | 結論から書く `a\\|b` | （未確認） | 最初の行に結論 | 様子見 | — |\n"
                    + "| 2026-12-02 | 見積もりで実行しない | 時間がかかる | 推測で答える | ルール化済み（AGENTS.md §4） | — |\n"
                    + "| 2026-12-03 | 表は使わない | （未確認） | 箇条書き | 取り下げ | — |\n"
                    + "| 2026-12-04 | 飾り付きの状態 | （未確認） | 対応 | `様子見` | — |\n"
                    + "| 2026-12-05 | grep x | head の形を使う | （未確認） | 対応 | **様子見（ルール化は見送り 2026-12-06）** | — |\n"
                    + "| 2026-12-07 | 長い行" + "い" * 400 + "末尾 | （未確認） | 対応 | 様子見 | — |\n"
                    + "\n## メモ\n\n| 日付 | 状態 |\n|---|---|\n| 2026-12-08 | 様子見 後ろの表の行 |\n")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: feedback.md の「様子見」の行を渡す",
              fb_head in out and "結論から書く `a\\|b`" in out and "| 日付 |" in out, out[-2000:])
        check("SessionStart: 「ルール化済み」「取り下げ」の行は渡さない",
              "見積もりで実行しない" not in out and "表は使わない" not in out, out[-2000:])
        check("SessionStart: 状態の欄の飾り（` や **）と、\\| にしていない | があっても拾う",
              "飾り付きの状態" in out and "grep x | head" in out, out[-2000:])
        check("SessionStart: 一覧より前の表・後ろの表の行は拾わない",
              "前の表の行" not in out and "後ろの表の行" not in out, out[-2000:])
        check("SessionStart: 長い行は切り詰める", "長い行" in out and "末尾" not in out, out[-2000:])
        with open(fb, "w", encoding="utf-8") as f:
            f.write(table + "".join(
                f"| 2026-12-{i:02d} | 指摘その{i:02d}{'あ' * 60} | （未確認） | 対応{i:02d} | 様子見 | — |\n"
                for i in range(1, 21)))
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: 「様子見」が多いと新しい行を優先し、見直しを促す",
              "指摘その20" in out and "指摘その01" not in out and "not shown" in out
              and "There are 20 様子見 rows" in out, out[-2500:])
        mem = os.path.join(repo, "MEMORY.md")
        with open(mem, encoding="utf-8") as f:
            mem_orig = f.read()
        with open(mem, "w", encoding="utf-8") as f:
            f.write(mem_orig + "\n" + "う" * (5900 - len(mem_orig)) + "\n")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "compact"})
        check("SessionStart: MEMORY.md が長くても、「様子見」の行で末尾（圧縮後の案内）を押し出さない",
              "The context was compacted" in out and "様子見" in out and "Output truncated" not in out
              and "There are 20" not in out, f"{len(out)} chars\n{out[-800:]}")
        with open(mem, "w", encoding="utf-8") as f:
            f.write(mem_orig)
        os.remove(fb)
        rc, out, err = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: feedback.md がなくても動く", rc == 0 and fb_head not in out, err)
        git(repo, "checkout", "-q", "docs/feedback.md")

        # 2. PostToolUse（エージェントの編集の記録）と git status の印
        with open(os.path.join(repo, "src", "a.py"), "a") as f:
            f.write("agent\n")
        hook("record_edit.py", {"cwd": repo, "tool_name": "Edit",
                                "tool_input": {"file_path": os.path.join(repo, "src", "a.py")}})
        hook("record_edit.py", {"cwd": repo, "tool_name": "Write", "tool_input": {"file_path": "/etc/hosts"}})
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("PostToolUse: 編集したファイルに [agent …] の印が付く", " M src/a.py  [agent " in out, out[-600:])
        time.sleep(1.1)
        with open(os.path.join(repo, "src", "a.py"), "a") as f:
            f.write("user\n")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("PostToolUse: その後に変わったら changed since になる", "changed since]" in out)
        git(repo, "commit", "-qam", "c")
        hook("session_start.py", {"cwd": repo, "source": "startup"})
        with open(os.path.join(repo, ".git", "research-memory", "state.json")) as f:
            st = json.load(f)
        check("PostToolUse: 作業ツリーがきれいになったら記録を消す", st.get("agent_edits") == {}, str(st.get("agent_edits")))

        # 3. Stop（記録漏れ）
        time.sleep(1.1)
        with open(os.path.join(repo, "src", "a.py"), "a") as f:
            f.write("change\n")
        _, out, _ = hook("stop_check.py", {"cwd": repo})
        check("Stop: 研究に関わる変更があり、ログが古ければ止める", '"decision": "block"' in out, out)
        _, out, _ = hook("stop_check.py", {"cwd": repo})
        check("Stop: 同じ変更では2回止めない", out.strip() == "", out)
        _, out, _ = hook("stop_check.py", {"cwd": repo, "stop_hook_active": True})
        check("Stop: stop_hook_active なら通す", out.strip() == "")

        # 4. PreToolUse（MEMORY.md の承認制）
        _, out, _ = hook("guard_memory.py", {"cwd": repo, "tool_name": "Edit",
                                             "tool_input": {"file_path": os.path.join(repo, "MEMORY.md")}})
        check("PreToolUse: MEMORY.md の編集は承認を求める", '"permissionDecision": "ask"' in out, out)
        _, out, _ = hook("guard_memory.py", {"cwd": repo, "tool_name": "Edit",
                                             "tool_input": {"file_path": os.path.join(repo, "src", "a.py")}})
        check("PreToolUse: ほかのファイルは素通り", out.strip() == "", out)
        _, out, _ = hook("guard_memory.py", {"cwd": repo, "tool_name": "Bash",
                                             "tool_input": {"command": "echo x >> MEMORY.md"}})
        check("PreToolUse: Bash での MEMORY.md への書き込みも承認を求める", '"ask"' in out, out)

        # 4b. hook の基準は CLAUDE_PROJECT_DIR を優先する（cd しても切り替わらない）
        other = make_repo(base, "other_repo")
        _, out, _ = hook("guard_memory.py", {"cwd": other, "tool_name": "Edit",
                                             "tool_input": {"file_path": os.path.join(repo, "MEMORY.md")}},
                         env={"CLAUDE_PROJECT_DIR": repo})
        check("hook の基準: cwd が別のリポジトリでも CLAUDE_PROJECT_DIR を優先する", '"ask"' in out, out)

        # 4c. clone を複数並べて使うとき（multi-clone の設定）: ログ・編集の印・記録漏れの検出は clone ごと
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("複数 clone: 設定がなければほかの clone の節を出さない", "Other clones" not in out)
        A = make_repo(base, "A")
        B = os.path.join(base, "B")
        subprocess.run(["git", "clone", "-q", A, B], check=True, capture_output=True)
        with open(os.path.join(A, ".multi-clone.local.json"), "w") as f:
            json.dump({"clones": {"A": ".", "B": "../B"}}, f)
        envA = {"CLAUDE_PROJECT_DIR": A}
        with open(os.path.join(B, "src", "a.py"), "a") as f:
            f.write("user, before the session\n")
        _, out, _ = hook("session_start.py", {"cwd": A, "source": "startup"}, env=envA)
        sub = out.split("Other clones in this session", 1)[-1] if "Other clones in this session" in out else ""
        m = re.search(re.escape(os.path.join(B, "logs")) + r"/\d{4}-\d{2}-\d{2}\.md", sub)
        check("複数 clone: 起動時に、ほかの clone の今日のログファイルを絶対パスで出す", bool(m), out[-900:])
        check("複数 clone: ほかの clone の未コミットの変更も出す", " M src/a.py" in sub, sub)
        _, out, _ = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: 起動前からあった B の変更では止めない", out.strip() == "", out)
        time.sleep(1.1)
        with open(os.path.join(B, "src", "a.py"), "a") as f:
            f.write("agent in B\n")
        hook("record_edit.py", {"cwd": B, "tool_name": "Edit",
                                "tool_input": {"file_path": os.path.join(B, "src", "a.py")}}, env=envA)
        st_b = os.path.join(B, ".git", "research-memory", "state.json")
        st_a = os.path.join(A, ".git", "research-memory", "state.json")
        with open(st_b) as f:
            edits_b = json.load(f).get("agent_edits", {})
        with open(st_a) as f:
            edits_a = json.load(f).get("agent_edits", {})
        check("複数 clone: B の編集は B の状態に記録し、A には記録しない",
              "src/a.py" in edits_b and "src/a.py" not in edits_a, f"{edits_b} / {edits_a}")
        _, out, _ = hook("session_start.py", {"cwd": A, "source": "startup"}, env=envA)
        check("複数 clone: B の未コミットの変更に [agent …] の印が付く", " M src/a.py  [agent " in out.split("Other clones", 1)[-1], out[-900:])
        def edit_b(text):
            time.sleep(1.1)
            with open(os.path.join(B, "src", "a.py"), "a") as f:
                f.write(text)
            hook("record_edit.py", {"cwd": B, "tool_name": "Edit",
                                    "tool_input": {"file_path": os.path.join(B, "src", "a.py")}}, env=envA)

        b_log = m.group(0) if m else os.path.join(B, "logs", "x.md")
        a_log = os.path.join(A, os.path.relpath(b_log, B))
        edit_b("agent in B again\n")
        time.sleep(1.1)
        with open(a_log, "w") as f:
            f.write("# A のログ\n")
        _, out, _ = hook("stop_check.py", {"cwd": B}, env=envA)
        check("複数 clone: A のログを書いても、B の変更は B のログと比べて止める（B のログのパスを示す）",
              '"block"' in out and b_log in out, out)
        _, out, _ = hook("stop_check.py", {"cwd": B}, env=envA)
        check("複数 clone: 同じ変更では2回止めない", out.strip() == "", out)
        time.sleep(1.1)
        with open(os.path.join(B, "src", "a.py"), "a") as f:
            f.write("user in B (Claude is not working there)\n")
        _, out, _ = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: Claude が編集していない B の変更（ユーザーの作業）では止めない", out.strip() == "", out)
        edit_b("agent in B, third\n")
        time.sleep(1.1)
        with open(b_log, "w") as f:
            f.write("# B のログ\n")
        _, out, _ = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: B のログが B の変更より新しければ止めない", out.strip() == "", out)
        time.sleep(1.1)
        with open(os.path.join(A, "src", "a.py"), "a") as f:
            f.write("change in A\n")
        _, out, _ = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: A だけの変更でも、A のログを絶対パスで示す", '"block"' in out and a_log in out, out)
        time.sleep(1.1)
        with open(os.path.join(A, "src", "a.py"), "a") as f:
            f.write("change in A again\n")
        edit_b("agent in B, fourth\n")
        _, out, _ = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: A と B の両方に漏れがあれば、1つの理由に両方のログを並べる",
              out.count('"decision": "block"') == 1 and a_log in out and b_log in out, out)
        bstate = os.path.join(B, ".git", "research-memory")
        shutil.rmtree(bstate)
        with open(bstate, "w") as f:
            f.write("not a directory\n")
        rc, out, err = hook("session_start.py", {"cwd": A, "source": "startup"}, env=envA)
        check("複数 clone: B の状態が読み書きできなくても、A の起動時の読み込みは動く",
              rc == 0 and "MEMORY.md (current state" in out, err[-400:])
        time.sleep(1.1)
        with open(os.path.join(A, "src", "a.py"), "a") as f:
            f.write("change in A, third\n")
        rc, out, err = hook("stop_check.py", {"cwd": A}, env=envA)
        check("複数 clone: B の状態が壊れていても、A の記録漏れの検出は動く", rc == 0 and '"block"' in out, err[-400:])
        with open(os.path.join(A, ".multi-clone.local.json"), "w") as f:
            json.dump({"clones": ["A", "B"]}, f)
        rc, out, err = hook("session_start.py", {"cwd": A, "source": "startup"}, env=envA)
        check("複数 clone: 設定の形が違っても落ちず、ほかの clone の節を出さない",
              rc == 0 and "Other clones" not in out, err[-400:])

        # 5. PreCompact（会話の控え）
        tr = os.path.join(base, "transcript.jsonl")
        with open(tr, "w") as f:
            f.write('{"x":1}\n')
        rc, _, err = hook("pre_compact.py", {"cwd": repo, "transcript_path": tr, "trigger": "auto"})
        tdir = os.path.join(repo, ".git", "research-memory", "transcripts")
        saved = os.listdir(tdir) if os.path.isdir(tdir) else []
        check("PreCompact: 会話の控えを .git/research-memory/transcripts/ に保存", rc == 0 and len(saved) == 1, err)
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "compact"})
        check("SessionStart（圧縮後）: 控えの場所を伝える", "The context was compacted" in out)

        # 6. 文献スクリプト
        p = subprocess.run([sys.executable, os.path.join(LIT, "check_papers.py"), repo],
                           capture_output=True, text=True)
        check("check_papers.py: テンプレートのままでエラーなし", p.returncode == 0, p.stdout + p.stderr)
        p = subprocess.run([sys.executable, os.path.join(LIT, "build_index.py"), repo, "--check"],
                           capture_output=True, text=True)
        check("build_index.py --check: 実行できる", p.returncode in (0, 1), p.stdout + p.stderr)

        # 6b. 同時に動く hook・日本語のパス・名前の変更・archive タグ・日本語のリンク
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "c3")
        names = [f"src/p{i}.py" for i in range(20)]
        for n in names:
            with open(os.path.join(repo, n), "w") as f:
                f.write("x\n")
        procs = [subprocess.Popen([sys.executable, os.path.join(SCRIPTS, "record_edit.py")],
                                  stdin=subprocess.PIPE, text=True) for _ in names]
        for pr, n in zip(procs, names):
            pr.communicate(json.dumps({"cwd": repo, "tool_name": "Write",
                                       "tool_input": {"file_path": os.path.join(repo, n)}}))
        with open(os.path.join(repo, ".git", "research-memory", "state.json")) as f:
            kept = json.load(f).get("agent_edits", {})
        check("PostToolUse: 20件を同時に記録しても消えない", all(n in kept for n in names), f"{len(kept)}/20")
        for n in names:
            os.remove(os.path.join(repo, n))

        jp = os.path.join(repo, "src", "日本語 名.py")
        with open(jp, "w") as f:
            f.write("x\n")
        hook("record_edit.py", {"cwd": repo, "tool_name": "Write", "tool_input": {"file_path": jp}})
        git(repo, "mv", "src/a.py", "src/b.py")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: 日本語・空白を含むファイル名にも印が付く", "?? src/日本語 名.py  [agent " in out, out[-700:])
        check("SessionStart: 名前の変更は変更後のパスで表示する", "R  src/b.py" in out, out[-700:])
        git(repo, "mv", "src/b.py", "src/a.py")
        os.remove(jp)

        git(repo, "tag", "archive/exp/001_x")
        with open(os.path.join(repo, "MEMORY.md"), "a") as f:
            f.write("\n| 案 | 理由 | 自分 | `archive/exp/001_x-v2` |\n")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: 名前の一部だけ一致する archive タグは未記録として知らせる",
              "Unrecorded archive tags" in out and "archive/exp/001_x" in out)
        git(repo, "tag", "archive/exp/003_y")
        with open(os.path.join(repo, "docs", "decisions.md"), "a", encoding="utf-8") as f:
            f.write("\n| 案Y | 理由 | 自分 | `archive/exp/003_y` | 2026-12-31 | 段階が終わった | — |\n")
        _, out, _ = hook("session_start.py", {"cwd": repo, "source": "startup"})
        check("SessionStart: docs/decisions.md に移した archive タグは知らせない",
              "archive/exp/003_y" not in out and "archive/exp/001_x" in out, out[-700:])
        git(repo, "checkout", "-q", "MEMORY.md", "docs/decisions.md")
        git(repo, "tag", "-d", "archive/exp/001_x", "archive/exp/003_y")

        note = os.path.join(repo, "docs", "literature", "overview.md")
        with open(os.path.join(repo, "docs", "papers", "日本語.md"), "w") as f:
            f.write("x\n")
        with open(note, "a") as f:
            f.write("\n[参考](../papers/%E6%97%A5%E6%9C%AC%E8%AA%9E.md)\n")
        p = subprocess.run([sys.executable, os.path.join(LIT, "check_papers.py"), repo],
                           capture_output=True, text=True)
        check("check_papers.py: URL エンコードされた日本語のリンクを切れていると判定しない",
              "リンク先 ../papers/%E6" not in p.stdout, p.stdout[-500:])
        git(repo, "checkout", "-q", "docs/literature/overview.md")
        os.remove(os.path.join(repo, "docs", "papers", "日本語.md"))

        # 8. テンプレートとの差分（research-init の template_diff.py）
        td = os.path.join(PLUGIN, "skills", "research-init", "scripts", "template_diff.py")
        fresh = make_repo(base, "td_fresh")
        p = subprocess.run([sys.executable, td, "--root", fresh], capture_output=True, text=True)
        check("template_diff.py: 同じ版で手を加えていなければ差分なし",
              p.returncode == 0 and "今のプラグインと同じ版" in p.stdout and "### 研究側の変更" not in p.stdout,
              p.stdout[:500] + p.stderr)

        mk = os.path.join(base, "mk")
        rinit = os.path.join(mk, "plugins", "research-memory", "skills", "research-init")
        shutil.copytree(os.path.join(PLUGIN, "skills", "research-init"), rinit,
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(mk, "plugins", "research-memory", ".claude-plugin"))

        def setver(v):
            with open(os.path.join(mk, "plugins", "research-memory", ".claude-plugin", "plugin.json"), "w") as f:
                json.dump({"name": "research-memory", "version": v}, f)
            tj = os.path.join(rinit, "templates", "research-memory.json")
            with open(tj) as f:
                d = json.load(f)
            d["template_version"] = v
            with open(tj, "w") as f:
                json.dump(d, f, indent=2, ensure_ascii=False)

        setver("9.0.0")
        git(mk, "init", "-q")
        git(mk, "add", "-A")
        git(mk, "commit", "-qm", "9.0.0")
        first = subprocess.run(["git", "rev-parse", "HEAD"], cwd=mk, capture_output=True, text=True).stdout.strip()
        old = os.path.join(base, "td_old")
        shutil.copytree(os.path.join(rinit, "templates"), old)
        os.rename(os.path.join(old, "research-memory.json"), os.path.join(old, ".research-memory.json"))
        os.remove(os.path.join(old, "claude-settings.json"))
        os.makedirs(os.path.join(old, ".claude"))
        with open(os.path.join(old, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"deny": ["Bash(git clean *)", "Edit(/datasets/**)"], "ask": ["Bash(git push *)"],
                                       "allow": ["Bash(curl tok-ALLOW)", "Bash(git reset *--hard*)"]},
                       "env": {"TOKEN": "tok-ENV"}}, f)
        with open(os.path.join(old, "docs", "newrule.md"), "w", encoding="utf-8") as f:
            f.write("# 研究側の決まり\n")
        for rel, text in (("AGENTS.md", "\nLOCALRULE\n"), ("MEMORY.md", "\nSECRETCONTENT\n"),
                          (".claude/settings.local.json", '{"permissions": {"allow": ["Bash(tok-SECRET)"]}}'),
                          (".claude/worktrees/x/AGENTS.md", "WTNOTE\n"), ("docs/extra.md", "# 追加の資料\n本文\n"),
                          ("docs/datasets.md", "\n```bash\n# export TOKEN=tok-FENCE\n```\n")):
            os.makedirs(os.path.dirname(os.path.join(old, rel)), exist_ok=True)
            with open(os.path.join(old, rel), "a") as f:
                f.write(text)
        git(old, "init", "-q")
        git(old, "add", "-A")
        git(old, "commit", "-qm", "init")
        with open(os.path.join(rinit, "templates", "AGENTS.md"), "a") as f:
            f.write("\nNEWRULE\n")
        with open(os.path.join(rinit, "templates", "docs", "newrule.md"), "w", encoding="utf-8") as f:
            f.write("# 新しい決まり\n")
        setver("9.1.0")
        git(mk, "add", "-A")
        git(mk, "commit", "-qm", "9.1.0")
        out_md = os.path.join(base, "td_out", "diff.md")
        p = subprocess.run([sys.executable, os.path.join(rinit, "scripts", "template_diff.py"), "--root", old, "-o", out_md],
                           capture_output=True, text=True)
        with open(out_md, encoding="utf-8") as f:
            o = f.read()
        agents = o.split("## AGENTS.md", 1)[-1].split("\n## ", 1)[0]
        mine, _, theirs = agents.partition("### テンプレート側の変更")
        check("template_diff.py: タグが無くても、履歴から template_version の版を探して比べる",
              p.returncode == 0 and "履歴から探した" in o and "+LOCALRULE" in mine and "NEWRULE" not in mine, o[:1500])
        check("template_diff.py: テンプレート側の変更（版の間）も出す", "+NEWRULE" in theirs, agents[-800:])
        check("template_diff.py: 研究の中身・設定の値・コードブロックの # 行・worktrees/ は出さない",
              all(x not in o for x in ("SECRETCONTENT", "tok-SECRET", "WTNOTE", "tok-FENCE", "tok-ALLOW", "tok-ENV"))
              and "キー permissions" in o)
        perm_sec = o.split("## .claude/settings.json", 1)[-1].split("\n## ", 1)[0]
        check("template_diff.py: .claude/settings.json は deny・ask の規則を比べ、テンプレートと同じ allow の規則も出す",
              "+deny: Edit(/datasets/**)" in perm_sec and "-deny: Bash(git reset *--hard*)" in perm_sec
              and "allow（テンプレートの規則と同じ）: Bash(git reset *--hard*)" in perm_sec, perm_sec[:1500])
        nr = o.split("## docs/newrule.md", 1)[-1].split("\n## ", 1)[0]
        check("template_diff.py: 比べた版の後に増えたテンプレートが研究側にもとからあれば、今のテンプレートと比べる",
              "### 今のテンプレートとの違い" in nr and "+# 研究側の決まり" in nr, nr[:800])
        check("template_diff.py: テンプレートに無い docs/ のファイルを見出し付きで出す", "docs/extra.md: 追加の資料" in o)
        st = subprocess.run(["git", "status", "--porcelain"], cwd=old, capture_output=True, text=True).stdout
        check("template_diff.py: 研究リポジトリには何も書かない", st == "", st)
        git(mk, "tag", "v9.0.0", first)
        p = subprocess.run([sys.executable, os.path.join(rinit, "scripts", "template_diff.py"), "--root", old],
                           capture_output=True, text=True)
        check("template_diff.py: タグ v<版> があればそれを使う", "（タグ v9.0.0" in p.stdout, p.stdout[:600])

        # 7. 研究リポジトリでない場所では何もしない
        other = os.path.join(base, "other")
        os.makedirs(other)
        outs = [hook(s, {"cwd": other, "source": "startup", "tool_name": "Edit",
                         "tool_input": {"file_path": os.path.join(other, "MEMORY.md")}})[1].strip()
                for s in ("session_start.py", "stop_check.py", "guard_memory.py", "record_edit.py")]
        check("研究リポジトリでない場所では、どの hook も何も出さない", outs == ["", "", "", ""], str(outs))
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print(f"\n{sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
