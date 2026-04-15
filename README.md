# AP Human Geography FRQ Grader

An AI-powered grading system for AP Human Geography Free-Response Questions. Upload a scoring rubric and student response, and receive College Board-caliber scoring commentary with per-part verdicts, rubric code alignment, precedent citations, and actionable remediation.

Built on Claude Opus 4.6 with extended thinking, calibrated against **30 official College Board scored sample response sets** spanning 2021-2025.

---

## How It Works

### The Grading Pipeline

```
Upload documents ──> Topic identification ──> Reference selection ──> Deep grading ──> Structured results
     (rubric +           (fast API call)        (4-6 scored           (Opus 4.6 with      (per-part
   student work)                                 samples)             adaptive thinking)    analysis)
```

1. **Upload** — Drop in a scoring rubric (PDF) and student response (PDF, image, or text). The system accepts any combination of documents and identifies what each one is.

2. **Topic Identification** — A fast API call extracts the AP HG unit(s), geographic concepts, and question type (no stimulus / one stimulus / two stimuli) from the uploaded documents.

3. **Reference Selection** — Based on the topic, the system selects the 4-6 most relevant scored sample files from its library of 30 official College Board sets. These contain real student responses at high/mid/low score levels with detailed commentary explaining every point decision.

4. **Deep Grading** — Claude Opus 4.6 with adaptive thinking grades the student response against the rubric, using the scored samples as calibration material. The model reasons through each part the way a trained AP reader would.

5. **Structured Results** — The response is parsed into a card-based UI showing per-part verdicts, student quotes, rubric code alignment, reasoning chains, precedent citations from real College Board commentary, and remediation for lost points.

---

## What the Output Includes

For each of the 7 parts (A through G):

| Field | Description |
|-------|-------------|
| **Verdict** | Earned (1) or Not Earned (0) |
| **Student Quote** | Exact text from the student's response relevant to this part |
| **Rubric Code** | Which acceptable answer code (e.g., B2) the response matches, or null |
| **Reasoning** | Analytical chain: what the rubric demands, what the student provided, where they align or diverge |
| **Precedent** | Citation from a real College Board scored sample where a similar judgment was made |
| **Remediation** | What the student would have needed to write (follows College Board's "would have earned the point if..." pattern) |

Plus an overall analysis with strengths, critical gaps, performance level context (Sample A/B/C calibration), and specific skill recommendations.

---

## The Scoring Methodology

### References Over Rules

This system does not rely on hardcoded scoring rules or failure taxonomies. Instead, it uses the same approach College Board uses to train human AP readers: **show them rubrics and scored examples, and let them internalize the standard.**

The system prompt contains only structural facts that Claude can't reliably infer from a handful of examples:

- **Binary scoring** — Each part is 0 or 1, no partial credit
- **AND/OR rubric logic** — Compound requirements (e.g., degree + explanation) vs. alternative acceptable answers
- **Concept matching** — Accept paraphrases that convey the same geographic concept
- **Credit regardless of placement** — Correct content earns the point even if written under the wrong part
- **Irrelevant additions don't negate** — Correct content still earns the point alongside wrong or irrelevant material

Everything else — how to evaluate task verbs, where the threshold sits between "earned" and "not earned," how to write remediation, what tone to use — Claude learns directly from the scored sample references.

### The Reference Library

The `scored_sample_responses/` directory contains 30 markdown files, one for each scored sample set released by College Board from 2021-2025:

- **5 years** (2021, 2022, 2023, 2024, 2025)
- **2 sets per year** (Set 1, Set 2)
- **3 questions per set** (Q1: no stimulus, Q2: one stimulus, Q3: two stimuli)

Each file contains:
- The official scoring rubric with all acceptable answer codes (A1, A2, B1, B2, etc.)
- Three real student responses (Sample A = high score, Sample B = mid, Sample C = low)
- Detailed scoring commentary for every part of every sample
- Remediation text for every non-earned point

This is approximately **588 KB of grading precedent** — too much for a single API call (~150K tokens), which is why the system dynamically selects the 4-6 most relevant files (~20-30K tokens) based on topic overlap.

### AP Human Geography FRQ Structure

Every AP Human Geography FRQ follows this structure:

| Property | Value |
|----------|-------|
| Parts | A through G |
| Points per part | 1 (binary: earned or not earned) |
| Total points | 7 |
| Question types | Q1: no stimulus, Q2: one stimulus (table/map/graph), Q3: two stimuli |
| Task verbs | Identify, Define, Describe, Explain, Compare |
| Rubric codes | Each part lists numbered acceptable answers (A1, A2, B1, B2...) |

Questions span 7 AP HG units: Geography (1), Population & Migration (2), Cultural Patterns (3), Political Patterns (4), Agriculture (5), Cities & Urban Land Use (6), and Industrialization & Development (7).

---

## Setup

### Prerequisites

- Python 3.9+
- An [Anthropic API key](https://console.anthropic.com/) with access to Claude Opus 4.6

### Installation

```bash
git clone https://github.com/AustinAWay/Ap-Scoring.git
cd Ap-Scoring

pip install -r requirements.txt

cp .env.example .env
# Edit .env and add your Anthropic API key
```

### Running

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

### Usage

1. Upload a **scoring rubric** (the official College Board scoring guidelines PDF for a specific FRQ)
2. Upload the **student response** (PDF, scanned image, photo of handwriting, or typed text)
3. Click **Grade**
4. Wait ~60-90 seconds for the assessment

The system will identify what each uploaded document is. If context is missing (e.g., no rubric), it will tell you what's needed rather than guessing.

---

## Project Structure

```
Ap-Scoring/
├── app.py                      # Flask server, API integration, document processing
├── system_prompt.txt           # Grading instructions for Claude (~1500 tokens)
├── sample_index.json           # Topic/unit metadata for the 30 scored sample files
├── requirements.txt            # Python dependencies
├── .env.example                # Template for environment variables
├── .gitignore
├── templates/
│   └── index.html              # Single-page UI with upload and results rendering
├── static/
│   └── style.css               # Light, institutional theme
└── scored_sample_responses/    # 30 College Board scored sample sets (2021-2025)
    ├── 2021_set1_q1.md
    ├── 2021_set1_q2.md
    ├── ...
    └── 2025_set2_q3.md
```

---

## Configuration

| Environment Variable | Required | Default | Description |
|---------------------|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | Yes | — | Your Anthropic API key |
| `ANTHROPIC_MODEL` | No | `claude-opus-4-6` | Model to use for grading |

---

## Technical Details

### Two-Call Architecture

The system makes two API calls per grading request:

1. **Selector call** — Fast, no thinking. Identifies the question's AP HG units, geographic concepts, and question type. Used to select the most relevant scored sample references.

2. **Grader call** — Full adaptive thinking enabled. Receives the system prompt, 4-6 scored sample reference files (~20-30K tokens), and the uploaded documents. Returns structured JSON with per-part scoring.

### Document Processing

| Format | Handling |
|--------|----------|
| PDF (text-based) | Text extracted with PyMuPDF |
| PDF (scanned/handwritten) | Pages with <50 chars of extractable text are rendered at 300 DPI and sent as images |
| Images (PNG, JPG, WEBP, GIF) | Sent as base64-encoded image content blocks for Claude's vision |
| Text files (TXT, MD) | Read as UTF-8 and sent as text blocks |

### Token Budget

The system operates within Claude's 200K context window:

| Component | Tokens |
|-----------|--------|
| System prompt | ~2K |
| Scored sample references (4-6 files) | ~20-30K |
| Uploaded documents | ~5-20K |
| Adaptive thinking | Model decides |
| Output (max_tokens) | 16K |
| **Headroom** | **~130-150K** |

---

## Limitations

- **Stimulus-dependent parts**: If a question references a map, table, or graph that wasn't uploaded, those parts cannot be fully evaluated. The system will flag this.
- **Response time**: Grading takes 60-90 seconds due to Claude's extended thinking on complex rubric alignment.
- **Handwriting recognition**: Claude can read most handwriting from images, but extremely illegible writing may affect accuracy.
- **Cost**: Each grading request makes two API calls to Claude Opus 4.6. The grader call (with ~30K tokens of references + thinking) is the primary cost driver.

---

## License

This project is for educational and research purposes. AP Human Geography is a registered trademark of College Board. The scored sample responses included in this repository are publicly available materials released by College Board for educational use.
