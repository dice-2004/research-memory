---
name: branch-number
description: 複数の clone で作業しているときに、新しいブランチの通し番号を決める手順。各 clone のブランチ一覧が違うので、すべての clone と origin を見て次の番号を出す。
---

# Choosing the next branch number

Each clone only knows its own local branches, so a number taken in one clone can be invisible in another. Always use this script before proposing a new numbered branch name:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/next_number.py" --root <session root>
```

`<session root>` is the absolute path shown as "Session root" at session start (the folder the session was started in). Always pass it: after a `cd` into another clone the script cannot find the settings on its own, and it warns that it only counted one repository.

- It reads every clone in `.multi-clone.local.json`, their local branches, remote-tracking branches and tags (including `archive/` tags), and asks `origin` for its branches and tags with `git ls-remote`. Without the settings file it looks at the current repository only.
- If it warns that origin could not be reached, tell the user the number is based on local information only.
- The number pattern is `branch_number_pattern` in the settings (default: `<種別>/<NNN>_<名前>`). Follow the repository's own naming rules (CONTRIBUTING.md) for the rest of the name, and let the user confirm the name before creating the branch.
