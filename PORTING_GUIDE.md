# Porting Guide: How to Build an AI Grader for Any AP Exam

This document provides every step needed to replicate this grading system for a different AP subject. It is written so that an AI agent can follow it autonomously, or a developer can use it as a checklist.

The AP Human Geography grader in this repo is the reference implementation. Every file, every design decision, and every lesson learned is documented below.

---

## Table of Contents

1. [Overview of the Architecture](#1-overview-of-the-architecture)
2. [Step 1: Gather Scored Sample Responses](#2-step-1-gather-scored-sample-responses)
3. [Step 2: Convert PDFs to Markdown](#3-step-2-convert-pdfs-to-markdown)
4. [Step 3: Build the Sample Index](#4-step-3-build-the-sample-index)
5. [Step 4: Understand the Exam's Scoring Structure](#5-step-4-understand-the-exams-scoring-structure)
6. [Step 5: Write the System Prompt](#6-step-5-write-the-system-prompt)
7. [Step 6: Adapt the JSON Output Schema](#7-step-6-adapt-the-json-output-schema)
8. [Step 7: Adapt the Flask Application](#8-step-7-adapt-the-flask-application)
9. [Step 8: Adapt the Frontend](#9-step-8-adapt-the-frontend)
10. [Step 9: Test and Calibrate](#10-step-9-test-and-calibrate)
11. [Common Pitfalls](#11-common-pitfalls)
12. [Appendix: AP Exam Scoring Structures](#12-appendix-ap-exam-scoring-structures)

---

## 1. Overview of the Architecture

The grader has five components. All five must be adapted for a new AP subject.

```
scored_sample_responses/   <-- College Board reference material (MD files)
sample_index.json          <-- Metadata index for dynamic reference selection
system_prompt.txt          <-- Grading instructions for Claude
app.py                     <-- Flask server + API pipeline
templates/index.html       <-- Frontend UI
```

The grading pipeline:

```
Upload docs --> Selector call (identify topic) --> Pick relevant scored samples
            --> Pass 1: Grade with adaptive thinking
            --> Pass 2: Review for errors with adaptive thinking
            --> Pass 3 (if errors): Re-grade with corrections
            --> Render structured results
```

The core insight: **do not encode scoring rules in the system prompt.** Instead, inject real College Board scored sample responses as reference material. The model learns grading standards from examples, not rules. The system prompt only contains structural facts the model can't infer from a handful of examples.

---

## 2. Step 1: Gather Scored Sample Responses

### What to collect

Go to [AP Central](https://apcentral.collegeboard.org/) and find the exam's past FRQ page. For each year that has released materials, download:

- **Scored Sample Responses** (the critical file — contains student samples with scoring commentary)
- **Scoring Guidelines** (the rubric — often embedded in the scored sample file)

You need the "Scored Sample Responses" PDFs specifically. These contain:
- The official rubric with all acceptable answer codes
- 3 real student responses (Sample A = high, Sample B = mid, Sample C = low)
- Detailed scoring commentary for every part of every sample
- Remediation text ("would have earned the point if...")

### How many years

Collect as many years as are available in the current exam format. For AP HG, the exam was redesigned in 2020, so we collected 2021-2025 (5 years). If your AP subject had a redesign, only collect post-redesign years.

### URL pattern

College Board URLs follow a predictable pattern:
```
https://apcentral.collegeboard.org/media/pdf/ap{YY}-apc-{subject}-q{N}-set-{S}.pdf
```

Where:
- `{YY}` = two-digit year (21, 22, 23, 24, 25)
- `{subject}` = URL slug for the subject (e.g., `human-geography`, `us-history`, `biology`)
- `{N}` = question number
- `{S}` = set number (1 or 2)

**Important:** Not all exams have the same URL structure. Some subjects have different naming conventions. Check the AP Central page for your subject manually first, then write a download script.

### How to find the URLs

1. Go to `https://apcentral.collegeboard.org/courses/ap-{subject}/exam/past-exam-questions`
2. For each year, look for links labeled "Scoring Guidelines" and "Sample Responses" (or "Scoring Information")
3. Note the exact PDF URLs
4. Create a download list

### Download script template

```python
import subprocess
import os

PDFS = [
    ("2024_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-{subject}-q1.pdf"),
    # ... add all URLs
]

os.makedirs("scored_sample_responses_pdf", exist_ok=True)
for name, url in PDFS:
    path = f"scored_sample_responses_pdf/{name}.pdf"
    subprocess.run(["curl", "-sS", "-L", "-o", path, url], check=True)
    print(f"Downloaded {name}")
```

---

## 3. Step 2: Convert PDFs to Markdown

### Why markdown

PDFs can't be efficiently included in API calls as text. Convert them to markdown so they can be loaded as reference material.

### Conversion script

```python
import fitz  # PyMuPDF
import os

PDF_DIR = "scored_sample_responses_pdf"
MD_DIR = "scored_sample_responses"
os.makedirs(MD_DIR, exist_ok=True)

for pdf_file in sorted(os.listdir(PDF_DIR)):
    if not pdf_file.endswith(".pdf"):
        continue
    name = pdf_file.replace(".pdf", "")
    doc = fitz.open(os.path.join(PDF_DIR, pdf_file))

    lines = [f"# {name.replace('_', ' ').title()}", ""]
    for page_num in range(len(doc)):
        text = doc[page_num].get_text("text").strip()
        if text:
            lines.append(text)
            lines.append("")
            if page_num < len(doc) - 1:
                lines.append("---")
                lines.append("")
    doc.close()

    with open(os.path.join(MD_DIR, f"{name}.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Converted {name}")
```

### Verify the output

Read a few of the generated markdown files and check:
- Is the rubric text present with all acceptable answer codes?
- Are the student sample responses present?
- Is the scoring commentary present?
- Is the "would have earned" remediation text present?

If any of these are missing, the PDF may have the content in tables or images. You may need to adjust the extraction or use OCR.

### Naming convention

Use a consistent naming scheme: `{year}_q{number}.md` or `{year}_set{S}_q{N}.md` depending on the exam structure.

---

## 4. Step 3: Build the Sample Index

The sample index is a JSON file that maps each scored sample file to its metadata. This is used at runtime to select the most relevant references for a given question.

### What metadata to extract

For each file, you need:
- `filename`: the markdown filename
- `year`: exam year
- `question`: question number
- `question_type`: depends on the exam (e.g., for AP HG: no_stimulus / one_stimulus / two_stimuli; for AP Bio: long_frq / short_frq; for AP US History: saq / leq / dbq)
- `units`: which course units the question covers (every AP course has numbered units)
- `concepts`: key topic keywords extracted from the rubric text

### How to extract metadata

Write a Python script that:
1. Reads each markdown file
2. Identifies the question type from header text
3. Matches content against a keyword-to-unit mapping for your subject
4. Extracts concept phrases from rubric prompts using regex
5. Outputs `sample_index.json`

### Unit keyword mapping

Every AP course has defined units. Create a mapping like this:

```python
UNIT_KEYWORDS = {
    1: ["keyword1", "keyword2", ...],
    2: ["keyword3", "keyword4", ...],
    # ... one entry per unit in the AP course
}
```

To build this mapping:
1. Go to the AP Course and Exam Description (CED) for your subject on AP Central
2. Each unit has a name, key topics, and essential knowledge statements
3. Extract the most distinctive terms from each unit

### Output format

```json
[
  {
    "filename": "2024_q1.md",
    "year": 2024,
    "question": 1,
    "question_type": "long_frq",
    "units": [3, 5],
    "concepts": ["photosynthesis", "light reactions", "Calvin cycle"]
  }
]
```

---

## 5. Step 4: Understand the Exam's Scoring Structure

Before writing the system prompt, you must understand how your AP exam scores FRQs. Every AP subject is different.

### Questions to answer

1. **How many FRQs are there?** (AP HG: 3 per set. AP Bio: 6. AP US History: 4+1.)
2. **How many points per FRQ?** (AP HG: 7. AP Bio: varies 4-10. AP Calc: 9.)
3. **Is scoring binary per part?** (AP HG: yes, 0 or 1 per part. AP Calc: no, parts can be worth 1-3 points with partial credit.)
4. **Are there rubric codes?** (AP HG: yes, A1/A2/B1/B2. Some subjects use point descriptors instead.)
5. **What are the task verbs?** (AP HG: identify/define/describe/explain/compare. AP Bio: describe/explain/justify/calculate/construct. AP History: describe/explain/evaluate.)
6. **Are there stimuli?** (AP HG: no stimulus, one stimulus, two stimuli. AP History: all DBQs have documents.)
7. **Is there an AND/OR logic in rubrics?** (AP HG: yes, especially for "degree" questions.)
8. **What does the scoring commentary look like?** Read 3-4 scored sample files and note the exact patterns.

### Where to find this information

- **AP Course and Exam Description (CED)**: has the exam format, question types, and task verb definitions
- **Scoring Guidelines**: show the rubric structure
- **Scored Sample Responses**: show how the rubric is applied

### Document your findings

Write down the scoring structure in a structured format. You'll use this to write the system prompt.

---

## 6. Step 5: Write the System Prompt

### Philosophy: references over rules

The system prompt should be SHORT (~1500-2500 tokens). It contains:

1. **Role and task** (~200 tokens): What the model is doing
2. **Structural facts** (~400 tokens): Only facts the model can't infer from the scored samples
3. **Output format** (~800 tokens): The JSON schema
4. **Depth expectations** (~200 tokens): How detailed each field should be

### What goes in "structural facts"

Only include things that are:
- Structural (how scoring works mechanically)
- Non-obvious from the scored samples alone
- Universal across all questions in this exam

Examples of things to INCLUDE:
- Point values per part (if not obvious)
- Partial credit rules (if they exist)
- AND/OR logic in rubrics (if the rubric uses compound requirements)
- Whether paraphrases are accepted
- Credit-regardless-of-placement rule
- What to do when context is missing

Examples of things to NOT include:
- Failure mode taxonomies ("common mistakes include...")
- Task verb definitions ("explain means...")
- Commentary tone prescriptions ("use formal third person...")
- Lists of trigger phrases

These are all present in the scored sample references. Including them in the system prompt creates redundancy and can conflict with what the model learns from the examples.

### Template

Start from the existing `system_prompt.txt` and modify:

1. Replace "AP Human Geography" with your subject name
2. Replace "FRQ" with whatever your exam calls its free-response questions
3. Update structural facts to match your exam's scoring structure
4. Update the JSON schema to match your exam's parts structure
5. Update depth expectations if your exam has different requirements

### Subject-specific structural facts

**For exams with partial credit** (AP Calculus, AP Physics, AP Chemistry):
```
Scoring may award partial credit within a part. A part worth 3 points may
earn 0, 1, 2, or 3 based on how much of the solution is correct. Check the
rubric for point allocation within each part.
```

**For exams with document-based questions** (AP History subjects):
```
DBQ responses must use evidence from the provided documents. The rubric
specifies how many documents must be referenced. Sourcing (analyzing a
document's point of view, purpose, audience, or context) earns additional points.
```

**For exams with lab/experimental design questions** (AP Biology, AP Chemistry):
```
Experimental design questions require: identification of variables (independent,
dependent, controlled), a testable hypothesis, a described procedure, and
expected results with reasoning.
```

---

## 7. Step 6: Adapt the JSON Output Schema

The output schema must match your exam's structure. Key changes:

### Parts structure

AP HG has parts A-G, each worth 1 point. Your exam may have:
- Fewer or more parts (AP Calc FRQs often have parts a-d)
- Different point values per part (AP Calc parts can be 1-3 points)
- Different types of parts (AP History has thesis, contextualization, evidence, analysis)

Modify the `parts` array in the schema:

```json
{
  "part": "a",
  "earned": true,
  "score": 2,
  "max_score": 3,
  "student_quote": "...",
  "reasoning": "...",
  "precedent": "...",
  "remediation": "..."
}
```

### Rubric codes

If your exam doesn't use A1/A2/B1/B2 style codes, remove `rubric_code_matched` and `rubric_codes_considered`. Replace with whatever your rubric uses (e.g., "point descriptors", "scoring criteria").

### Overall analysis

The `performance_level` field references Sample A/B/C distributions. If your exam's scored samples use different labels (e.g., "Sample 1/2/3" or score ranges), update accordingly.

### Total score

Update `max_score` to match your exam's FRQ total.

---

## 8. Step 7: Adapt the Flask Application

### Files to modify

**`app.py`** changes:

1. **Reference selection logic** (`select_references`): Update the scoring weights if your exam has different unit/concept/question-type structures. The current weights are:
   - Unit overlap: 3 points per matching unit
   - Concept overlap: 2 points per matching concept
   - Question type match: 2 points

2. **Selector call system prompt** (`run_selector`): Update to reference your subject's units and question types.

3. **Paths and constants**: Update `SCORED_SAMPLES_DIR`, `SAMPLE_INDEX_PATH`, etc. if you change directory names.

### Files that probably don't need changes

- Document processing functions (`extract_pdf_content`, `extract_docx_content`, etc.) — these are subject-agnostic
- The three-pass pipeline logic — this is subject-agnostic
- Streaming and response parsing — subject-agnostic
- All frontend JavaScript — subject-agnostic (it renders whatever JSON the API returns)

---

## 9. Step 8: Adapt the Frontend

### Minimal changes needed

1. **Header text**: Change "AP Human Geography" to your subject
2. **Page title**: Update the `<title>` tag
3. **Topic summary display**: If your exam doesn't have "question_type" (no_stimulus, etc.), remove or rename that display

The card-based results rendering is generic — it reads whatever fields are in the `parts` array and renders them. If you added new fields to the schema, add corresponding rendering code.

### If your exam has different part labeling

AP HG uses "Part A", "Part B", etc. If your exam uses "Part a", "Part (i)", "Section 1", etc., update the `renderResults` function:

```javascript
html += `<span class="part-label">Part ${esc(part.part)}</span>`;
// Change to whatever label format your exam uses
```

---

## 10. Step 9: Test and Calibrate

### Calibration testing

The most important test: **grade the scored sample responses themselves and compare against College Board's actual scores.**

1. Take a Sample B response from one of your scored sample files
2. Upload just the rubric and the student response (NOT the commentary)
3. Grade it
4. Compare your grader's per-part verdicts against College Board's actual verdicts
5. Any discrepancies reveal calibration issues

### What to check

For each test:
- Did the grader agree with College Board on every part's verdict (earned/not earned)?
- Did the grader cite relevant precedent from the scored samples?
- Is the remediation specific and rubric-aligned?
- Is the reasoning substantive or just restating the verdict?

### If the grader disagrees with College Board

This usually means one of:
1. The scored sample references don't include a close enough parallel — add more reference files
2. The system prompt's structural facts are wrong for your exam — fix them
3. The rubric extraction is incomplete (especially DOCX tables) — check document processing

### Iterate

Run 5-10 calibration tests across different question types and score levels. Track accuracy. Adjust the system prompt's structural facts if you find systematic errors.

---

## 11. Common Pitfalls

### Pitfall 1: Over-specifying the system prompt

If you add rules like "when a student writes X, they should get the point" you're teaching the model to pattern-match instead of reason. Let the scored samples do the teaching.

### Pitfall 2: DOCX tables

College Board rubrics almost always live in tables inside DOCX files. The naive python-docx paragraph extraction will miss them entirely. Always extract BOTH paragraphs AND tables. See the `extract_docx_content` function in `app.py`.

### Pitfall 3: Token budget for references

Calculate your total scored sample text size. If it exceeds ~30K tokens for 4-6 files, your references are too large for the context window alongside the uploaded documents. Options:
- Select fewer references (3-4 instead of 5-6)
- Trim the reference files (remove the rubric section if it duplicates the uploaded rubric)
- Use only the commentary sections, not the full files

### Pitfall 4: Exam format differences

Some AP exams have fundamentally different structures:
- **AP Calculus/Physics**: Multi-step mathematical solutions with partial credit. You may need to support LaTeX or math rendering in the output.
- **AP History DBQs**: Require document analysis. The "stimulus" is multiple historical documents, not a single table/map.
- **AP Computer Science**: Code-based responses. You may need syntax highlighting.
- **AP Art**: Portfolio-based. Not FRQ-based. This system doesn't apply.

### Pitfall 5: Not enough scored samples

If College Board has only released 1-2 years of scored samples for your exam, the reference injection approach has less to work with. In this case, you may need to supplement with more structural guidance in the system prompt.

---

## 12. Appendix: AP Exam Scoring Structures

Quick reference for adapting to common AP subjects. Verify against the actual CED and scoring guidelines before using.

### AP United States History
- **FRQ types**: SAQ (Short Answer, 3-4 per exam), LEQ (Long Essay, 1), DBQ (Document-Based, 1)
- **SAQ scoring**: 3 parts (a, b, c), 1 point each, 3 total
- **LEQ scoring**: 6 points (thesis, context, evidence x2, analysis, complexity)
- **DBQ scoring**: 7 points (thesis, context, evidence x3, sourcing, complexity)
- **Key difference**: LEQ and DBQ use a holistic rubric, not per-part codes

### AP Biology
- **FRQ types**: 2 long FRQs (8-10 points), 4 short FRQs (4 points each)
- **Scoring**: Binary per part (0 or 1), similar to AP HG
- **Key difference**: Questions often require diagrams, data interpretation, experimental design

### AP Calculus AB/BC
- **FRQ types**: 6 FRQs, parts a-d typically, 9 points each
- **Scoring**: Partial credit within parts (a part worth 3 points can earn 0-3)
- **Key difference**: Mathematical solutions require step-by-step evaluation. Correct answer with wrong method may not earn full credit.

### AP English Language / Literature
- **FRQ types**: 3 essays (synthesis, rhetorical analysis, argument / literary analysis)
- **Scoring**: 0-6 holistic scale per essay (thesis, evidence, sophistication)
- **Key difference**: Holistic rubric, not per-part. Requires evaluating essay quality, not discrete points.

### AP Chemistry
- **FRQ types**: 3 long FRQs (10 points each), 4 short FRQs (4 points each)
- **Scoring**: Binary per part, similar to AP HG, but with calculation components
- **Key difference**: Requires evaluating mathematical work, significant figures, units

### AP Psychology
- **FRQ types**: 2 FRQs, 7 points each
- **Scoring**: Binary per part (0 or 1), very similar to AP HG
- **Key difference**: Parts require applying psychological concepts to scenarios. Most directly portable from this codebase.

### AP Environmental Science
- **FRQ types**: 3 FRQs (varied point totals: 10, 10, 10)
- **Scoring**: Binary per part (0 or 1)
- **Key difference**: Often includes math/calculation parts alongside concept parts

### AP Government and Politics
- **FRQ types**: 4 FRQs (concept application, quantitative analysis, SCOTUS comparison, argument essay)
- **Scoring**: 3-6 points per FRQ depending on type
- **Key difference**: Argument essay uses a holistic rubric similar to AP English

---

## Checklist Summary

For an AI agent building a new grader, execute these steps in order:

- [ ] Identify the AP subject and its current exam format
- [ ] Find and download all available scored sample response PDFs from AP Central
- [ ] Convert PDFs to markdown files
- [ ] Verify markdown files contain rubric + student samples + commentary
- [ ] Build `sample_index.json` with unit/concept metadata for each file
- [ ] Research the exam's scoring structure (points, parts, partial credit, task verbs)
- [ ] Write `system_prompt.txt` — structural facts only, no scoring rules
- [ ] Adapt the JSON output schema for the exam's part structure
- [ ] Update `app.py` selector prompt with subject-specific units and question types
- [ ] Update `templates/index.html` header text
- [ ] Run calibration tests against known scored samples
- [ ] Compare grader verdicts to College Board verdicts on every part
- [ ] Iterate on system prompt structural facts if systematic errors are found
- [ ] Verify DOCX table extraction works with the subject's rubric format
