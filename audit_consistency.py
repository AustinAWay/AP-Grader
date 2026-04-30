"""
Submits a batch to /grade_batch three times per subject and logs the resulting
batch_ids. Waits for each batch to finish by streaming the SSE response.

Usage:
    python3 audit_consistency.py [round]

Where `round` is 1, 2, or 3. We run one round at a time (3 subjects concurrent)
to keep Anthropic concurrency bounded and to make failures recoverable.

The final batch JSONs land in batch_results/<id>.json (already handled by the
server). We capture each run's batch_id in audit_batches.json.
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

BASE = "http://localhost:5000"
DL = Path("/Users/austinway/Downloads")
STATE_PATH = Path(__file__).parent / "audit_batches.json"

SUBJECT_FILES = {
    "aphg": {
        "question": [DL / "FRQ Question.pdf"],
        "rubric": [DL / "ap-human-geography-2016-released-exam-frq-scoring-guidelines.pdf"],
        "responses": [DL / "2016 HuG FRQ responses.pdf"],
    },
    "apush": {
        "question": [],
        "rubric": [DL / "ap-us-history-2018-international-practice-exam-frq-scoring-guidelines.pdf"],
        "responses": [DL / "AP US FRQ .pdf"],
    },
    "apwh": {
        "question": [],
        "rubric": [DL / "ap-world-history-2020-practice-exam-2-frq-scoring-guidelines.pdf"],
        "responses": [DL / "AP World 2020 Exam 2 FRQs.pdf"],
    },
}


def _load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"rounds": {}}


def _save_state(state: dict) -> None:
    """Merge-aware write: re-reads current file before writing so concurrent
    processes (running different subjects) don't clobber each other's entries."""
    if STATE_PATH.exists():
        try:
            current = json.loads(STATE_PATH.read_text())
        except Exception:
            current = {"rounds": {}}
    else:
        current = {"rounds": {}}
    for rk, rv in state.get("rounds", {}).items():
        cur_round = current["rounds"].setdefault(rk, {})
        for subj, bid in rv.items():
            if bid is not None or subj not in cur_round:
                cur_round[subj] = bid
    STATE_PATH.write_text(json.dumps(current, indent=2))


def run_batch(subject: str, round_idx: int) -> tuple[str, str | None]:
    """Submit a grade_batch request; stream until batch_done. Returns (subject, batch_id).

    Also saves any partial results from student_done events to
    batch_results/partial_<batch_id>.json as a safety net if the server crashes.
    """
    fp = SUBJECT_FILES[subject]
    files = []
    opened = []
    partial_students: list[dict] = []
    partial_path = None
    batch_id: str | None = None

    def flush_partial():
        if partial_path and partial_students:
            tmp = {
                "batch_id": batch_id,
                "subject": subject,
                "partial": True,
                "students": partial_students,
            }
            with open(partial_path, "w") as fh:
                json.dump(tmp, fh, indent=2)

    try:
        for p in fp["question"]:
            fh = open(p, "rb")
            opened.append(fh)
            files.append(("question_files", (p.name, fh, "application/pdf")))
        for p in fp["rubric"]:
            fh = open(p, "rb")
            opened.append(fh)
            files.append(("rubric_files", (p.name, fh, "application/pdf")))
        for p in fp["responses"]:
            fh = open(p, "rb")
            opened.append(fh)
            files.append(("responses_files", (p.name, fh, "application/pdf")))

        data = {"subject": subject}
        t0 = time.time()
        print(f"[{subject}·R{round_idx}] submitting grade_batch...", flush=True)
        try:
            with requests.post(f"{BASE}/grade_batch", data=data, files=files, stream=True, timeout=(30, 3600)) as resp:
                current_event = None
                for line in resp.iter_lines(decode_unicode=True):
                    if line is None:
                        continue
                    if line.startswith("event:"):
                        current_event = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        data_line = line.split(":", 1)[1].strip()
                        try:
                            payload = json.loads(data_line)
                        except Exception:
                            payload = {"raw": data_line}
                        if current_event == "batch_init":
                            batch_id = payload.get("batch_id")
                            partial_path = os.path.join("batch_results", f"partial_{batch_id}.json")
                            print(f"[{subject}·R{round_idx}] batch_id={batch_id}", flush=True)
                        elif current_event == "status":
                            msg = payload.get("message", "")
                            if msg:
                                print(f"[{subject}·R{round_idx}] status: {msg}", flush=True)
                        elif current_event == "student_done":
                            nm = payload.get("name")
                            g = payload.get("grading") or {}
                            total = g.get("total_score")
                            mx = g.get("max_score")
                            err = payload.get("error")
                            if err:
                                print(f"[{subject}·R{round_idx}] {nm}: ERROR {err}", flush=True)
                            else:
                                print(f"[{subject}·R{round_idx}] {nm}: {total}/{mx}", flush=True)
                            partial_students.append(payload)
                            flush_partial()
                        elif current_event == "batch_done":
                            dt = time.time() - t0
                            print(f"[{subject}·R{round_idx}] batch_done id={payload.get('batch_id')} in {dt:.0f}s", flush=True)
                            # Clean up partial file — the server saved the full one
                            try:
                                if partial_path and os.path.exists(partial_path):
                                    os.remove(partial_path)
                            except Exception:
                                pass
                            return subject, payload.get("batch_id") or batch_id
                        elif current_event == "error":
                            print(f"[{subject}·R{round_idx}] server error: {payload}", flush=True)
                            return subject, batch_id
                return subject, batch_id
        except requests.exceptions.ChunkedEncodingError as e:
            print(f"[{subject}·R{round_idx}] stream ended: {e} -- saved {len(partial_students)} partial students to {partial_path}", flush=True)
            return subject, batch_id
    finally:
        for fh in opened:
            try:
                fh.close()
            except Exception:
                pass


def main() -> int:
    """Usage:
        python3 audit_consistency.py <round> [subjects...]
        Default: run all 3 subjects sequentially.
    """
    round_idx = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    subject_list = sys.argv[2:] if len(sys.argv) > 2 else list(SUBJECT_FILES.keys())

    state = _load_state()
    key = f"round_{round_idx}"
    state["rounds"].setdefault(key, {})

    for subj in subject_list:
        try:
            _, batch_id = run_batch(subj, round_idx)
        except Exception as e:
            print(f"[{subj}·R{round_idx}] exception: {e}", flush=True)
            batch_id = None
        state["rounds"][key][subj] = batch_id
        _save_state(state)

    print("\n=== Round", round_idx, "batch ids ===")
    for subj, bid in state["rounds"][key].items():
        print(f"  {subj}: {bid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
