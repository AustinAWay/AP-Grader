"""
Multi-Subject AP FRQ Batch Grader — Flask Application

Supports: APHG, APUSH, APWH, AP Euro, AP US Gov, AP Comp Gov,
          AP English Lang, AP English Lit, AP Art History

Batch grading pipeline:
  - Upload FRQ question(s), official rubric, and a single multi-student PDF.
  - Each student is detected automatically and graded in parallel.
  - Results are streamed via SSE and persisted to batch_results/.
"""

import os
import json
import base64
import re
import traceback
import time
import uuid
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from queue import Queue, Empty

import csv
import io

import fitz
import anthropic
from flask import Flask, render_template, request, jsonify, Response, stream_with_context, send_from_directory

dotenv_path = Path(__file__).resolve().parent / ".env"
if dotenv_path.exists():
    for line in dotenv_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-6")
SUBJECTS_DIR = os.path.join(BASE_DIR, "subjects")
BATCH_RESULTS_DIR = os.path.join(BASE_DIR, "batch_results")
os.makedirs(BATCH_RESULTS_DIR, exist_ok=True)
BATCH_MAX_WORKERS = int(os.environ.get("BATCH_MAX_WORKERS", "5"))

SUBJECTS = {
    "aphg": {
        "name": "AP Human Geography",
        "short": "APHG",
        "selector_prompt": (
            "Given uploaded AP Human Geography FRQ documents, identify: "
            "the AP HG unit(s) covered (1-7), key geographic concepts, "
            "and question type (no_stimulus / one_stimulus / two_stimuli). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP Human Geography",
        "reviewer_parts_label": "each part",
    },
    "apush": {
        "name": "AP United States History",
        "short": "APUSH",
        "selector_prompt": (
            "Given uploaded AP United States History FRQ documents, identify: "
            "the APUSH time period(s)/unit(s) covered (1-9), key historical concepts, "
            "and question type (saq_stimulus / saq_no_stimulus / dbq / leq). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP United States History",
        "reviewer_parts_label": "each part or rubric row",
    },
    "apwh": {
        "name": "AP World History: Modern",
        "short": "APWH",
        "selector_prompt": (
            "Given uploaded AP World History: Modern FRQ documents, identify: "
            "the APWH unit(s) covered (1-9), key historical concepts, "
            "and question type (saq_stimulus / saq_no_stimulus / dbq / leq). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP World History: Modern",
        "reviewer_parts_label": "each part or rubric row",
    },
    "ap_euro": {
        "name": "AP European History",
        "short": "AP Euro",
        "selector_prompt": (
            "Given uploaded AP European History FRQ documents, identify: "
            "the AP Euro unit(s) covered (1-9), key historical concepts, "
            "and question type (saq_stimulus / saq_no_stimulus / dbq / leq). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP European History",
        "reviewer_parts_label": "each part or rubric row",
    },
    "ap_us_gov": {
        "name": "AP U.S. Government and Politics",
        "short": "AP US Gov",
        "selector_prompt": (
            "Given uploaded AP U.S. Government and Politics FRQ documents, identify: "
            "the AP Gov unit(s) covered (1-5), key political concepts, "
            "and question type (concept_application / quantitative_analysis / scotus_comparison / argument_essay). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP U.S. Government and Politics",
        "reviewer_parts_label": "each part or rubric row",
    },
    "ap_comp_gov": {
        "name": "AP Comparative Government and Politics",
        "short": "AP Comp Gov",
        "selector_prompt": (
            "Given uploaded AP Comparative Government and Politics FRQ documents, identify: "
            "the AP Comp Gov unit(s) covered (1-5), key political concepts, "
            "and question type (conceptual_analysis / quantitative_analysis / comparative_analysis / argument_essay). "
            'Return ONLY valid JSON: {"units": [int], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP Comparative Government and Politics",
        "reviewer_parts_label": "each part or rubric row",
    },
    "ap_english_lang": {
        "name": "AP English Language and Composition",
        "short": "AP English Lang",
        "selector_prompt": (
            "Given uploaded AP English Language FRQ documents, identify ALL essay types present. "
            "The documents may contain multiple essays (Q1 synthesis, Q2 rhetorical analysis, Q3 argument). "
            "List every question type found in the upload. Also identify key rhetorical/thematic concepts. "
            'Return ONLY valid JSON: {"units": [], "concepts": [str], "question_types": [str]} '
            "where question_types is an array of ALL types found from: synthesis, rhetorical_analysis, argument."
        ),
        "reviewer_subject": "AP English Language and Composition",
        "reviewer_parts_label": "each rubric row (Thesis, Evidence & Commentary, Sophistication) for each essay",
    },
    "ap_english_lit": {
        "name": "AP English Literature and Composition",
        "short": "AP English Lit",
        "selector_prompt": (
            "Given uploaded AP English Literature FRQ documents, identify ALL essay types present. "
            "The documents may contain multiple essays (Q1 poetry analysis, Q2 prose fiction analysis, Q3 literary argument). "
            "List every question type found in the upload. Also identify key literary/thematic concepts. "
            'Return ONLY valid JSON: {"units": [], "concepts": [str], "question_types": [str]} '
            "where question_types is an array of ALL types found from: poetry_analysis, prose_analysis, literary_argument."
        ),
        "reviewer_subject": "AP English Literature and Composition",
        "reviewer_parts_label": "each rubric row (Thesis, Evidence & Commentary, Sophistication) for each essay",
    },
    "ap_art_history": {
        "name": "AP Art History",
        "short": "AP Art History",
        "selector_prompt": (
            "Given uploaded AP Art History FRQ documents, identify: "
            "the content area(s) if identifiable, key art historical concepts, "
            "and question type (comparison / visual_contextual_analysis / visual_analysis / contextual_analysis / attribution / continuity_change). "
            'Return ONLY valid JSON: {"units": [], "concepts": [str], "question_type": str}'
        ),
        "reviewer_subject": "AP Art History",
        "reviewer_parts_label": "each part or rubric row",
    },
}

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff", "tif", "svg"}
TEXT_EXTENSIONS = {"txt", "md", "csv", "tsv", "json", "xml", "html", "htm", "log", "ini", "cfg", "yaml", "yml"}
MIME_MAP = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "gif": "image/gif", "webp": "image/webp", "bmp": "image/bmp",
    "tiff": "image/tiff", "tif": "image/tiff", "svg": "image/svg+xml",
}
MAX_FILE_SIZE = 20 * 1024 * 1024

api_key = os.environ.get("ANTHROPIC_API_KEY")
if not api_key:
    raise RuntimeError(
        "ANTHROPIC_API_KEY environment variable is required. "
        "Copy .env.example to .env and add your key, then run: "
        "export ANTHROPIC_API_KEY=your-key-here"
    )
# Streaming grading calls can take 3-5 minutes. Without a timeout, a silently stalled
# HTTP stream (network blip, proxy hiccup) makes the worker thread block forever, which
# is what causes "some students never finish grading" in batch mode. A generous per-call
# timeout lets the worker fail fast, retry, or record an error instead of hanging.
ANTHROPIC_TIMEOUT_SECONDS = float(os.environ.get("ANTHROPIC_TIMEOUT_SECONDS", "900"))
# Wall-clock ceiling for a single student's full grading call in batch mode. If a worker
# exceeds this, the batch loop stops waiting on it, reports the student as stalled, and
# moves on.
BATCH_STUDENT_TIMEOUT_SECONDS = float(os.environ.get("BATCH_STUDENT_TIMEOUT_SECONDS", "1080"))
client = anthropic.Anthropic(api_key=api_key, timeout=ANTHROPIC_TIMEOUT_SECONDS)


# ---------------------------------------------------------------------------
# Subject-aware loaders
# ---------------------------------------------------------------------------

def subject_dir(slug):
    return os.path.join(SUBJECTS_DIR, slug)


def load_system_prompt(slug):
    path = os.path.join(subject_dir(slug), "system_prompt.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_sample_index(slug):
    path = os.path.join(subject_dir(slug), "sample_index.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_sample_file(slug, filename):
    path = os.path.join(subject_dir(slug), "scored_sample_responses", filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Document processing (subject-agnostic)
# ---------------------------------------------------------------------------

def extract_pdf_content(pdf_bytes, filename):
    blocks = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text").strip()
        if len(text) >= 50:
            blocks.append({"type": "text", "text": f"[{filename} page {page_num + 1}]\n{text}"})
        else:
            pix = page.get_pixmap(dpi=300)
            img_bytes = pix.tobytes("png")
            b64 = base64.b64encode(img_bytes).decode("ascii")
            blocks.append({"type": "text", "text": f"[{filename} page {page_num + 1} — scanned/handwritten]"})
            blocks.append({
                "type": "image",
                "source": {"type": "base64", "media_type": "image/png", "data": b64},
            })
    doc.close()
    return blocks


def extract_docx_content(raw, filename):
    from docx import Document as DocxDocument
    doc = DocxDocument(io.BytesIO(raw))
    parts = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            parts.append(t)

    for i, table in enumerate(doc.tables):
        rows = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            rows.append(" | ".join(cells))
        if rows:
            parts.append(f"[Table {i + 1}]")
            parts.extend(rows)

    for section in doc.sections:
        for header_part in (section.header, section.footer):
            if header_part and header_part.paragraphs:
                for para in header_part.paragraphs:
                    t = para.text.strip()
                    if t and t not in parts:
                        parts.append(t)

    text = "\n".join(parts)
    return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]


def extract_pptx_content(raw, filename):
    from pptx import Presentation
    prs = Presentation(io.BytesIO(raw))
    slides_text = []
    for i, slide in enumerate(prs.slides, 1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = para.text.strip()
                    if t:
                        parts.append(t)
        if parts:
            slides_text.append(f"[Slide {i}]\n" + "\n".join(parts))
    text = "\n\n".join(slides_text)
    return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]


def extract_xlsx_content(raw, filename):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    sheets_text = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            if any(cells):
                rows.append("\t".join(cells))
        if rows:
            sheets_text.append(f"[Sheet: {sheet_name}]\n" + "\n".join(rows))
    wb.close()
    text = "\n\n".join(sheets_text)
    return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]


def extract_rtf_content(raw, filename):
    from striprtf.striprtf import rtf_to_text
    rtf_str = raw.decode("utf-8", errors="replace")
    text = rtf_to_text(rtf_str)
    return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]


def extract_csv_content(raw, filename):
    text = raw.decode("utf-8", errors="replace")
    return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]


def process_uploaded_file(file_storage):
    filename = file_storage.filename or "unknown"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    raw = file_storage.read()

    if len(raw) > MAX_FILE_SIZE:
        raise ValueError(f"{filename} exceeds 20MB limit")

    if ext == "pdf":
        return extract_pdf_content(raw, filename)
    if ext in ("docx", "doc"):
        if ext == "doc":
            return _try_text_fallback(raw, filename, "Legacy .doc format — extracted as plain text")
        return extract_docx_content(raw, filename)
    if ext in ("pptx", "ppt"):
        if ext == "ppt":
            return _try_text_fallback(raw, filename, "Legacy .ppt format — extracted as plain text")
        return extract_pptx_content(raw, filename)
    if ext in ("xlsx", "xls"):
        if ext == "xls":
            return _try_text_fallback(raw, filename, "Legacy .xls format — extracted as plain text")
        return extract_xlsx_content(raw, filename)
    if ext == "rtf":
        return extract_rtf_content(raw, filename)
    if ext in ("csv", "tsv"):
        return extract_csv_content(raw, filename)
    if ext in IMAGE_EXTENSIONS:
        mime = MIME_MAP.get(ext, "image/png")
        b64 = base64.b64encode(raw).decode("ascii")
        return [
            {"type": "text", "text": f"[Image: {filename}]"},
            {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
        ]
    if ext in TEXT_EXTENSIONS:
        text = raw.decode("utf-8", errors="replace")
        return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]

    return _try_text_fallback(raw, filename)


def _try_text_fallback(raw, filename, note=None):
    try:
        text = raw.decode("utf-8")
        if text.strip() and len([c for c in text[:500] if c.isprintable() or c in '\n\r\t']) > len(text[:500]) * 0.8:
            prefix = f"[{note}]\n" if note else ""
            return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{prefix}{text}\n</document>"}]
    except (UnicodeDecodeError, ValueError):
        pass

    try:
        text = raw.decode("latin-1")
        if text.strip() and len([c for c in text[:500] if c.isprintable() or c in '\n\r\t']) > len(text[:500]) * 0.7:
            prefix = f"[{note}]\n" if note else "[Decoded as Latin-1]\n"
            return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{prefix}{text}\n</document>"}]
    except (UnicodeDecodeError, ValueError):
        pass

    b64 = base64.b64encode(raw).decode("ascii")
    return [
        {"type": "text", "text": f"[Binary file: {filename} — sent as image for visual inspection]"},
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
    ]


# ---------------------------------------------------------------------------
# Reference selection (subject-agnostic scoring logic)
# ---------------------------------------------------------------------------

def select_references(selector_result, sample_index):
    """Pick the best 4-6 scored sample files based on selector output.
    Handles both single question_type and multiple question_types (for English subjects)."""
    raw_units = selector_result.get("units", [])
    units = set(raw_units) if isinstance(raw_units, list) else set()
    raw_concepts = selector_result.get("concepts", [])
    if not isinstance(raw_concepts, list):
        raw_concepts = []
    concepts = set(str(c).lower() for c in raw_concepts if isinstance(c, str))

    # Support both "question_type" (single string) and "question_types" (array)
    qtypes = set()
    raw_qtype = selector_result.get("question_type", "")
    if isinstance(raw_qtype, str) and raw_qtype:
        qtypes.add(raw_qtype.lower())
    raw_qtypes = selector_result.get("question_types", [])
    if isinstance(raw_qtypes, list):
        for qt in raw_qtypes:
            if isinstance(qt, str) and qt:
                qtypes.add(qt.lower())

    scored = []
    for entry in sample_index:
        score = 0
        entry_units = set(entry.get("units") or [])
        raw_ec = entry.get("concepts") or []
        entry_concepts = set(str(c).lower() for c in raw_ec if isinstance(c, str))
        raw_et = entry.get("question_type", "")
        entry_qtype = str(raw_et).lower() if isinstance(raw_et, str) else ""

        score += len(units & entry_units) * 3
        score += len(concepts & entry_concepts) * 2
        if entry_qtype and entry_qtype in qtypes:
            score += 2

        scored.append((score, entry))

    scored.sort(key=lambda x: -x[0])

    # When multiple question types are present, ensure each type is represented
    if len(qtypes) > 1:
        selected = []
        types_covered = set()
        # First pass: pick the top-scoring entry for each question type
        for qt in qtypes:
            for score_val, entry in scored:
                raw_et = entry.get("question_type", "")
                et = str(raw_et).lower() if isinstance(raw_et, str) else ""
                if et == qt and entry not in selected:
                    selected.append(entry)
                    types_covered.add(qt)
                    break
        # Fill remaining slots with top-scoring entries
        for score_val, entry in scored:
            if len(selected) >= 6:
                break
            if entry not in selected:
                selected.append(entry)
        return selected

    # Single question type: original logic
    selected = []
    for score_val, entry in scored:
        if len(selected) >= 5:
            break
        selected.append(entry)

    if len(selected) < 4:
        for entry in sample_index:
            if entry not in selected:
                selected.append(entry)
            if len(selected) >= 4:
                break

    anchor_needed = all(
        set(e.get("units", [])) & units for e in selected
    )
    if anchor_needed and len(selected) < 6:
        for entry in sample_index:
            if not set(entry.get("units", [])) & units and entry not in selected:
                selected.append(entry)
                break

    return selected


def run_selector(content_blocks, subject_slug):
    """Call 0: fast topic identification via streaming, subject-aware."""
    subject_config = SUBJECTS[subject_slug]
    try:
        text_parts = []
        with client.messages.stream(
            model=MODEL,
            max_tokens=500,
            temperature=0,
            system=subject_config["selector_prompt"],
            messages=[{"role": "user", "content": content_blocks}],
        ) as stream:
            for event in stream:
                if event.type == "content_block_delta" and hasattr(event.delta, "text"):
                    text_parts.append(event.delta.text)
        text = "".join(text_parts).strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            result = json.loads(match.group())
            print(f"[Selector] Identified: {json.dumps(result, indent=None)}")
            return result
        else:
            print(f"[Selector] No JSON found in response: {text[:200]}")
    except Exception as e:
        print(f"[Selector] Error during classification: {e}")
        traceback.print_exc()
    return {"units": [], "concepts": [], "question_type": ""}


# ---------------------------------------------------------------------------
# Three-pass grading pipeline
# ---------------------------------------------------------------------------

_TRANSIENT_ANTHROPIC_ERRORS = tuple(
    cls for cls in (
        getattr(anthropic, "APIConnectionError", None),
        getattr(anthropic, "APITimeoutError", None),
        getattr(anthropic, "InternalServerError", None),
        getattr(anthropic, "RateLimitError", None),
    ) if cls is not None
)


def collect_stream(stream_fn, max_retries=2, label=None):
    for attempt in range(max_retries + 1):
        try:
            thinking_blocks = []
            text_parts = []
            current_thinking = []

            with stream_fn() as s:
                for event in s:
                    if event.type == "content_block_start":
                        if hasattr(event.content_block, "type"):
                            if event.content_block.type == "thinking":
                                current_thinking = []
                    elif event.type == "content_block_delta":
                        if hasattr(event.delta, "thinking"):
                            current_thinking.append(event.delta.thinking)
                        elif hasattr(event.delta, "text"):
                            text_parts.append(event.delta.text)
                    elif event.type == "content_block_stop":
                        if current_thinking:
                            thinking_blocks.append("".join(current_thinking))
                            current_thinking = []

            text_content = "".join(text_parts).strip() if text_parts else None

            parsed_json = None
            if text_content:
                match = re.search(r"\{.*\}", text_content, re.DOTALL)
                if match:
                    try:
                        parsed_json = json.loads(match.group())
                    except json.JSONDecodeError:
                        pass

            return thinking_blocks, text_content, parsed_json

        except (ConnectionError, OSError) + _TRANSIENT_ANTHROPIC_ERRORS as e:
            tag = f" ({label})" if label else ""
            if attempt < max_retries:
                wait = 5 * (attempt + 1)
                print(f"[Retry {attempt + 1}/{max_retries}]{tag} Transient error: {type(e).__name__}: {e}. Retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"[Retry exhausted]{tag} {type(e).__name__}: {e}")
                raise


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/subjects")
def list_subjects():
    """Return available subjects for the frontend dropdown."""
    result = []
    for slug, config in SUBJECTS.items():
        has_samples = os.path.isdir(os.path.join(subject_dir(slug), "scored_sample_responses"))
        has_prompt = os.path.isfile(os.path.join(subject_dir(slug), "system_prompt.txt"))
        has_index = os.path.isfile(os.path.join(subject_dir(slug), "sample_index.json"))
        if has_samples and has_prompt and has_index:
            result.append({"slug": slug, "name": config["name"], "short": config["short"]})
    return jsonify(result)


def sse_event(event_type, data):
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


# ---------------------------------------------------------------------------
# Batch grading: split a multi-student responses PDF and grade each in parallel
# ---------------------------------------------------------------------------

# Lines that are short and contain only letters / spaces / hyphens / apostrophes
# are treated as student name lines (e.g. "Barba Sydney", "Moore LiamM").
_NAME_LINE_RE = re.compile(r"^[A-Za-z][A-Za-z\s\-']{1,48}[A-Za-z]$")
# A "Question N null" delimiter precedes each student's responses in the export.
_QUESTION_BLOCK_RE = re.compile(r"\bQuestion\s+(\d+)\s+null\b", re.IGNORECASE)


def _strip_pdf_chrome(text):
    text = re.sub(r"--\s*\d+\s+of\s+\d+\s*--", "", text)
    text = re.sub(r"Page\s+\d+\s+of\s+\d+", "", text, flags=re.IGNORECASE)
    return text


def _extract_pdf_text_only(pdf_bytes):
    parts = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    for page_num in range(len(doc)):
        parts.append(doc[page_num].get_text("text"))
    doc.close()
    return "\n".join(parts)


def parse_responses_pdf_text(text):
    """Split a multi-student responses export into individual student records.

    The export lists 1+ student names on lines that immediately precede a
    'Question 1 null' marker. When more than one name is listed, the LAST name
    in the cluster is the student who actually wrote the response (per user
    instruction: "the correct student is the lowest one"). Earlier names
    represent absent students with no response.
    """
    cleaned = _strip_pdf_chrome(text)

    q1_positions = [m.start() for m in re.finditer(r"\bQuestion\s+1\s+null\b", cleaned, re.IGNORECASE)]
    if not q1_positions:
        return []

    students = []
    for idx, q1_pos in enumerate(q1_positions):
        prev_end = q1_positions[idx - 1] if idx > 0 else 0
        prev_chunk = cleaned[prev_end:q1_pos]

        prev_lines = [ln.strip() for ln in prev_chunk.splitlines()]
        candidate_names = []
        for line in reversed(prev_lines):
            if not line:
                if candidate_names:
                    break
                continue
            if _NAME_LINE_RE.match(line):
                candidate_names.insert(0, line)
            else:
                break

        if candidate_names:
            student_name = candidate_names[-1]
            absent_names = candidate_names[:-1]
        else:
            student_name = f"Unknown Student {idx + 1}"
            absent_names = []

        if idx + 1 < len(q1_positions):
            next_q1 = q1_positions[idx + 1]
            chunk_after = cleaned[q1_pos:next_q1]
            chunk_lines = chunk_after.splitlines()
            while chunk_lines:
                tail = chunk_lines[-1].strip()
                if not tail:
                    chunk_lines.pop()
                elif _NAME_LINE_RE.match(tail):
                    chunk_lines.pop()
                else:
                    break
            response_text = "\n".join(chunk_lines).strip()
        else:
            response_text = cleaned[q1_pos:].strip()

        students.append({
            "name": student_name,
            "absent_or_skipped_names": absent_names,
            "response": response_text,
        })

    return students


def parse_rubric_structure(common_blocks, system_blocks, subject_slug):
    """One-time pass per batch: read the uploaded rubric and extract its canonical
    scoring structure so every per-student grader in the batch uses the same shape.

    Returns a dict like:
        {
            "questions": [
                {"id": "1", "type": "saq",
                 "items": [{"id": "A", "max_score": 1}, {"id": "B", "max_score": 1}, ...]},
                {"id": "5", "type": "dbq",
                 "items": [{"id": "thesis_claim", "max_score": 1}, ...]}
            ],
            "total_max": 22,
            "flat_items": [{"part": "1A", "max_score": 1}, ...]
        }

    Returns None if parsing fails — callers should fall back to the prior behavior.
    """
    subject_config = SUBJECTS[subject_slug]
    subject_name = subject_config["reviewer_subject"]

    instruction = (
        f"You are analyzing the uploaded {subject_name} scoring rubric/guidelines to extract its "
        "canonical structure. Do NOT grade any student response. Read ONLY the rubric/scoring "
        "guidelines document(s) and list EVERY scorable question, every part/row within each "
        "question, and the maximum point value of each. ALSO identify any question-choice groups "
        "where the student picks a subset of the listed questions.\n\n"
        "Return ONLY valid JSON with this exact schema:\n"
        "{\n"
        '  "questions": [\n'
        "    {\n"
        '      "id": "question identifier as written on the rubric (e.g., \\"1\\", \\"2\\", \\"Q3\\")",\n'
        '      "type": "saq" | "dbq" | "leq" | "other",\n'
        '      "required": boolean (true if every student must answer this question; false if it belongs to a choice group),\n'
        '      "choice_group": string or null (the id of the choice_group this question belongs to, or null if required),\n'
        '      "items": [\n'
        "        {\n"
        '          "id": "part/row label as it appears on the rubric (e.g., \\"A\\", \\"B\\", \\"C\\" for SAQ; \\"thesis_claim\\", \\"contextualization\\", \\"evidence_from_documents\\", \\"evidence_beyond_documents\\", \\"sourcing\\", \\"complexity\\" for DBQ; \\"thesis_claim\\", \\"contextualization\\", \\"evidence\\", \\"analysis_and_reasoning\\" for LEQ)",\n'
        '          "label": "short human label for this item",\n'
        '          "max_score": integer\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ],\n"
        '  "choice_groups": [\n'
        "    {\n"
        '      "id": "short identifier for the group (e.g., \\"saq_choice\\", \\"leq_choice\\")",\n'
        '      "description": "what the rubric says about the choice (e.g., \\"answer EITHER Q3 OR Q4\\")",\n'
        '      "pick_count": integer (how many questions the student picks from this group),\n'
        '      "question_ids": ["list", "of", "question", "ids", "in", "this", "group"]\n'
        "    }\n"
        "  ],\n"
        '  "total_max": integer (the MAX POINTS a single student can earn = sum of items in required questions + for each choice_group, pick_count × typical max of one option in that group)\n'
        "}\n\n"
        "Critical rules:\n"
        "- Include EVERY question present in the rubric, even optional ones.\n"
        "- For SAQs, items are typically parts A, B, C each worth 1 point (total 3).\n"
        "- For DBQs, items are the 6 rows (thesis_claim=1, contextualization=1, "
        "evidence_from_documents=2, evidence_beyond_documents=1, sourcing=1, complexity=1) totaling 7.\n"
        "- For LEQs, items are the 4 rows (thesis_claim=1, contextualization=1, evidence=2, "
        "analysis_and_reasoning=2) totaling 6.\n"
        "- APWH/APUSH/Euro convention the rubric almost certainly follows unless it explicitly "
        "states otherwise: SAQ 1 and SAQ 2 are REQUIRED, SAQ 3 and SAQ 4 form a choice group "
        "(student picks 1 of 2). The DBQ (typically Q5) is REQUIRED. The LEQs (typically Q6, Q7, "
        "Q8) form a choice group where the student picks 1 of 3. Apply that convention by default "
        "unless the rubric contradicts it.\n"
        "- APHG/AP Gov/AP Comp Gov FRQ exams: every question in the rubric is typically REQUIRED "
        "(no choice groups). If the rubric has three questions each worth 7 points, they are all "
        "required and choice_groups should be an empty array.\n"
        "- total_max MUST reflect the MAX A SINGLE STUDENT CAN EARN, accounting for choice groups. "
        "E.g., a standard APWH exam = 3 (Q1) + 3 (Q2) + 3 (choose 1 of Q3/Q4) + 7 (DBQ) + 6 "
        "(choose 1 of 3 LEQs) = 22. NOT 3+3+3+3+7+6+6+6 = 37.\n"
        "- If there are no choice groups, choice_groups must be an empty array []."
    )

    user_content = list(common_blocks)
    user_content.append({"type": "text", "text": instruction})

    def make_stream():
        return client.messages.stream(
            model=MODEL,
            max_tokens=4000,
            temperature=0,
            system=system_blocks,
            messages=[{"role": "user", "content": user_content}],
        )

    try:
        _thinking, _text, parsed = collect_stream(make_stream)
    except Exception as e:
        print(f"[Rubric structure] extraction failed: {e}")
        return None

    if not parsed or not isinstance(parsed.get("questions"), list):
        return None

    if not isinstance(parsed.get("choice_groups"), list):
        parsed["choice_groups"] = []

    # Build a flat list of expected (part_label, max_score) entries using the same
    # prefixing convention the per-student grader uses (e.g. "1A", "5_thesis_claim").
    # Also compute per-question totals so we can calculate the effective max a single
    # student can earn given the choice groups.
    flat = []
    question_totals = {}
    for q in parsed.get("questions", []):
        qid = str(q.get("id", "")).strip()
        qtype = str(q.get("type", "")).lower()
        q_total = 0
        for item in q.get("items", []) or []:
            iid = str(item.get("id", "")).strip()
            try:
                mx = int(item.get("max_score", 0))
            except (TypeError, ValueError):
                mx = 0
            if not qid or not iid or mx <= 0:
                continue
            if qtype in ("dbq", "leq") or "_" in iid or len(iid) > 2:
                part_label = f"{qid}_{iid}"
            else:
                part_label = f"{qid}{iid.upper()}"
            flat.append({
                "part": part_label,
                "max_score": mx,
                "question_id": qid,
                "question_type": qtype,
            })
            q_total += mx
        question_totals[qid] = q_total

    # Effective-max computation:
    #   Required questions contribute their full q_total.
    #   Each choice group contributes pick_count * (typical max of one option in the group).
    qids_in_groups = set()
    effective_max = 0
    for group in parsed.get("choice_groups", []) or []:
        group_qids = [str(qid) for qid in (group.get("question_ids") or [])]
        qids_in_groups.update(group_qids)
        try:
            pick_count = int(group.get("pick_count") or 1)
        except (TypeError, ValueError):
            pick_count = 1
        option_totals = [question_totals.get(qid, 0) for qid in group_qids if qid in question_totals]
        if not option_totals:
            continue
        # AP choice groups have equal-max options; pick the max option as the effective one.
        per_option = max(option_totals)
        effective_max += per_option * max(1, pick_count)

    for qid, total in question_totals.items():
        if qid not in qids_in_groups:
            effective_max += total

    declared_total = parsed.get("total_max")
    if isinstance(declared_total, int) and declared_total > 0 and effective_max > 0 \
            and declared_total == effective_max:
        pass  # declared matches computed; keep it
    elif effective_max > 0:
        parsed["total_max"] = effective_max
    elif isinstance(declared_total, int) and declared_total > 0:
        pass  # keep the model's declared value
    else:
        parsed["total_max"] = sum(it["max_score"] for it in flat)

    parsed["flat_items"] = flat
    parsed["question_totals"] = question_totals
    return parsed


def _format_rubric_structure_for_grader(rubric_structure):
    """Render the rubric structure as a deterministic contract the grader must obey.

    For AP exams with choice groups (e.g. APWH where the student picks 1 of Q3/Q4 and 1 of
    Q6/Q7/Q8), the grader is told to emit parts ONLY for the question(s) the student actually
    attempted within each group, so the denominator reflects the real max a student can earn.
    """
    if not rubric_structure or not rubric_structure.get("flat_items"):
        return None

    choice_groups = rubric_structure.get("choice_groups") or []
    qids_in_groups = set()
    group_lookup = {}  # qid -> group dict
    for g in choice_groups:
        for qid in g.get("question_ids") or []:
            qids_in_groups.add(str(qid))
            group_lookup[str(qid)] = g

    # Bucket the flat items by question so we can present them grouped.
    items_by_qid = {}
    for it in rubric_structure["flat_items"]:
        items_by_qid.setdefault(it["question_id"], []).append(it)

    lines = [
        "CANONICAL RUBRIC STRUCTURE (extracted from the uploaded rubric; this is the shared "
        "contract every student in this batch is graded against):",
        "",
    ]

    required_qids = []
    for q in rubric_structure.get("questions", []):
        qid = str(q.get("id", "")).strip()
        if qid and qid not in qids_in_groups:
            required_qids.append(qid)

    if required_qids:
        lines.append("REQUIRED QUESTIONS — every student is graded on EVERY part below. If the "
                     "student did not attempt a required question, still emit every part for it "
                     "with score=0 and a short `reasoning` noting the student did not answer.")
        for q in rubric_structure.get("questions", []):
            qid = str(q.get("id", "")).strip()
            if qid in qids_in_groups:
                continue
            qtype = str(q.get("type", "")).lower() or "other"
            lines.append(f"  Question {qid} ({qtype}):")
            for it in items_by_qid.get(qid, []):
                lines.append(f"    - part: \"{it['part']}\"  max_score: {it['max_score']}")
        lines.append("")

    if choice_groups:
        lines.append("CHOICE GROUPS — the student picks a subset of the listed questions. Only "
                     "emit parts for the question(s) the student actually attempted within each "
                     "group. Do NOT emit parts for unattempted options in a choice group; they do "
                     "NOT count toward the student's max or score.")
        for g in choice_groups:
            gid = g.get("id", "?")
            desc = g.get("description", "")
            pick_count = g.get("pick_count", 1)
            qids = [str(x) for x in (g.get("question_ids") or [])]
            lines.append(f"  Choice group \"{gid}\": pick {pick_count} of {qids}. {desc}")
            for qid in qids:
                q_meta = next((qq for qq in rubric_structure.get("questions", [])
                               if str(qq.get("id", "")) == qid), {})
                qtype = str(q_meta.get("type", "")).lower() or "other"
                lines.append(f"    Option — Question {qid} ({qtype}):")
                for it in items_by_qid.get(qid, []):
                    lines.append(f"      - part: \"{it['part']}\"  max_score: {it['max_score']}")
        lines.append("")
        lines.append(
            "Detection rule: a student is considered to have 'attempted' a choice-group option if "
            "they wrote substantive content addressing that question. A heading alone or an empty "
            "/ near-empty paragraph does not count as an attempt. If the student wrote for more "
            "options than the group's pick_count, grade only the FIRST attempted option(s) up to "
            "pick_count, following standard AP exam convention."
        )
        lines.append("")

    lines.append(
        f"EFFECTIVE MAX for a single student: {rubric_structure.get('total_max')} points. This is "
        "already the real maximum — required items plus one option per choice group. Set "
        "`max_score` in your output to EXACTLY this number. Set `total_score` to the sum of "
        "earned points across the parts you emit."
    )
    return "\n".join(lines)


def run_grader_pass_batch(content_blocks, system_blocks, batch_instruction_extra,
                           rubric_structure=None, label=None):
    """Single-pass grader for batch mode that grades all questions in one call.

    When `rubric_structure` is provided (from `parse_rubric_structure`), the grader is
    given the canonical list of parts and max_scores so every student in the batch is
    scored against an identical rubric shape. Otherwise the grader falls back to
    deriving the structure from the rubric text on its own.
    """
    user_content = list(content_blocks)

    structure_block = _format_rubric_structure_for_grader(rubric_structure)

    if structure_block:
        instruction = (
            "Grade the student response against the rubric. The rubric covers MULTIPLE questions "
            "and its exact scoring structure has already been extracted for you below. Return a "
            "single JSON object using the standard schema, where the `parts` array contains one "
            "entry for every rubric item listed below — same order, same `part` string, same "
            "`max_score`. Set `total_score` to the SUM of points earned across those parts. Set "
            "`max_score` to the declared rubric total shown below.\n\n"
            f"{structure_block}"
        )
    else:
        # Generic fallback: describe the common AP rubric shapes without hardcoding any one subject.
        instruction = (
            "Grade the student response against the rubric. The rubric may cover MULTIPLE "
            "questions (e.g., Q1, Q2, Q3, and possibly a DBQ and/or LEQ). Grade EVERY part across "
            "ALL questions present in the rubric — do not skip any question the rubric defines, "
            "even if the student did not attempt it (use score=0 for unattempted parts).\n\n"
            "Return a single JSON object using the standard schema, where the `parts` array "
            "contains every part from every question. Prefix each part label with the question "
            "number so they are distinct. Conventions:\n"
            "  - SAQ parts: \"1A\", \"1B\", \"1C\", \"2A\", \"2B\", \"2C\", etc. "
            "(each typically worth 1 point)\n"
            "  - DBQ rows: \"<qnum>_thesis_claim\", \"<qnum>_contextualization\", "
            "\"<qnum>_evidence_from_documents\" (max_score=2), "
            "\"<qnum>_evidence_beyond_documents\", \"<qnum>_sourcing\", \"<qnum>_complexity\" "
            "(DBQ totals 7 points)\n"
            "  - LEQ rows: \"<qnum>_thesis_claim\", \"<qnum>_contextualization\", "
            "\"<qnum>_evidence\" (max_score=2), \"<qnum>_analysis_and_reasoning\" (max_score=2) "
            "(LEQ totals 6 points)\n"
            "  - AP Human Geography FRQs: three questions each worth 7 points with parts A–G "
            "(or A, B, C, D, E, F, G); total = 21.\n\n"
            "Set `max_score` to the SUM of max_score across every part you emit. Set `total_score` "
            "to the sum of points earned. The sum of parts MUST equal the totals you report."
        )

    if batch_instruction_extra:
        instruction += "\n\n" + batch_instruction_extra
    user_content.append({"type": "text", "text": instruction})

    def make_stream():
        return client.messages.stream(
            model=MODEL,
            max_tokens=24000,
            temperature=0,
            system=system_blocks,
            messages=[{"role": "user", "content": user_content}],
        )

    return collect_stream(make_stream, label=label)


def _reconcile_totals(parsed, rubric_structure):
    """Server-side reconciliation so the totals the UI shows are always self-consistent.

    Behavior:
    - If the rubric has choice groups and the grader emitted parts for more options than the
      group's pick_count (e.g. parts for both Q3 AND Q4 when the student only picks one),
      keep the option(s) with the highest total earned score and drop the rest — this mirrors
      standard AP "grade the first/best attempted option" convention.
    - `total_score` is overridden to the sum of part scores that survive.
    - `max_score` is overridden to the canonical rubric total when available; otherwise to
      the sum of the surviving parts' max_scores.
    """
    if not isinstance(parsed, dict):
        return parsed

    parts = parsed.get("parts") if isinstance(parsed.get("parts"), list) else []
    if not parts:
        return parsed

    # Build a qid -> which-choice-group map so we can enforce choice-group pick counts.
    qid_to_group = {}
    group_pick = {}
    if rubric_structure:
        for g in rubric_structure.get("choice_groups") or []:
            gid = g.get("id") or ""
            try:
                pick_count = int(g.get("pick_count") or 1)
            except (TypeError, ValueError):
                pick_count = 1
            group_pick[gid] = max(1, pick_count)
            for qid in g.get("question_ids") or []:
                qid_to_group[str(qid)] = gid

    def extract_qid(part_label):
        """Infer the source question id from a part label like '1A' or '5_thesis_claim'."""
        if not isinstance(part_label, str) or not part_label:
            return None
        if "_" in part_label:
            head = part_label.split("_", 1)[0]
            return head if head else None
        # Leading digits = qid (e.g. '1A', '12b').
        m = re.match(r"^(\d+)", part_label)
        return m.group(1) if m else None

    # Group emitted parts by choice-group id, then by qid within that group.
    parts_by_group = {}  # gid -> {qid -> [part dicts]}
    ungrouped = []
    for p in parts:
        if not isinstance(p, dict):
            continue
        qid = extract_qid(p.get("part"))
        gid = qid_to_group.get(qid) if qid else None
        if gid is None:
            ungrouped.append(p)
            continue
        parts_by_group.setdefault(gid, {}).setdefault(qid, []).append(p)

    surviving_parts = list(ungrouped)
    for gid, by_qid in parts_by_group.items():
        pick_count = group_pick.get(gid, 1)

        def qid_score(qid_parts):
            s = 0
            for pp in qid_parts:
                try:
                    s += int(pp.get("score") or 0)
                except (TypeError, ValueError):
                    pass
            return s

        ranked = sorted(by_qid.items(), key=lambda kv: qid_score(kv[1]), reverse=True)
        for qid, qid_parts in ranked[:pick_count]:
            surviving_parts.extend(qid_parts)

    # Preserve original order among survivors.
    survivor_ids = {id(p) for p in surviving_parts}
    ordered = [p for p in parts if id(p) in survivor_ids]
    parsed["parts"] = ordered

    summed_score = 0
    summed_max = 0
    for p in ordered:
        try:
            summed_score += int(p.get("score") or 0)
        except (TypeError, ValueError):
            pass
        try:
            summed_max += int(p.get("max_score") or 0)
        except (TypeError, ValueError):
            pass

    parsed["total_score"] = summed_score
    if rubric_structure and isinstance(rubric_structure.get("total_max"), int) \
            and rubric_structure["total_max"] > 0:
        parsed["max_score"] = rubric_structure["total_max"]
    elif summed_max > 0:
        parsed["max_score"] = summed_max

    return parsed


def grade_one_student_batch(student, common_blocks, system_blocks, rubric_structure=None,
                              batch_id=None):
    """Grade a single student's complete response (all questions) in one pass.

    Returns a dict shaped as: {name, response_preview, grading, raw_text, error, elapsed_seconds}.
    """
    t0 = time.time()
    name = student["name"]
    log_tag = f"[Batch {batch_id or '?'}] Student '{name}'"
    print(f"{log_tag}: grading started")
    try:
        student_blocks = list(common_blocks) + [{
            "type": "text",
            "text": (
                f"<student_response student=\"{name}\">\n"
                f"{student['response']}\n"
                f"</student_response>"
            ),
        }]
        extra = (
            f"You are grading the response by student: {name}. "
            f"Use this name in your output for clarity if you reference the student."
        )
        thinking, raw_text, parsed = run_grader_pass_batch(
            student_blocks, system_blocks, extra,
            rubric_structure=rubric_structure, label=name,
        )
        parsed = _reconcile_totals(parsed, rubric_structure)
        elapsed = round(time.time() - t0, 1)
        print(f"{log_tag}: grading done in {elapsed}s (parts={len((parsed or {}).get('parts') or [])})")
        return {
            "name": name,
            "absent_or_skipped_names": student.get("absent_or_skipped_names", []),
            "response_preview": student["response"][:400],
            "response_full": student["response"],
            "grading": parsed,
            "raw_text": raw_text if not parsed else None,
            "thinking": thinking,
            "elapsed_seconds": elapsed,
            "error": None,
        }
    except Exception as e:
        print(f"{log_tag}: FAILED after {round(time.time()-t0,1)}s — {type(e).__name__}: {e}")
        traceback.print_exc()
        return {
            "name": student["name"],
            "absent_or_skipped_names": student.get("absent_or_skipped_names", []),
            "response_preview": student["response"][:400] if student.get("response") else "",
            "response_full": student.get("response", ""),
            "grading": None,
            "raw_text": None,
            "thinking": [],
            "elapsed_seconds": round(time.time() - t0, 1),
            "error": str(e),
        }


@app.route("/grade_batch", methods=["POST"])
def grade_batch():
    subject_slug = request.form.get("subject", "aphg")
    if subject_slug not in SUBJECTS:
        return jsonify({"error": f"Unknown subject: {subject_slug}"}), 400

    question_files = request.files.getlist("question_files")
    rubric_files = request.files.getlist("rubric_files")
    responses_files = request.files.getlist("responses_files")

    if not responses_files or all(f.filename == "" for f in responses_files):
        return jsonify({"error": "Responses file is required"}), 400
    if not rubric_files or all(f.filename == "" for f in rubric_files):
        return jsonify({"error": "Rubric / scoring guidelines file is required"}), 400

    # Build common content (question + rubric — applied to every student).
    common_blocks = []
    try:
        for f in question_files:
            if f.filename == "":
                continue
            common_blocks.extend(process_uploaded_file(f))
        for f in rubric_files:
            if f.filename == "":
                continue
            common_blocks.extend(process_uploaded_file(f))
    except Exception as e:
        return jsonify({"error": f"Question/rubric file processing error: {e}"}), 400

    # Parse student responses out of the (single or multiple) responses PDF(s).
    students = []
    try:
        for f in responses_files:
            if f.filename == "":
                continue
            raw = f.read()
            ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
            if ext == "pdf":
                text = _extract_pdf_text_only(raw)
            else:
                text = raw.decode("utf-8", errors="replace")
            students.extend(parse_responses_pdf_text(text))
    except Exception as e:
        return jsonify({"error": f"Responses parsing error: {e}"}), 400

    if not students:
        return jsonify({"error": "Could not detect any student responses in the uploaded file"}), 400

    subject_name = SUBJECTS[subject_slug]["name"]
    max_workers = max(1, min(BATCH_MAX_WORKERS, len(students)))
    batch_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]

    def generate():
        try:
            yield sse_event("batch_init", {
                "batch_id": batch_id,
                "subject": subject_slug,
                "subject_name": subject_name,
                "students": [{"name": s["name"], "absent_or_skipped_names": s["absent_or_skipped_names"]} for s in students],
                "concurrency": max_workers,
            })

            yield sse_event("status", {"message": f"Loading {subject_name} rubric and reference samples..."})
            system_prompt = load_system_prompt(subject_slug)
            sample_index = load_sample_index(subject_slug)

            yield sse_event("status", {"message": "Selecting reference samples for batch (one selector pass)..."})
            selector_result = run_selector(common_blocks, subject_slug)
            refs = select_references(selector_result, sample_index)
            ref_filenames = [entry["filename"] for entry in refs]
            ref_texts = []
            for entry in refs:
                ref_texts.append(
                    f"--- Reference: {entry['filename']} ---\n"
                    f"{load_sample_file(subject_slug, entry['filename'])}"
                )
            reference_text = "\n\n".join(ref_texts)

            system_blocks = [
                {"type": "text", "text": system_prompt},
                {"type": "text", "text": f"<scored_sample_references>\n{reference_text}\n</scored_sample_references>"},
            ]

            yield sse_event("status", {
                "message": f"Selected {len(refs)} reference samples.",
                "references": ref_filenames,
            })

            yield sse_event("status", {"message": "Extracting canonical rubric structure (one-time pass)..."})
            rubric_structure = parse_rubric_structure(common_blocks, system_blocks, subject_slug)
            if rubric_structure:
                yield sse_event("status", {
                    "message": (
                        f"Rubric structure locked: {len(rubric_structure.get('questions', []))} "
                        f"question(s), total max = {rubric_structure.get('total_max')} points."
                    ),
                    "rubric_structure": rubric_structure,
                })
            else:
                yield sse_event("status", {
                    "message": (
                        "Rubric structure extraction failed — falling back to per-student "
                        "inference (may produce inconsistent totals across students)."
                    ),
                })

            yield sse_event("status", {
                "message": f"Spawning {max_workers} parallel graders for {len(students)} students.",
            })

            event_queue = Queue()

            def worker(student):
                event_queue.put(("student_start", {"name": student["name"]}))
                result = grade_one_student_batch(
                    student, common_blocks, system_blocks,
                    rubric_structure=rubric_structure, batch_id=batch_id,
                )
                event_queue.put(("student_done", result))
                return result

            executor = ThreadPoolExecutor(max_workers=max_workers)
            futures = [executor.submit(worker, s) for s in students]

            results = []
            done_count = 0
            in_flight = {}   # name -> start_time (wall clock)
            done_names = set()

            while done_count < len(students):
                try:
                    event_type, payload = event_queue.get(timeout=1.0)
                except Empty:
                    # Watchdog: any worker that has been running past the per-student
                    # ceiling is treated as stalled. Without this, a hung HTTP stream
                    # would silently pin a student in "in progress" forever.
                    now = time.time()
                    stalled = [
                        name for name, start in list(in_flight.items())
                        if name not in done_names
                        and (now - start) > BATCH_STUDENT_TIMEOUT_SECONDS
                    ]
                    for name in stalled:
                        elapsed = round(now - in_flight[name], 1)
                        synthetic = {
                            "name": name,
                            "absent_or_skipped_names": [],
                            "response_preview": "",
                            "response_full": "",
                            "grading": None,
                            "raw_text": None,
                            "thinking": [],
                            "elapsed_seconds": elapsed,
                            "error": (
                                f"Stalled after {int(BATCH_STUDENT_TIMEOUT_SECONDS)}s. "
                                "Worker did not return — this usually means the Claude API "
                                "stream stalled mid-response. Re-run this batch or grade this "
                                "student individually."
                            ),
                        }
                        print(f"[Batch {batch_id}] Student '{name}': STALLED after {elapsed}s — marking as error and moving on")
                        done_names.add(name)
                        results.append(synthetic)
                        done_count += 1
                        yield sse_event("student_done", synthetic)

                    yield sse_event("heartbeat", {
                        "done": done_count,
                        "total": len(students),
                        "in_flight": [
                            {"name": n, "elapsed_seconds": round(now - t, 1)}
                            for n, t in in_flight.items()
                            if n not in done_names
                        ],
                    })
                    continue

                if event_type == "student_start":
                    in_flight[payload["name"]] = time.time()
                elif event_type == "student_done":
                    name = payload.get("name")
                    if name in done_names:
                        # Worker finally reported in after we'd already declared it stalled.
                        # Drop the duplicate so the UI doesn't render two cards for the same student.
                        print(f"[Batch {batch_id}] Student '{name}': late completion after stall; ignoring duplicate result")
                        continue
                    done_names.add(name)
                    results.append(payload)
                    done_count += 1

                yield sse_event(event_type, payload)

            executor.shutdown(wait=False)

            results.sort(key=lambda r: r["name"].lower())
            saved_payload = {
                "batch_id": batch_id,
                "subject": subject_slug,
                "subject_name": subject_name,
                "model": MODEL,
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "references_used": ref_filenames,
                "selector_result": selector_result,
                "rubric_structure": rubric_structure,
                "students": results,
            }
            save_path = os.path.join(BATCH_RESULTS_DIR, f"{batch_id}.json")
            with open(save_path, "w", encoding="utf-8") as fh:
                json.dump(saved_payload, fh, indent=2)

            yield sse_event("batch_done", {
                "batch_id": batch_id,
                "saved_to": os.path.relpath(save_path, BASE_DIR),
                "total_students": len(results),
                "total_errors": sum(1 for r in results if r.get("error")),
            })
        except anthropic.APIError as e:
            yield sse_event("error", {"message": f"Claude API error: {e}"})
        except Exception as e:
            traceback.print_exc()
            yield sse_event("error", {"message": f"Server error: {e}"})

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/batch_results", methods=["GET"])
def list_batch_results():
    items = []
    for fname in sorted(os.listdir(BATCH_RESULTS_DIR), reverse=True):
        if not fname.endswith(".json"):
            continue
        full = os.path.join(BATCH_RESULTS_DIR, fname)
        try:
            with open(full, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            items.append({
                "filename": fname,
                "batch_id": data.get("batch_id"),
                "subject_name": data.get("subject_name"),
                "created_at": data.get("created_at"),
                "total_students": len(data.get("students", [])),
            })
        except Exception:
            continue
    return jsonify(items)


@app.route("/batch_results/<path:filename>", methods=["GET"])
def get_batch_result(filename):
    if not re.match(r"^[A-Za-z0-9_\-\.]+\.json$", filename):
        return jsonify({"error": "Invalid filename"}), 400
    path = os.path.join(BATCH_RESULTS_DIR, filename)
    if not os.path.isfile(path):
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(BATCH_RESULTS_DIR, filename, mimetype="application/json")


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(debug=debug_mode, port=5000, threaded=True, use_reloader=debug_mode)
