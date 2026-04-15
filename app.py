"""
Multi-Subject AP FRQ Grader — Flask Application

Supports: APHG, APUSH, APWH, AP Euro, AP US Gov, AP Comp Gov,
          AP English Lang, AP English Lit, AP Art History

Three-pass grading pipeline:
  1. Grader pass at temperature=0 (deterministic)
  2. Reviewer pass at temperature=0 to catch errors
  3. If errors found, re-grade with reviewer corrections as guidance

All thinking is disclosed to the user.
"""

import os
import json
import base64
import re
import traceback
import time
from pathlib import Path

import csv
import io

import fitz
import anthropic
from flask import Flask, render_template, request, jsonify, Response, stream_with_context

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
client = anthropic.Anthropic(api_key=api_key)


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
            system=subject_config["selector_prompt"],
            messages=[{"role": "user", "content": content_blocks}],
        ) as stream:
            for event in stream:
                if event.type == "content_block_delta" and hasattr(event.delta, "text"):
                    text_parts.append(event.delta.text)
        text = "".join(text_parts).strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception:
        pass
    return {"units": [], "concepts": [], "question_type": ""}


# ---------------------------------------------------------------------------
# Three-pass grading pipeline
# ---------------------------------------------------------------------------

def collect_stream(stream_fn, max_retries=2):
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

        except (ConnectionError, OSError, anthropic.APIConnectionError) as e:
            if attempt < max_retries:
                wait = 3 * (attempt + 1)
                print(f"[Retry {attempt + 1}/{max_retries}] Connection error: {e}. Retrying in {wait}s...")
                time.sleep(wait)
            else:
                raise


def run_grader_pass(content_blocks, system_blocks, correction_guidance=None):
    user_content = list(content_blocks)

    instruction = "Grade the student response(s) against the rubric provided. Return your assessment as JSON matching the schema specified in your instructions."

    if correction_guidance:
        instruction += (
            "\n\nIMPORTANT — A prior review identified potential errors in a previous grading attempt. "
            "Consider the following corrections carefully and re-evaluate each part from scratch:\n\n"
            f"{correction_guidance}"
        )

    user_content.append({"type": "text", "text": instruction})

    def make_stream():
        return client.messages.stream(
            model=MODEL,
            max_tokens=16000,
            temperature=0,
            system=system_blocks,
            messages=[{"role": "user", "content": user_content}],
        )

    return collect_stream(make_stream)


def run_reviewer_pass(grading_json_str, content_blocks, system_blocks, subject_slug):
    """Reviewer pass — subject-aware review instruction."""
    subject_config = SUBJECTS[subject_slug]
    subject_name = subject_config["reviewer_subject"]
    parts_label = subject_config["reviewer_parts_label"]

    review_instruction = (
        f"You are a senior {subject_name} scoring reviewer. Your job is to audit a grading assessment "
        "for accuracy. You have the original rubric, student response, scored sample references, and the "
        "grader's output.\n\n"
        f"Think deeply about {parts_label}. For each one, re-read the rubric requirement, re-read the "
        "student's response, and independently determine whether the grader's verdict is correct. Check for:\n"
        "- Misapplied rubric criteria (grader awarded points the response doesn't actually satisfy)\n"
        "- Missed correct answers (student response satisfies a rubric criterion but grader said not earned)\n"
        "- Wrong reasoning (the analytical chain contradicts the verdict)\n"
        "- Incorrect remediation (remediation cites criteria that don't exist or don't apply)\n"
        "- Factual errors in the reasoning\n\n"
        "Return ONLY valid JSON with this schema:\n"
        "{\n"
        '  "errors_found": boolean,\n'
        '  "review_summary": "Brief overall assessment of the grading quality",\n'
        '  "part_reviews": [\n'
        "    {\n"
        '      "part": "identifier (e.g. A, a, thesis_claim, evidence_commentary, etc.)",\n'
        '      "correct": boolean,\n'
        '      "issue": "Description of the error, or null if correct",\n'
        '      "recommended_verdict": "earned" or "not_earned" or null if no change needed\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    reviewer_system = list(system_blocks) + [
        {"type": "text", "text": review_instruction},
    ]

    user_content = list(content_blocks)
    user_content.append({
        "type": "text",
        "text": f"<grading_to_review>\n{grading_json_str}\n</grading_to_review>\n\n"
                "Review the above grading assessment for errors. Compare each verdict against the rubric, "
                "the student response, and the scored sample references. Return JSON."
    })

    def make_stream():
        return client.messages.stream(
            model=MODEL,
            max_tokens=8000,
            temperature=0,
            system=reviewer_system,
            messages=[{"role": "user", "content": user_content}],
        )

    return collect_stream(make_stream)


def build_correction_guidance(review_result):
    if not review_result or not review_result.get("errors_found"):
        return None

    lines = []
    if review_result.get("review_summary"):
        lines.append(f"Reviewer summary: {review_result['review_summary']}")
        lines.append("")

    for pr in review_result.get("part_reviews", []):
        if not pr.get("correct") and pr.get("issue"):
            part = pr.get("part", "?")
            issue = pr["issue"]
            rec = pr.get("recommended_verdict", "")
            lines.append(f"Part {part}: {issue}")
            if rec:
                lines.append(f"  Recommended verdict: {rec}")
            lines.append("")

    return "\n".join(lines) if lines else None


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


@app.route("/grade", methods=["POST"])
def grade():
    subject_slug = request.form.get("subject", "aphg")
    if subject_slug not in SUBJECTS:
        return jsonify({"error": f"Unknown subject: {subject_slug}"}), 400

    files = request.files.getlist("files")
    if not files or all(f.filename == "" for f in files):
        return jsonify({"error": "No files uploaded"}), 400

    try:
        all_content_blocks = []
        for f in files:
            if f.filename == "":
                continue
            blocks = process_uploaded_file(f)
            all_content_blocks.extend(blocks)
    except Exception as e:
        return jsonify({"error": f"File processing error: {str(e)}"}), 400

    if not all_content_blocks:
        return jsonify({"error": "No processable content found in uploaded files"}), 400

    subject_name = SUBJECTS[subject_slug]["name"]

    def generate():
        try:
            yield sse_event("status", {"step": "setup", "message": f"Processing uploaded documents for {subject_name}..."})

            system_prompt = load_system_prompt(subject_slug)
            sample_index = load_sample_index(subject_slug)

            yield sse_event("status", {"step": "selector", "message": "Identifying question topic and selecting references..."})

            text_only_blocks = [b for b in all_content_blocks if b.get("type") == "text"]
            selector_result = run_selector(
                text_only_blocks if text_only_blocks else all_content_blocks,
                subject_slug,
            )

            refs = select_references(selector_result, sample_index)
            ref_filenames = [entry["filename"] for entry in refs]
            ref_texts = []
            for entry in refs:
                content = load_sample_file(subject_slug, entry["filename"])
                ref_texts.append(f"--- Reference: {entry['filename']} ---\n{content}")
            reference_text = "\n\n".join(ref_texts)

            system_blocks = [
                {"type": "text", "text": system_prompt},
                {"type": "text", "text": f"<scored_sample_references>\n{reference_text}\n</scored_sample_references>"},
            ]

            yield sse_event("status", {
                "step": "references",
                "message": f"Selected {len(refs)} scored sample references",
                "references": ref_filenames,
            })

            pipeline_log = []

            # --- Pass 1 ---
            yield sse_event("status", {"step": "pass1_start", "message": "Pass 1/2: Grading at temperature=0... (30-90 seconds)"})

            pipeline_log.append({
                "pass": 1, "label": "Initial Grading",
                "description": "Grading at temperature=0 (deterministic)",
                "references_used": ref_filenames,
            })

            t0 = time.time()
            thinking_1, text_1, grading_1 = run_grader_pass(
                all_content_blocks, system_blocks
            )
            elapsed_1 = round(time.time() - t0, 1)

            pipeline_log[-1]["thinking"] = thinking_1
            pipeline_log[-1]["elapsed_seconds"] = elapsed_1

            yield sse_event("status", {"step": "pass1_done", "message": f"Pass 1 complete ({elapsed_1}s)"})

            if not grading_1:
                result = {"raw_text": text_1 or "No response from grader"}
                result["_pipeline"] = pipeline_log
                yield sse_event("result", result)
                return

            # --- Pass 2 ---
            yield sse_event("status", {"step": "pass2_start", "message": "Pass 2/2: Reviewing at temperature=0... (30-90 seconds)"})

            pipeline_log.append({
                "pass": 2, "label": "Verification Review",
                "description": "Reviewing at temperature=0 (deterministic), full references",
            })

            grading_json_str = json.dumps(grading_1, indent=2)
            t0 = time.time()
            thinking_2, review_text, review_result = run_reviewer_pass(
                grading_json_str, all_content_blocks, system_blocks, subject_slug
            )
            elapsed_2 = round(time.time() - t0, 1)

            pipeline_log[-1]["thinking"] = thinking_2
            pipeline_log[-1]["review_output"] = review_text
            pipeline_log[-1]["elapsed_seconds"] = elapsed_2

            errors_found = review_result and review_result.get("errors_found", False)

            if not errors_found:
                yield sse_event("status", {"step": "pass2_done", "message": f"Pass 2 complete ({elapsed_2}s) — no errors found"})
                pipeline_log[-1]["verdict"] = "No errors found — using initial grading"
                grading_1["_pipeline"] = pipeline_log
                yield sse_event("result", grading_1)
                return

            # --- Pass 3 ---
            yield sse_event("status", {"step": "pass3_start", "message": f"Pass 2 found errors ({elapsed_2}s). Running Pass 3: corrected re-grade... (30-90 seconds)"})

            correction_guidance = build_correction_guidance(review_result)
            pipeline_log.append({
                "pass": 3, "label": "Corrected Re-grade",
                "description": "Re-grading at temperature=0 with reviewer corrections",
                "correction_guidance": correction_guidance,
            })

            t0 = time.time()
            thinking_3, text_3, grading_3 = run_grader_pass(
                all_content_blocks, system_blocks,
                correction_guidance=correction_guidance,
            )
            elapsed_3 = round(time.time() - t0, 1)

            pipeline_log[-1]["thinking"] = thinking_3
            pipeline_log[-1]["elapsed_seconds"] = elapsed_3

            yield sse_event("status", {"step": "pass3_done", "message": f"Pass 3 complete ({elapsed_3}s)"})

            final = grading_3 or {"raw_text": text_3 or "No response from re-grade"}
            final["_pipeline"] = pipeline_log
            yield sse_event("result", final)

        except anthropic.APIError as e:
            yield sse_event("error", {"message": f"Claude API error: {str(e)}"})
        except json.JSONDecodeError as e:
            yield sse_event("error", {"message": f"Failed to parse grading response: {str(e)}"})
        except Exception as e:
            traceback.print_exc()
            yield sse_event("error", {"message": f"Server error: {str(e)}"})

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
