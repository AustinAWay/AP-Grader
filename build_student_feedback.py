#!/usr/bin/env python3
"""Generate a nicely-formatted FRQ feedback PDF for any student, pulling from
the most recent batch_results JSON in which they appear.

Usage:
    python3 build_student_feedback.py <subject> <student-name> [<output-stem>]

Examples:
    python3 build_student_feedback.py aphg "Branson Pfiester" BransonFRQ
    python3 build_student_feedback.py apwh "Kavin Lingham"  KavinFRQ
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

BATCH_DIR = Path('/Users/austinway/Desktop/AP_Scoring/batch_results')

SUBJECT_LABEL = {
    'aphg': 'AP Human Geography',
    'apush': 'AP U.S. History',
    'apwh': 'AP World History: Modern',
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def find_latest_run(subject: str, student: str):
    """Return (created_at, path, student_obj, rubric_structure) for the most
    recent non-partial batch in which this student has a grading record."""
    target_variants = {student, _reverse_name(student)}
    runs = []
    for f in sorted(glob.glob(str(BATCH_DIR / '*.json'))):
        if 'partial' in f:
            continue
        with open(f) as fh:
            data = json.load(fh)
        if data.get('subject') != subject:
            continue
        for s in data.get('students', []) or []:
            if not isinstance(s, dict):
                continue
            nm = s.get('name', '')
            if nm in target_variants and s.get('grading') is not None:
                runs.append((data.get('created_at', ''), f, s, data.get('rubric_structure', {})))
    if not runs:
        raise SystemExit(f'No graded runs found for {student} in subject {subject}')
    runs.sort(key=lambda r: r[0])
    return runs[-1]


def _reverse_name(n: str) -> str:
    parts = n.split()
    if len(parts) < 2:
        return n
    # "Sara Beth Way" -> "Way Sara Beth"
    return parts[-1] + ' ' + ' '.join(parts[:-1])


def part_qid(pid: str) -> str:
    m = re.match(r'(\d+)', pid)
    if m:
        return m.group(1)
    return pid.split('_')[0]


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

GREEN = colors.HexColor('#16a34a')
RED = colors.HexColor('#dc2626')
AMBER = colors.HexColor('#d97706')
INK = colors.HexColor('#111827')
MUTED = colors.HexColor('#6b7280')
SOFT = colors.HexColor('#f3f4f6')
LINE = colors.HexColor('#e5e7eb')
BG_EARNED = colors.HexColor('#ecfdf5')
BG_MISSED = colors.HexColor('#fef2f2')
BG_PARTIAL = colors.HexColor('#fffbeb')

styles = getSampleStyleSheet()
TITLE = ParagraphStyle('title', parent=styles['Title'], fontSize=20,
                       leading=24, textColor=INK, spaceAfter=2, alignment=0)
SUBTITLE = ParagraphStyle('subtitle', parent=styles['Normal'],
                          fontSize=11, leading=14, textColor=MUTED)
H2 = ParagraphStyle('h2', parent=styles['Heading2'], fontSize=14, leading=18,
                    textColor=INK, spaceBefore=14, spaceAfter=6)
H3 = ParagraphStyle('h3', parent=styles['Heading3'], fontSize=11, leading=14,
                    textColor=INK, spaceBefore=6, spaceAfter=2)
BODY = ParagraphStyle('body', parent=styles['BodyText'], fontSize=10, leading=14, textColor=INK)
BODY_SMALL = ParagraphStyle('body_sm', parent=styles['BodyText'],
                            fontSize=9, leading=12, textColor=INK)
MUTED_STYLE = ParagraphStyle('muted', parent=styles['BodyText'],
                             fontSize=9, leading=12, textColor=MUTED)
QUOTE = ParagraphStyle('quote', parent=styles['BodyText'], fontSize=9, leading=12,
                       textColor=INK, leftIndent=10, rightIndent=6,
                       fontName='Helvetica-Oblique', backColor=SOFT,
                       borderPadding=(4, 6, 4, 6), spaceAfter=6)
LABEL = ParagraphStyle('label', parent=styles['BodyText'], fontSize=8, leading=10,
                       textColor=MUTED, fontName='Helvetica-Bold', spaceAfter=2)
CELL_BOLD = ParagraphStyle('cb', parent=styles['BodyText'], fontSize=10, leading=12,
                           fontName='Helvetica-Bold', textColor=INK)
CELL = ParagraphStyle('c', parent=styles['BodyText'], fontSize=9, leading=11, textColor=INK)


def clean(text):
    if text is None:
        return ''
    t = str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return t.replace('\n', '<br/>')


# ---------------------------------------------------------------------------
# Per-subject question label + topic map helper
# ---------------------------------------------------------------------------

def question_label(subject: str, qid: str, rubric):
    """Return (short label, topic) for the question header."""
    if subject == 'aphg':
        labels = {
            '1': 'Question 1 (no stimulus)',
            '2': 'Question 2 (one stimulus)',
            '3': 'Question 3 (two stimuli)',
        }
        return labels.get(qid, f'Question {qid}'), ''
    if subject in ('apush', 'apwh'):
        labels = {
            '1': 'SAQ 1', '2': 'SAQ 2', '3': 'SAQ 3', '4': 'SAQ 4',
            '5': 'DBQ (Question 5)',
            '6': 'LEQ (Question 6)',
            '7': 'LEQ (Question 7)',
            '8': 'LEQ (Question 8)',
        }
        return labels.get(qid, f'Question {qid}'), ''
    return f'Question {qid}', ''


def nice_part_label(pid: str, subject: str) -> str:
    """Human-readable heading for a rubric part."""
    # DBQ/LEQ sub-rows
    m = re.match(r'^(\d+)_(.+)$', pid)
    if m:
        qnum, sub = m.group(1), m.group(2)
        pretty = sub.replace('_', ' ')
        # APHG style: 1_B1a  -> B1a
        if subject == 'aphg':
            return f'Part {pretty} (Q{qnum})'
        return f'{pretty.title()} — Q{qnum}'
    m = re.match(r'^(\d+)([A-Za-z]\d?[a-z]?)$', pid)
    if m:
        return f'Part {m.group(2)} (Q{m.group(1)})'
    return f'Part {pid}'


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def summary_table(grouped, subject):
    rows = [[Paragraph('<b>Question</b>', CELL), Paragraph('<b>Earned</b>', CELL),
             Paragraph('<b>Max</b>', CELL), Paragraph('<b>Status</b>', CELL)]]
    tot_e = tot_m = 0
    for qid, ps in sorted(grouped.items()):
        earned = sum(int(p.get('score') or 0) for p in ps)
        max_s = sum(int(p.get('max_score') or 0) for p in ps)
        tot_e += earned; tot_m += max_s
        pct = (earned / max_s * 100) if max_s else 0
        tone = GREEN if pct >= 80 else (AMBER if pct >= 50 else RED)
        status = 'full credit' if earned == max_s and max_s else f'{pct:.0f}%'
        label, _ = question_label(subject, qid, None)
        rows.append([
            Paragraph(label, CELL),
            Paragraph(f'<b>{earned}</b>', CELL),
            Paragraph(str(max_s), CELL),
            Paragraph(f'<font color="{tone.hexval()}"><b>{status}</b></font>', CELL),
        ])
    rows.append([
        Paragraph('<b>Total</b>', CELL_BOLD),
        Paragraph(f'<b>{tot_e}</b>', CELL_BOLD),
        Paragraph(f'<b>{tot_m}</b>', CELL_BOLD),
        Paragraph(f'<b>{(tot_e/tot_m*100):.1f}%</b>' if tot_m else '—', CELL_BOLD),
    ])
    tbl = Table(rows, colWidths=[2.2*inch, 0.9*inch, 0.9*inch, 1.4*inch])
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#111827')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.25, LINE),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('BACKGROUND', (0, len(rows)-1), (-1, len(rows)-1), SOFT),
    ]))
    return tbl


def part_block(p: dict, subject: str):
    score = int(p.get('score') or 0)
    max_s = int(p.get('max_score') or 0)
    earned_flag = p.get('earned')
    full = (score == max_s) and max_s > 0
    partial = 0 < score < max_s
    if earned_flag is True or full:
        tag, color, bg = 'EARNED', GREEN, BG_EARNED
    elif partial:
        tag, color, bg = 'PARTIAL', AMBER, BG_PARTIAL
    else:
        tag, color, bg = 'NOT EARNED', RED, BG_MISSED

    label = nice_part_label(p.get('part', ''), subject)
    task = p.get('task_verb') or ''
    header = Table(
        [[
            Paragraph(f'<b><font size="11">{clean(label)}</font></b><br/>'
                      f'<font size="8" color="{MUTED.hexval()}">{clean(task)}</font>',
                      BODY_SMALL),
            Paragraph(f'<font color="{color.hexval()}"><b>{tag}</b></font><br/>'
                      f'<font size="9"><b>{score}</b> / {max_s}</font>', BODY_SMALL),
        ]],
        colWidths=[5.3*inch, 1.5*inch],
    )
    header.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BOX', (0, 0), (-1, -1), 0.5, color),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))

    bits = [header]
    req = p.get('rubric_requirement')
    if req:
        bits.append(Spacer(1, 4))
        bits.append(Paragraph('RUBRIC REQUIREMENT', LABEL))
        bits.append(Paragraph(clean(req), BODY_SMALL))
    sq = p.get('student_quote')
    if sq:
        bits.append(Spacer(1, 4))
        bits.append(Paragraph('STUDENT WROTE', LABEL))
        bits.append(Paragraph(f'&ldquo;{clean(sq)}&rdquo;', QUOTE))
    reason = p.get('reasoning')
    if reason:
        bits.append(Paragraph('REASONING', LABEL))
        bits.append(Paragraph(clean(reason), BODY_SMALL))
    rem = p.get('remediation')
    if rem:
        bits.append(Spacer(1, 3))
        bits.append(Paragraph('HOW TO EARN THIS POINT NEXT TIME', LABEL))
        bits.append(Paragraph(clean(rem), BODY_SMALL))
    bits.append(Spacer(1, 10))
    return KeepTogether(bits)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build(subject: str, student: str, out_stem: str):
    created_at, path, student_obj, rubric = find_latest_run(subject, student)
    grading = student_obj['grading']
    parts = grading.get('parts') or []
    grouped: dict[str, list[dict]] = {}
    for p in parts:
        grouped.setdefault(part_qid(p.get('part', '')), []).append(p)

    out = Path(os.path.expanduser(f'~/Downloads/{out_stem}.pdf'))
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out), pagesize=letter,
        leftMargin=0.7*inch, rightMargin=0.7*inch,
        topMargin=0.65*inch, bottomMargin=0.65*inch,
        title=f'{student} — {SUBJECT_LABEL[subject]} FRQ feedback',
        author='AP Scoring',
    )
    story = []

    story.append(Paragraph(f'{student} — {SUBJECT_LABEL[subject]}', TITLE))
    story.append(Paragraph(
        f'FRQ feedback from the most recent audit round &nbsp;·&nbsp; '
        f'{clean(created_at.replace("T", " "))}', SUBTITLE))
    story.append(Spacer(1, 10))

    story.append(Paragraph('Score summary', H2))
    story.append(summary_table(grouped, subject))
    story.append(Spacer(1, 10))

    oa = grading.get('overall_analysis') or {}
    story.append(Paragraph('Overall analysis', H2))
    for title, key in [
        ('Strengths', 'strengths'),
        ('Critical gaps', 'critical_gaps'),
        ('Performance level', 'performance_level'),
        ('Skill recommendations', 'skill_recommendations'),
    ]:
        v = oa.get(key)
        if v:
            story.append(Paragraph(title, H3))
            story.append(Paragraph(clean(v), BODY_SMALL))
            story.append(Spacer(1, 2))

    meta = grading.get('question_metadata') or {}
    topic = meta.get('topic_summary')
    if topic:
        story.append(Spacer(1, 4))
        story.append(Paragraph('Prompts covered', H3))
        story.append(Paragraph(clean(topic), BODY_SMALL))

    for i, qid in enumerate(sorted(grouped.keys(), key=int)):
        if i == 0:
            story.append(PageBreak())
        else:
            story.append(Spacer(1, 6))
        label, sub = question_label(subject, qid, rubric)
        story.append(Paragraph(label, H2))
        if sub:
            story.append(Paragraph(f'<i>{clean(sub)}</i>', MUTED_STYLE))
            story.append(Spacer(1, 4))
        for p in sorted(grouped[qid], key=lambda p: p.get('part', '')):
            story.append(part_block(p, subject))

    doc.build(story)
    print(f'Wrote {out}  (total {grading.get("total_score")}/{grading.get("max_score")}  '
          f'from batch {Path(path).name})')


def main(argv):
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    subject = argv[1].lower()
    student = argv[2]
    out_stem = argv[3] if len(argv) > 3 else f"{student.replace(' ', '')}FRQ"
    if subject not in SUBJECT_LABEL:
        print(f'Unknown subject: {subject}', file=sys.stderr)
        sys.exit(2)
    build(subject, student, out_stem)


if __name__ == '__main__':
    main(sys.argv)
