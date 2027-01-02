"""multi-clone プラグインの動作確認（開発用）。

使い方: python3 tests/multi_clone_test.py
一時的に clone を2つ（A・B）と origin を作り、hook と Skill のスクリプトを直接動かして結果を確かめる。
標準ライブラリだけで動く。実際の Claude Code のセッションは使わない。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "multi-clone")
SCRIPTS = os.path.join(PLUGIN, "scripts")
MEASURE = os.path.join(PLUGIN, "skills", "measure", "scripts", "measure.py")
NEXTNUM = os.path.join(PLUGIN, "skills", "branch-number", "scripts", "next_number.py")
ADDDIRS = os.path.join(PLUGIN, "skills", "clone-init", "scripts", "add_dirs.py")
# ユーザーの設定（~/.claude/settings.json）を試験に混ぜないための置き場（main で作る）
USER_CFG = {"dir": None}

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else f"\n     {detail}"))


def env_with(project_dir=None):
    e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    if USER_CFG["dir"]:
        e["CLAUDE_CONFIG_DIR"] = USER_CFG["dir"]
    if project_dir:
        e["CLAUDE_PROJECT_DIR"] = project_dir
    return e


def hook(script, payload, project_dir=None):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script)], input=json.dumps(payload),
                       capture_output=True, text=True, timeout=30, env=env_with(project_dir))
    return p.stdout + p.stderr


def run(script, *args, project_dir=None):
    p = subprocess.run([sys.executable, script, *args], capture_output=True, text=True, timeout=60,
                       env=env_with(project_dir))
    return p.stdout + p.stderr


def git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo,
                   check=True, capture_output=True)


def decision(out):
    try:
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"]
    except Exception:
        return None


def edit(path, cwd, project_dir):
    return decision(hook("guard.py", {"cwd": cwd, "tool_name": "Edit", "tool_input": {"file_path": path}},
                         project_dir))


def bash(cmd, cwd, project_dir):
    return decision(hook("guard.py", {"cwd": cwd, "tool_name": "Bash", "tool_input": {"command": cmd}},
                         project_dir))


def main():
    base = tempfile.mkdtemp(prefix="mc-test-")
    USER_CFG["dir"] = os.path.join(base, "user-claude")
    os.makedirs(USER_CFG["dir"])
    try:
        origin = os.path.join(base, "origin.git")
        seed = os.path.join(base, "seed")
        os.makedirs(seed)
        git(seed, "init", "-q", "-b", "master")
        os.makedirs(os.path.join(seed, "src"))
        with open(os.path.join(seed, "src", "a.py"), "w") as f:
            f.write("a\n")
        git(seed, "add", "-A")
        git(seed, "commit", "-qm", "init")
        git(base, "clone", "-q", "--bare", seed, origin)
        A, B = os.path.join(base, "A"), os.path.join(base, "B")
        git(base, "clone", "-q", origin, A)
        git(base, "clone", "-q", origin, B)
        git(A, "switch", "-qc", "exp/001_a")
        git(B, "switch", "-qc", "exp/003_b")

        # 1. 設定がなければ何もしない
        check("設定がなければ SessionStart は何も出さない", hook("session_start.py", {"cwd": A}, A).strip() == "")
        check("設定がなければ PreToolUse も何もしない", edit(os.path.join(A, "src", "a.py"), A, A) is None)

        # 2. 単独（research-memory なし）
        with open(os.path.join(A, ".multi-clone.local.json"), "w") as f:
            json.dump({"clones": {"A": ".", "B": "../B"}}, f)
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("SessionStart: 全部の clone とブランチを出す",
              "A: " in out and "exp/001_a" in out and "B: " in out and "exp/003_b" in out, out)
        check("SessionStart: 単独では research-memory の節を出さない", "research-memory" not in out, out)

        # 2b. サブの clone を新しいセッションに自動で加える登録（clone-init の add_dirs.py）
        check("SessionStart: 登録されていないサブの clone を知らせる",
              "Not registered for new sessions: B" in out and "A (" not in out.split("Not registered")[1][:40], out)
        settings = os.path.join(A, ".claude", "settings.local.json")
        cfgp0 = os.path.join(A, ".multi-clone.local.json")
        os.makedirs(os.path.dirname(settings))
        with open(settings, "w", encoding="utf-8") as f:
            json.dump({"permissions": {"allow": ["Bash(ls:*)"]}, "model": "x"}, f)
        out = run(ADDDIRS, "--root", A)
        check("add_dirs: 表示だけでは書かない",
              os.path.realpath(B) in out and "--apply" in out
              and "additionalDirectories" not in open(settings, encoding="utf-8").read(), out)
        out = run(ADDDIRS, "--root", A, "--apply")
        with open(settings, encoding="utf-8") as f:
            st = json.load(f)
        check("add_dirs --apply: B の絶対パスを足し、ほかのキーは残す",
              st["permissions"].get("additionalDirectories") == [os.path.realpath(B)]
              and st["permissions"]["allow"] == ["Bash(ls:*)"] and st["model"] == "x", json.dumps(st))
        excl = subprocess.run(["git", "check-ignore", "-q", ".claude/settings.local.json"], cwd=A).returncode == 0 \
            and subprocess.run(["git", "check-ignore", "-q", ".multi-clone.local.json"], cwd=A).returncode == 0
        check("add_dirs --apply: 2つのファイルを .git/info/exclude に足す", excl, out)
        out = run(ADDDIRS, "--root", A, "--apply")
        with open(settings, encoding="utf-8") as f:
            st = json.load(f)
        check("add_dirs: 2回目は何も足さない（重複しない）",
              "登録済み" in out and len(st["permissions"]["additionalDirectories"]) == 1, out)
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("SessionStart: 登録したら知らせず、加わっていなければ信頼を確かめるよう伝える",
              "Not registered" not in out and "trusted folder" in out, out)
        with open(settings, "w", encoding="utf-8") as f:
            json.dump({"permissions": {"additionalDirectories": "x"}}, f)
        out = run(ADDDIRS, "--root", A, "--apply")
        check("add_dirs: 形の違う設定ファイルは書き換えない",
              "書きません" in out and json.load(open(settings, encoding="utf-8"))["permissions"]["additionalDirectories"] == "x", out)
        with open(settings, "w", encoding="utf-8") as f:
            json.dump({"permissions": {"additionalDirectories": ["../B"]}}, f)
        out = run(ADDDIRS, "--root", A)
        check("add_dirs: 相対パスの登録は登録済みとみなさず、絶対パスを足す（基準が不明なため）",
              "+ " + os.path.realpath(B) in out, out)
        with open(cfgp0, "w") as f:
            json.dump({"clones": {"A": ".", "B": "../B", "B2": B + "/"}}, f)
        os.remove(settings)
        run(ADDDIRS, "--root", A, "--apply")
        with open(settings, encoding="utf-8") as f:
            st = json.load(f)
        check("add_dirs: 同じ clone を2つの名前で書いても1回だけ足す",
              st["permissions"]["additionalDirectories"] == [os.path.realpath(B)], json.dumps(st))
        with open(cfgp0, "w") as f:
            json.dump({"clones": {"A": ".", "B": "../B"}}, f)
        out = hook("session_start.py", {"cwd": A, "source": "clear"}, A)
        check("SessionStart: /clear の後は信頼の案内を出さない", "trusted folder" not in out, out)
        real_settings = os.path.join(base, "dotfiles-settings.json")
        with open(real_settings, "w", encoding="utf-8") as f:
            json.dump({"model": "y"}, f)
        os.chmod(real_settings, 0o640)
        os.remove(settings)
        os.symlink(real_settings, settings)
        run(ADDDIRS, "--root", A, "--apply")
        with open(real_settings, encoding="utf-8") as f:
            st = json.load(f)
        check("add_dirs: シンボリックリンクならリンク先に書き、権限を引き継ぐ",
              os.path.islink(settings) and st.get("model") == "y"
              and st["permissions"]["additionalDirectories"] == [os.path.realpath(B)]
              and (os.stat(real_settings).st_mode & 0o777) == 0o640, json.dumps(st))
        os.remove(settings)
        with open(settings, "w", encoding="utf-8") as f:
            json.dump({}, f)
        git(A, "add", "-f", ".multi-clone.local.json")
        out = run(ADDDIRS, "--root", A)
        check("add_dirs: .multi-clone.local.json がコミット対象なら知らせる", "git rm --cached .multi-clone.local.json" in out, out)
        git(A, "rm", "-q", "--cached", ".multi-clone.local.json")
        nongit = os.path.join(base, "nongit")
        os.makedirs(nongit)
        with open(os.path.join(nongit, ".multi-clone.local.json"), "w") as f:
            json.dump({"clones": {"A": ".", "B": B}}, f)
        run(ADDDIRS, "--root", nongit, "--apply")
        check("add_dirs: Git リポジトリでなければ .git を作らない",
              not os.path.exists(os.path.join(nongit, ".git"))
              and os.path.isfile(os.path.join(nongit, ".claude", "settings.local.json")))
        with open(os.path.join(USER_CFG["dir"], "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"permissions": {"additionalDirectories": [B]}}, f)
        os.remove(settings)
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("SessionStart: ユーザーの設定にあれば知らせない", "Not registered" not in out, out)
        os.remove(os.path.join(USER_CFG["dir"], "settings.json"))
        with open(settings, "w", encoding="utf-8") as f:
            json.dump({}, f)
        git(A, "add", "-f", ".claude/settings.local.json")
        out = run(ADDDIRS, "--root", A, "--apply")
        check("add_dirs: Git で管理されている settings.local.json には書かない",
              "Git で管理されている" in out and json.load(open(settings, encoding="utf-8")) == {}, out)
        git(A, "rm", "-q", "--cached", ".claude/settings.local.json")
        run(ADDDIRS, "--root", A, "--apply")

        # 2c. worktree で開いたセッション（Remote Control の --spawn worktree など）
        wt = os.path.join(base, "wt")
        git(A, "worktree", "add", "-q", "-b", "tmp/wt", wt)
        out = hook("session_start.py", {"cwd": wt, "source": "startup"}, wt)
        check("SessionStart: worktree で開いたら、multi-clone が効かないと知らせる",
              "git worktree" in out and "--spawn same-dir" in out, out)
        git(A, "worktree", "remove", "--force", wt)

        # 3. 計測中の保護
        out = run(MEASURE, "--root", B, "start", "A", project_dir=None)
        check("measure: B を --root にすると設定がないと伝える", "使えません" in out, out)
        out = run(MEASURE, "--root", A, "start", "A", "--note", "exp-001 の速度", project_dir=None)
        check("measure start: 記録できる", "計測中として記録" in out, out)
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("SessionStart: 計測中を表示する", "MEASURING" in out, out)
        check("計測中の clone のコードの編集は止める（deny）", edit(os.path.join(A, "src", "a.py"), A, A) == "deny")
        check("計測中の clone でも logs/ と results/ は書ける",
              edit(os.path.join(A, "logs", "x.md"), A, A) is None
              and edit(os.path.join(A, "results", "r.csv"), A, A) is None)
        check("計測中でない clone のコードは編集できる", edit(os.path.join(B, "src", "a.py"), B, A) is None)
        check("相対パスも cwd から判定する", edit("src/a.py", A, A) == "deny")
        check("計測中の clone を変えそうな Bash は確認（ask）", bash("rm src/a.py", A, A) == "ask")
        check("計測中の clone を名指しした Bash も確認", bash(f"cp x {A}/src/", B, A) == "ask")
        check("計測中の clone での読むだけの Bash は通す", bash("git status && ls", A, A) is None)
        check("計測中に、ほかの clone での重い処理は確認", bash("python3 train.py", B, A) == "ask")
        check("計測中に、ほかの clone での軽い処理は通す", bash("git diff", B, A) is None)
        check("measure.py 自身の実行は止めない", bash(f'python3 "{MEASURE}" --root {A} stop', A, A) is None)
        check("ほかの measure.py は素通りさせない", bash("python3 scripts/measure.py", B, A) == "ask")
        check("measure.py をつなげたコマンドは素通りさせない", bash(f"python3 {MEASURE} stop; rm src/a.py", A, A) == "ask")
        # レビューで見つかった素通り（2026-12-21）
        check("計測中の clone から cd して B で pytest も確認", bash(f"cd {B} && pytest", A, A) == "ask")
        check("計測中の clone 自身での pytest も確認", bash("pytest", A, A) == "ask")
        check("./train.sh・uv run も重い処理として確認",
              bash("./train.sh", B, A) == "ask" and bash("uv run x.py", B, A) == "ask")
        check("git -C <A> checkout も確認", bash(f"git -C {A} checkout master", B, A) == "ask")
        check("git -c k=v switch も確認", bash("git -c core.x=1 switch master", A, A) == "ask")
        check("B からの相対パスで A を消すのも確認", bash("rm ../A/src/a.py", B, A) == "ask")
        check("cd ../A && rm も確認", bash("cd ../A && rm src/a.py", B, A) == "ask")
        check("rsync・ln で A に書くのも確認",
              bash(f"rsync -a x/ {A}/src/", B, A) == "ask" and bash(f"ln -sf x {A}/src/a.py", B, A) == "ask")
        check("名前の前方一致（A と AB）を取り違えない", bash(f"rm {A}B/x", B, A) is None)
        check("2>/dev/null だけでは確認しない", bash("git log 2>/dev/null", A, A) is None)
        # Claude が B に cd した後（hook の cwd は B、CLAUDE_PROJECT_DIR は A）
        check("B に cd した後も、基準は A のまま（CLAUDE_PROJECT_DIR）",
              edit(os.path.join(A, "src", "a.py"), B, A) == "deny")
        out = run(MEASURE, "start", "B", project_dir=A)
        check("measure start: 別の clone で計測中なら断る", "先に stop" in out, out)
        out = run(MEASURE, "stop", project_dir=A)
        check("measure stop: 終了できる", "終了しました" in out and bash("python3 train.py", B, A) is None, out)

        # 4. research-memory と一緒（MEMORY.md と logs/ がある）
        for c in (A, B):
            os.makedirs(os.path.join(c, "logs"), exist_ok=True)
            with open(os.path.join(c, "MEMORY.md"), "w", encoding="utf-8") as f:
                f.write("# MEMORY\n- archive/exp/002_old は却下\n")
        sys.path.insert(0, SCRIPTS)
        from common import now_in
        today = now_in("Asia/Tokyo").strftime("%Y-%m-%d")
        with open(os.path.join(B, "logs", f"{today}.md"), "w", encoding="utf-8") as f:
            f.write("# ログ\n\n## 目次\n\n---\n\n## 12:00 B の実装\n")
        os.makedirs(os.path.join(A, "docs"), exist_ok=True)
        with open(os.path.join(A, "docs", "decisions.md"), "w", encoding="utf-8") as f:
            f.write("# 過去の設計判断\n| 案 | `archive/exp/003_moved` |\n")
        git(B, "tag", "archive/exp/002_old")
        git(B, "tag", "archive/exp/003_moved")
        git(B, "tag", "archive/exp/004_new")
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("連携: サブの当日のログの目次を出す", "## 12:00 B の実装" in out, out)
        check("連携: サブにだけある未記録の archive タグを知らせる",
              "archive/exp/004_new" in out and "archive/exp/002_old" not in out, out)
        check("連携: 主の docs/decisions.md に移した archive タグは知らせない",
              "archive/exp/003_moved" not in out, out)
        check("連携: サブの MEMORY.md の編集は承認を求める", edit(os.path.join(B, "MEMORY.md"), B, A) == "ask")
        check("連携: 主の MEMORY.md は research-memory に任せる（ここでは何もしない）",
              edit(os.path.join(A, "MEMORY.md"), A, A) is None)
        check("連携: サブの MEMORY.md を書き換える Bash も確認",
              bash("echo x >> MEMORY.md", B, A) == "ask")

        # 5. 壊れた設定
        cfgp = os.path.join(A, ".multi-clone.local.json")
        with open(cfgp) as f:
            good = f.read()
        with open(cfgp, "w") as f:
            f.write("{broken")
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("壊れた設定は SessionStart で知らせる", "protection is OFF" in out, out)
        with open(cfgp, "w") as f:
            json.dump({"clones": {"A": ".", "B": "../B"}, "heavy_commands": "python"}, f)
        out = hook("session_start.py", {"cwd": A, "source": "startup"}, A)
        check("型の違う項目は既定値を使い、知らせる", "'heavy_commands' is invalid" in out, out)
        with open(cfgp, "w") as f:
            json.dump({"clones": ["A", "B"]}, f)
        out = hook("guard.py", {"cwd": A, "tool_name": "Bash", "tool_input": {"command": "ls"}}, A)
        check("clones が配列でも hook が落ちない", "Traceback" not in out, out)
        with open(cfgp, "w") as f:
            f.write(good)

        # 6. ブランチの通し番号
        git(seed, "branch", "exp/005_remote")
        git(seed, "push", "-q", origin, "exp/005_remote")
        out = run(NEXTNUM, "--no-remote", "--root", B)
        check("branch-number: 設定のない clone からだと注意を出す", "注意" in out, out)
        out = run(NEXTNUM, "--no-remote", "--root", A)
        check("branch-number: 全部の clone とタグを見る（origin なし）", "次の番号: 005" in out, out)
        out = run(NEXTNUM, project_dir=A)
        check("branch-number: origin のブランチも見る", "次の番号: 006" in out, out)

        # 7. research-init のアップグレードが、clone-init の節の見出しで重複の提案を避ける
        with open(os.path.join(PLUGIN, "skills", "clone-init", "templates", "rules.md"), encoding="utf-8") as f:
            heading = next((l.strip() for l in f if l.startswith("## ")), "")
        init_skill = os.path.join(ROOT, "plugins", "research-memory", "skills", "research-init", "SKILL.md")
        with open(init_skill, encoding="utf-8") as f:
            init_text = f.read()
        check("research-init の Upgrade が clone-init の節の見出しを名指ししている",
              bool(heading) and f"`{heading}`" in init_text, heading)
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print(f"\n{sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
