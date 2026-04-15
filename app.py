"""
AP Human Geography FRQ Grader — Flask Application

Grades student FRQ responses against College Board rubrics using Claude Opus 4.6
with adaptive thinking, calibrated by real scored sample references (2021-2025).
"""

import os
import json
import base64
import re
import traceback
from pathlib import Path

import fitz
import anthropic
from flask import Flask, render_template, request, jsonify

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
SCORED_SAMPLES_DIR = os.path.join(BASE_DIR, "scored_sample_responses")
SAMPLE_INDEX_PATH = os.path.join(BASE_DIR, "sample_index.json")
SYSTEM_PROMPT_PATH = os.path.join(BASE_DIR, "system_prompt.txt")

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "gif", "webp", "txt", "md"}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MIME_MAP = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "gif": "image/gif", "webp": "image/webp",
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


def load_system_prompt():
    with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
        return f.read()


def load_sample_index():
    with open(SAMPLE_INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_sample_file(filename):
    path = os.path.join(SCORED_SAMPLES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Document processing
# ---------------------------------------------------------------------------

def extract_pdf_content(pdf_bytes, filename):
    """Extract text from PDF. If a page has <50 chars, render as image."""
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


def process_uploaded_file(file_storage):
    """Convert an uploaded file into content blocks for the API."""
    filename = file_storage.filename or "unknown"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    raw = file_storage.read()

    if len(raw) > MAX_FILE_SIZE:
        raise ValueError(f"{filename} exceeds 20MB limit")

    if ext == "pdf":
        return extract_pdf_content(raw, filename)
    elif ext in IMAGE_EXTENSIONS:
        mime = MIME_MAP.get(ext, "image/png")
        b64 = base64.b64encode(raw).decode("ascii")
        return [
            {"type": "text", "text": f"[Image: {filename}]"},
            {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
        ]
    elif ext in ("txt", "md"):
        text = raw.decode("utf-8", errors="replace")
        return [{"type": "text", "text": f"<document filename=\"{filename}\">\n{text}\n</document>"}]
    else:
        raise ValueError(f"Unsupported file type: {ext}")


# ---------------------------------------------------------------------------
# Reference selection
# ---------------------------------------------------------------------------

def select_references(selector_result, sample_index):
    """Pick the best 4-6 scored sample files based on selector output."""
    units = set(selector_result.get("units", []))
    concepts = set(c.lower() for c in selector_result.get("concepts", []))
    qtype = selector_result.get("question_type", "").lower()

    scored = []
    for entry in sample_index:
        score = 0
        entry_units = set(entry.get("units", []))
        entry_concepts = set(c.lower() for c in entry.get("concepts", []))
        entry_qtype = entry.get("question_type", "").lower()

        unit_overlap = len(units & entry_units)
        score += unit_overlap * 3

        concept_overlap = len(concepts & entry_concepts)
        score += concept_overlap * 2

        if qtype and qtype == entry_qtype:
            score += 2

        scored.append((score, entry))

    scored.sort(key=lambda x: -x[0])

    selected = []
    selected_units = set()
    for score_val, entry in scored:
        if len(selected) >= 5:
            break
        selected.append(entry)
        selected_units.update(entry.get("units", []))

    if len(selected) < 4:
        for entry in sample_index:
            if entry not in selected:
                selected.append(entry)
            if len(selected) >= 4:
                break

    anchor_needed = True
    for entry in selected:
        entry_units = set(entry.get("units", []))
        if not entry_units & units:
            anchor_needed = False
            break
    if anchor_needed and len(selected) < 6:
        for entry in sample_index:
            entry_units = set(entry.get("units", []))
            if not entry_units & units and entry not in selected:
                selected.append(entry)
                break

    return selected


def run_selector(content_blocks):
    """Call 1: fast topic identification."""
    try:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=500,
            system=(
                "Given uploaded AP Human Geography FRQ documents, identify: "
                "the AP HG unit(s) covered (1-7), key geographic concepts, "
                "and question type (no_stimulus / one_stimulus / two_stimuli). "
                "Return ONLY valid JSON: {\"units\": [int], \"concepts\": [str], \"question_type\": str}"
            ),
            messages=[{"role": "user", "content": content_blocks}],
        )
        text = resp.content[0].text.strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception:
        pass
    return {"units": [], "concepts": [], "question_type": ""}


def run_grader(content_blocks, system_prompt, reference_text):
    """Call 2: deep grading with adaptive thinking."""
    system = [
        {"type": "text", "text": system_prompt},
        {"type": "text", "text": f"<scored_sample_references>\n{reference_text}\n</scored_sample_references>"},
    ]

    user_content = content_blocks + [
        {"type": "text", "text": "Grade the student response(s) against the rubric provided. Return your assessment as JSON matching the schema specified in your instructions."},
    ]

    resp = client.messages.create(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{"role": "user", "content": user_content}],
    )

    for block in resp.content:
        if block.type == "text":
            text = block.text.strip()
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                return json.loads(match.group())
            return {"raw_text": text}
    return {"error": "No text in response"}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/grade", methods=["POST"])
def grade():
    files = request.files.getlist("files")
    if not files or all(f.filename == "" for f in files):
        return jsonify({"error": "No files uploaded"}), 400

    try:
        all_content_blocks = []
        for f in files:
            if f.filename == "":
                continue
            ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
            if ext not in ALLOWED_EXTENSIONS:
                return jsonify({"error": f"Unsupported file type: {f.filename}"}), 400
            blocks = process_uploaded_file(f)
            all_content_blocks.extend(blocks)

        if not all_content_blocks:
            return jsonify({"error": "No processable content found in uploaded files"}), 400

        system_prompt = load_system_prompt()
        sample_index = load_sample_index()

        text_only_blocks = [b for b in all_content_blocks if b.get("type") == "text"]
        selector_result = run_selector(text_only_blocks if text_only_blocks else all_content_blocks)

        refs = select_references(selector_result, sample_index)
        ref_texts = []
        for entry in refs:
            fname = entry["filename"]
            content = load_sample_file(fname)
            ref_texts.append(f"--- Reference: {fname} ---\n{content}")
        reference_text = "\n\n".join(ref_texts)

        result = run_grader(all_content_blocks, system_prompt, reference_text)
        return jsonify(result)

    except anthropic.APIError as e:
        return jsonify({"error": f"API error: {str(e)}"}), 502
    except json.JSONDecodeError:
        return jsonify({"error": "Failed to parse grading response as JSON"}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
