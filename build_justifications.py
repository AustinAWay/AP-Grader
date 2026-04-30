"""
Build a single markdown file in ~/Downloads with, for every student across
APHG / APUSH / APWH:

  - All run totals + the final locked-in score (per the averaging rule)
  - A per-part justification block pulled from the run whose total
    matches (or is closest to) the final — so the reader can see why
    every point was or was not awarded.

The per-part block includes: rubric requirement, earned/not, score,
student's quoted text, grader reasoning, precedent, College Board
justification, and remediation (if not earned).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).parent
STATE = json.loads((ROOT / "audit_batches.json").read_text())
BR = ROOT / "batch_results"
OUT = Path("/Users/austinway/Downloads/AP FRQ Justifications.md")
DL = Path("/Users/austinway/Downloads")

SUBJECTS = [
    ("aphg", "AP Human Geography", 21,
     DL / "AP Human Geography Student Matrix Report for A 2026-04-09 07_34_00-05_00.csv"),
    ("apush", "AP United States History", 22,
     DL / "AP U.S. History Student Matrix Report for A 2026-04-09 07_36_00-05_00.csv"),
    ("apwh", "AP World History: Modern", 22,
     DL / "AP World History_ Modern Student Matrix Report for A 2026-04-09 07_37_00-05_00.csv"),
]


def load_roster(csv_path: Path) -> list[str]:
    """Return list of 'LastName FirstName' names from the Student Matrix CSV.
    Treats the literal string 'null' as empty."""
    if not csv_path.exists():
        return []

    def clean(v: str | None) -> str:
        v = (v or "").strip()
        return "" if v.lower() == "null" else v

    names: set[str] = set()
    with open(csv_path, newline="") as fh:
        r = csv.DictReader(fh)
        for row in r:
            ln = clean(row.get("Student Last Name"))
            fn = clean(row.get("Student First Name"))
            pref = clean(row.get("Student Preferred Name"))
            first = pref or fn
            if ln and first:
                names.add(f"{ln} {first}")
    return sorted(names)


def _titlecase_name(w: str) -> str:
    """Capitalize a name token without breaking names like 'LiamM' or 'McDougald'."""
    if not w:
        return w
    if any(c.isupper() for c in w[1:]):
        return w  # keep mixed-case like McDougald, LiamM, etc.
    return w[:1].upper() + w[1:].lower()


def display_name(n: str) -> str:
    """Turn the internal 'LastName FirstName[ Middle]' ordering used by the
    grader into the natural 'FirstName[ Middle] LastName' order people expect
    when reading the report (e.g. 'Way Sara Beth' -> 'Sara Beth Way').
    Also tidies up lowercase first names coming from the roster CSV
    (e.g. 'Wong aidan' -> 'Aidan Wong')."""
    parts = n.strip().split()
    if len(parts) < 2:
        return n
    last, *rest = parts
    rest = [_titlecase_name(w) for w in rest]
    last = _titlecase_name(last)
    return " ".join(rest + [last])


def display_sort_key(n: str) -> tuple[str, str]:
    """Sort by first name (natural reading order) then last name."""
    parts = n.strip().split()
    if len(parts) < 2:
        return (n.lower(), "")
    last, *rest = parts
    return (" ".join(rest).lower(), last.lower())


def load_batch(batch_id: str | None) -> dict | None:
    if not batch_id:
        return None
    p = BR / f"{batch_id}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def all_rounds() -> list[str]:
    return sorted(STATE.get("rounds", {}).keys(), key=lambda k: int(k.split("_")[1]))


def apply_rule(runs: list[int]) -> tuple[int | None, str]:
    if len(runs) < 2:
        return None, "NO_DATA"
    if len(runs) == 2:
        avg2 = sum(runs) / 2
        if avg2 == int(avg2):
            return int(avg2), f"average of 2 runs = {int(avg2)}"
        return math.floor(avg2), f"average of 2 runs = {avg2}, floored to {math.floor(avg2)}"

    avg3 = sum(runs[:3]) / 3
    if avg3 == int(avg3):
        return int(avg3), f"average of first 3 runs = {int(avg3)} (whole number)"

    if len(runs) < 4:
        return math.floor(avg3), f"average of 3 runs = {avg3:.3f}, floored to {math.floor(avg3)}"

    avg4 = sum(runs[:4]) / 4
    if avg4 == int(avg4):
        return int(avg4), f"3-run avg was {avg3:.3f} (not whole); 4-run avg = {int(avg4)} (whole)"
    return math.floor(avg4), f"3-run avg {avg3:.3f} not whole; 4-run avg {avg4} not whole; floored to {math.floor(avg4)}"


def pick_canonical(student_by_round: dict[str, dict], final_score: int | None) -> tuple[str, dict] | None:
    """Return (round_key, student_dict) closest to final."""
    available = [(rk, s) for rk, s in student_by_round.items() if s]
    if not available:
        return None
    if final_score is None:
        # Pick the most recent successful run.
        available.sort(key=lambda x: int(x[0].split("_")[1]), reverse=True)
        return available[0]
    available.sort(
        key=lambda x: (
            abs((x[1].get("grading") or {}).get("total_score", 0) - final_score),
            -int(x[0].split("_")[1]),  # prefer recent as tiebreaker
        )
    )
    return available[0]


def md_escape(s) -> str:
    if s is None:
        return ""
    if isinstance(s, list):
        s = "; ".join(md_escape(x) for x in s)
    elif not isinstance(s, str):
        s = str(s)
    return s.replace("\r\n", "\n").replace("\r", "\n")


def fmt_part(p: dict) -> list[str]:
    lines: list[str] = []
    part_id = p.get("part", "?")
    earned = p.get("earned")
    score = p.get("score")
    mx = p.get("max_score", 1)
    mark = "✅ AWARDED" if earned else "❌ NOT AWARDED"
    lines.append(f"#### Part {part_id} — {mark} ({score}/{mx})")
    lines.append("")

    if tv := p.get("task_verb"):
        lines.append(f"- **Task verb:** {tv}")
    if req := p.get("rubric_requirement"):
        lines.append(f"- **Rubric requirement:** {md_escape(req)}")
    if quote := p.get("student_quote"):
        lines.append(f"- **Student wrote:** \"{md_escape(quote).strip()}\"")

    lines.append("")
    lines.append("**AI justification for this decision:**")
    lines.append("")
    if earned:
        decision = (
            f"The AI awarded {score} of {mx} point(s) because the student's response satisfies the "
            f"rubric requirement"
        )
    else:
        decision = (
            f"The AI did not award the point(s) ({score}/{mx}) because the student's response "
            f"does not satisfy the rubric requirement"
        )
    if code := p.get("rubric_code_matched"):
        decision += f" and matches rubric code **{md_escape(code)}**."
    else:
        decision += "."
    lines.append(f"> {decision}")
    lines.append("")

    if considered := p.get("rubric_codes_considered"):
        lines.append(f"- **Rubric codes considered by the AI:** {md_escape(considered)}")
    if reasoning := p.get("reasoning"):
        lines.append(f"- **AI reasoning (why points were {'given' if earned else 'withheld'}):** {md_escape(reasoning)}")
    if precedent := p.get("precedent"):
        lines.append(f"- **AI cited precedent from scored College Board samples:** {md_escape(precedent)}")
    if cb := p.get("college_board_justification"):
        lines.append(f"- **AI's College Board-style justification:** {md_escape(cb)}")
    if rem := p.get("remediation"):
        lines.append(f"- **AI remediation guidance (what would have earned the point):** {md_escape(rem)}")
    lines.append("")
    return lines


def fmt_overall_analysis(grading: dict) -> list[str]:
    lines: list[str] = []
    oa = grading.get("overall_analysis") or {}
    if not oa:
        return lines
    lines.append("**Overall evaluator analysis**")
    for label, key in [
        ("Strengths", "strengths"),
        ("Critical gaps", "critical_gaps"),
        ("Performance level", "performance_level"),
        ("Skill recommendations", "skill_recommendations"),
    ]:
        if v := oa.get(key):
            lines.append(f"- *{label}:* {md_escape(v)}")
    lines.append("")
    return lines


def build_subject_section(subj_key: str, subj_name: str, subj_max: int, roster_csv: Path) -> tuple[list[str], list[tuple[str, int]]]:
    lines: list[str] = []
    summary_rows: list[tuple[str, int]] = []

    round_keys = all_rounds()
    round_batches = {rk: load_batch(STATE["rounds"].get(rk, {}).get(subj_key)) for rk in round_keys}

    graded: set[str] = set()
    by_name: dict[str, dict[str, dict]] = {}
    for rk, batch in round_batches.items():
        if not batch:
            continue
        for s in batch.get("students", []):
            nm = s.get("name", "").strip()
            if not nm:
                continue
            graded.add(nm)
            by_name.setdefault(nm, {})[rk] = s

    roster = set(load_roster(roster_csv))
    names = sorted(graded | roster)
    absent_set = roster - graded

    lines.append("")
    lines.append(f"# {subj_name}")
    lines.append("")

    lines.append("## Subject summary")
    lines.append("")
    header_cells = ["Student"] + [rk.replace("round_", "R") for rk in round_keys] + ["Final / Max", "How"]
    lines.append("| " + " | ".join(header_cells) + " |")
    lines.append("| " + " | ".join(["---"] * len(header_cells)) + " |")

    final_by_name: dict[str, int | None] = {}
    sorted_names = sorted(names, key=display_sort_key)
    for nm in sorted_names:
        dn = display_name(nm)
        if nm in absent_set:
            per_round_scores = ["ABSENT"] * len(round_keys)
            final_by_name[nm] = 0
            summary_rows.append((nm, 0))
            lines.append("| " + " | ".join([dn] + per_round_scores + [f"0/{subj_max}", "no FRQ submitted"]) + " |")
            continue
        per_round_scores = []
        run_scores: list[int] = []
        for rk in round_keys:
            s = by_name.get(nm, {}).get(rk)
            if not s:
                per_round_scores.append("—")
                continue
            g = s.get("grading") or {}
            ts = g.get("total_score")
            if ts is None:
                per_round_scores.append("—")
            else:
                per_round_scores.append(str(ts))
                run_scores.append(ts)
        final, how = apply_rule(run_scores)
        final_by_name[nm] = final
        final_cell = f"{final}/{subj_max}" if final is not None else "—"
        summary_rows.append((nm, final if final is not None else 0))
        lines.append("| " + " | ".join([dn] + per_round_scores + [final_cell, how]) + " |")

    lines.append("")
    lines.append("## Per-student justifications")
    lines.append("")

    for nm in sorted_names:
        dn = display_name(nm)
        if nm in absent_set:
            lines.append(f"### {dn}")
            lines.append("")
            lines.append("**Status: ABSENT — no FRQ response was submitted by this student.**")
            lines.append("")
            lines.append(f"- Student appears on the {subj_name} class roster but did not submit a Free-Response question booklet for this exam, so no FRQ grading was performed.")
            lines.append(f"- Final FRQ score recorded: **0/{subj_max}** (absent).")
            lines.append("")
            lines.append("---")
            lines.append("")
            continue
        final = final_by_name[nm]
        pick = pick_canonical(by_name.get(nm, {}), final)
        if not pick:
            lines.append(f"### {dn}")
            lines.append("")
            lines.append("*No successful graded run available.*")
            lines.append("")
            continue

        chosen_rk, student = pick
        grading = student.get("grading") or {}
        total = grading.get("total_score")
        mx = grading.get("max_score", subj_max)

        lines.append(f"### {dn}")
        lines.append("")
        run_summary_bits = []
        for rk in round_keys:
            s = by_name[nm].get(rk)
            if not s:
                run_summary_bits.append(f"{rk.replace('round_', 'R')}=—")
                continue
            g = s.get("grading") or {}
            ts = g.get("total_score")
            run_summary_bits.append(f"{rk.replace('round_', 'R')}={ts if ts is not None else '—'}")
        lines.append(f"- **Per-run totals:** " + ", ".join(run_summary_bits))
        lines.append(f"- **Final locked score:** **{final}/{subj_max}** ({apply_rule([int(x.split('=')[1]) for x in run_summary_bits if x.split('=')[1].lstrip('-').isdigit()])[1]})")
        lines.append(f"- **Canonical run used for the rubric walk-through below:** `{chosen_rk.replace('round_', 'R')}` ({total}/{mx})")
        if skipped := student.get("absent_or_skipped_names"):
            lines.append(f"- **Names skipped on this paper:** " + ", ".join(skipped))
        lines.append("")

        if meta := grading.get("question_metadata"):
            topic = meta.get("topic_summary") or meta.get("topic")
            if topic:
                lines.append(f"> **Topic:** {md_escape(topic)}")
                lines.append("")

        lines.extend(fmt_overall_analysis(grading))

        parts = grading.get("parts") or []
        if not parts:
            lines.append("*No per-part data on this run.*")
            lines.append("")
            continue

        current_q = None
        for p in parts:
            pid = p.get("part", "")
            q = pid.split("_")[0] if "_" in pid else (pid[0] if pid else "")
            if q != current_q:
                current_q = q
                lines.append(f"#### Question {q}")
                lines.append("")
            lines.extend(fmt_part(p))

        lines.append("---")
        lines.append("")

    return lines, summary_rows


def main() -> int:
    out_lines: list[str] = []
    out_lines.append("# AP FRQ Grading — Exact Per-Point Justifications")
    out_lines.append("")
    out_lines.append("Generated from the multi-round consistency audit (3–5 re-runs per student).")
    out_lines.append("For each student the final score is locked per the averaging rule:")
    out_lines.append("")
    out_lines.append("1. Average of the first 3 successful runs.")
    out_lines.append("2. If that average is not a whole number, use the 4th run and take the 4-run average.")
    out_lines.append("3. If the 4-run average is still not a whole number, round down.")
    out_lines.append("4. Students who stalled on multiple runs are finalized on 2 runs if the 2-run average is already a whole number.")
    out_lines.append("")
    out_lines.append("Per-part justifications below come from the single run whose total score matches (or is closest to) the final locked score, so the point-by-point breakdown you read adds up to a number near the final.")
    out_lines.append("")

    # Top-level summary across all subjects
    out_lines.append("## Master summary — final FRQ scores")
    out_lines.append("")
    out_lines.append("*Names are shown in natural First-Last order. Every student on the class roster is listed — even students with no FRQ submission are shown here as absent (0/max).*")
    out_lines.append("")
    out_lines.append("| # | Subject | Student | Final FRQ |")
    out_lines.append("| --- | --- | --- | --- |")
    master_rows: list[tuple[str, str, str]] = []

    per_subject_markdown: list[str] = []

    for subj_key, subj_name, subj_max, roster_csv in SUBJECTS:
        section_lines, summary_rows = build_subject_section(subj_key, subj_name, subj_max, roster_csv)
        per_subject_markdown.extend(section_lines)

        roster_names = set(load_roster(roster_csv))

        for nm, _score in sorted(summary_rows, key=lambda x: display_sort_key(x[0])):
            if nm in roster_names and not any(
                STATE["rounds"].get(rk, {}).get(subj_key) for rk in all_rounds()
            ):
                master_rows.append((subj_name, nm, f"0/{subj_max} (absent)"))
                continue
            round_keys = all_rounds()
            totals: list[int] = []
            found_in_batches = False
            for rk in round_keys:
                b = load_batch(STATE["rounds"].get(rk, {}).get(subj_key))
                if not b:
                    continue
                for s in b.get("students", []):
                    if s.get("name") == nm:
                        found_in_batches = True
                        ts = (s.get("grading") or {}).get("total_score")
                        if ts is not None:
                            totals.append(ts)
                        break
            if not found_in_batches and nm in roster_names:
                master_rows.append((subj_name, nm, f"0/{subj_max} (absent)"))
                continue
            final, _ = apply_rule(totals)
            if final is None:
                master_rows.append((subj_name, nm, "—"))
            else:
                master_rows.append((subj_name, nm, f"{final}/{subj_max}"))

    # Sort master by subject (keep course order), then by student's first name
    subject_order = {s[1]: i for i, s in enumerate(SUBJECTS)}
    master_rows.sort(key=lambda r: (subject_order.get(r[0], 99), display_sort_key(r[1])))
    for idx, (subj_name, nm, cell) in enumerate(master_rows, 1):
        out_lines.append(f"| {idx} | {subj_name} | {display_name(nm)} | {cell} |")
    out_lines.append("")

    out_lines.append(f"**Total students on the combined class rosters: {len(master_rows)}.**")
    out_lines.append("")

    out_lines.append("### Complete roster by class (quick eyeball check)")
    out_lines.append("")
    by_subject: dict[str, list[str]] = {s[1]: [] for s in SUBJECTS}
    for subj_name, nm, _cell in master_rows:
        by_subject.setdefault(subj_name, []).append(display_name(nm))
    for subj_name in [s[1] for s in SUBJECTS]:
        lst = by_subject.get(subj_name, [])
        out_lines.append(f"- **{subj_name}** ({len(lst)} students): " + ", ".join(lst))
    out_lines.append("")

    out_lines.extend(per_subject_markdown)

    OUT.write_text("\n".join(out_lines))
    print(f"Wrote {OUT} ({len(out_lines)} lines, {OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
