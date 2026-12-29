---
name: measure
description: 複数の clone のどれかで速度などの計測を始める・終えるときに、計測中の clone を記録する手順。計測中は、その clone のコードの編集と、ほかの clone での重い処理を避ける。
---

# Recording a running measurement

Measurements (speed, latency, GPU throughput) are only valid if nothing else heavy runs on the same machine and the measured code does not change. The multi-clone hooks enforce this, but only for the clone recorded here.

## When the user starts a measurement (or asks you to)

1. Confirm the clone name and what is measured. Clone names are in `.multi-clone.local.json` at the session root.
2. Record it:
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/measure.py" --root <session root> start <clone> --note "<実験IDと計測内容>"
   ```
3. Tell the user, in Japanese, what is now restricted: the clone's code cannot be edited by Claude (records and results can be written there), and in other clones you will ask before running heavy commands (training, GPU trial runs, tests, benchmarks).

## While it runs

- Write the results and records into **the measured clone** (its results/ or outputs/, its logs/ if research-memory is used). Never copy them into another clone.
- Light work in other clones (reading, editing code, git status) is fine.
- If a hook asks before a heavy command, explain to the user why and let them decide.

## When it ends

When the user says the measurement is over (or you see it finished), run:
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/measure.py" --root <session root> stop
```
Do not stop the record on your own guess; ask the user if unsure. `measure.py --root <session root> status` shows the current record. `<session root>` is the absolute path shown as "Session root" at session start; always pass it. Run the script as a single command (no `&&`, `;` or pipes), so the hooks recognise it.
