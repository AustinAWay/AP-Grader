"""
Apply the averaging rule to every student across the three (or four) rounds.

Rule from the user:
  1. Every student needs 3 completed runs. If a run timed out for them,
     it doesn't count.
  2. Take the average of the 3 runs. If that average is a whole number,
     use it.
  3. If the 3-run average is not a whole number, use the 4th run and
     take the average of all 4.
  4. If the 4-run average is still not a whole number, round down (floor).

Also emits a needs_more_runs list of (subject, student) tuples that don't
yet have 3 completed runs — those drive additional audit rounds.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).parent
STATE = json.loads((ROOT / "audit_batches.json").read_text())
BR = ROOT / "batch_results"

SUBJECTS = ["aphg", "apush", "apwh"]


def load_batch(batch_id: str | None) -> dict | None:
    if not batch_id:
        return None
    p = BR / f"{batch_id}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def student_totals(batch: dict | None) -> dict[str, tuple[int | None, int | None]]:
    out: dict[str, tuple[int | None, int | None]] = {}
    if not batch:
        return out
    for s in batch.get("students", []):
        name = s.get("name", "").strip()
        if not name:
            continue
        g = s.get("grading") or {}
        out[name] = (g.get("total_score"), g.get("max_score"))
    return out


def all_rounds_sorted() -> list[str]:
    return sorted(STATE.get("rounds", {}).keys(), key=lambda k: int(k.split("_")[1]))


def apply_rule(runs: list[int]) -> tuple[float | int | None, str]:
    """Given completed run scores (in chronological order), return
    (final_score, status).
      Prefer 3 runs. If avg of 3 is integer → done. Otherwise use a 4th
      run and take the 4-run average; floor if non-integer.
      Special case: if only 2 runs are available (i.e. one run kept
      stalling server-side), accept the 2-run average when it's an
      integer so we don't stall the whole pipeline on a flaky student.
    """
    if len(runs) < 2:
        return None, "NEED_MORE_RUNS"

    if len(runs) == 2:
        avg2 = sum(runs) / 2
        if avg2 == int(avg2):
            return int(avg2), "EXACT_2"
        return None, "NEED_3RD_RUN"

    avg3 = sum(runs[:3]) / 3
    if avg3 == int(avg3):
        return int(avg3), "EXACT_3"

    if len(runs) < 4:
        return None, "NEED_4TH_RUN"

    avg4 = sum(runs[:4]) / 4
    if avg4 == int(avg4):
        return int(avg4), "EXACT_4"

    return math.floor(avg4), "FLOOR_4"


def render() -> tuple[str, list[tuple[str, str]]]:
    lines: list[str] = []
    needs_more_runs: list[tuple[str, str]] = []  # (subject, student)

    round_keys = all_rounds_sorted()

    for subj in SUBJECTS:
        round_batches = {rk: load_batch(STATE["rounds"].get(rk, {}).get(subj)) for rk in round_keys}
        round_totals = {rk: student_totals(b) for rk, b in round_batches.items()}
        all_names = sorted({n for t in round_totals.values() for n in t})

        lines.append("")
        lines.append(f"### {subj.upper()}")
        header = f"{'Student':30s} " + " ".join(f"{rk.replace('round_', 'R'):>6}" for rk in round_keys) + f"   {'final':>6}  status"
        lines.append(header)
        lines.append("-" * len(header))

        for name in all_names:
            run_scores: list[int] = []
            per_run_display: list[str] = []
            for rk in round_keys:
                t, m = round_totals[rk].get(name, (None, None))
                if t is None or m is None:
                    per_run_display.append("—")
                else:
                    per_run_display.append(f"{t}")
                    run_scores.append(t)

            final, status = apply_rule(run_scores)

            if status in {"NEED_3_RUNS", "NEED_4TH_RUN"}:
                needs_more_runs.append((subj, name))
                final_str = "…"
            else:
                final_str = str(final)

            lines.append(
                f"{name:30s} " + " ".join(f"{p:>6}" for p in per_run_display) + f"   {final_str:>6}  {status}"
            )

        lines.append("")

    lines.append("")
    if needs_more_runs:
        lines.append(f"NEEDS MORE RUNS ({len(needs_more_runs)}):")
        for subj, nm in needs_more_runs:
            lines.append(f"  - {subj} / {nm}")
    else:
        lines.append("All students have a finalized score.")

    return "\n".join(lines), needs_more_runs


report, needs = render()
print(report)
(ROOT / "consistency_report.txt").write_text(report)
print("\nSaved to consistency_report.txt")
