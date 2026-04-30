#!/usr/bin/env python3
"""Extract Kavin Lingham's most recent APWH FRQ feedback and render it as a
nicely-formatted, color-coded PDF at ~/Downloads/KavinFRQ.pdf."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

BATCH = Path('/Users/austinway/Desktop/AP_Scoring/batch_results/20260417-094322-aa44c4.json')
OUT = Path(os.path.expanduser('~/Downloads/KavinFRQ.pdf'))

# ---------------------------------------------------------------------------
# Pull Kavin's grading out of the batch
# ---------------------------------------------------------------------------
with BATCH.open() as fh:
    data = json.load(fh)

kavin = None
for s in data['students']:
    if s.get('name') == 'Lingham Kavin':
        kavin = s
        break
if kavin is None:
    raise SystemExit('Kavin not found in batch')

g = kavin['grading']
parts = g['parts']
created_at = data.get('created_at', '')

# Group parts by question.
#   Q1/Q2/Q3/Q4 → SAQ
#   Q5 → DBQ
#   Q6/Q7/Q8 → LEQ (Kavin only attempted Q6)
def part_qid(p):
    pid = p['part']
    m = re.match(r'(\d+)([A-C]?)', pid)
    if m:
        return m.group(1)
    m = re.match(r'(\d+)_', pid)
    if m:
        return m.group(1)
    return pid.split('_')[0]

question_meta = {
    '1': ('SAQ 1', 'Revolutions and class (post-1750)'),
    '2': ('SAQ 2', 'Mongol rule and the spread of scientific knowledge (pre-1450)'),
    '3': ('SAQ 3', 'Indian Ocean trade (1200-1450)'),
    '4': ('SAQ 4', 'Global trade in the second half of the 20th century'),
    '5': ('DBQ (Question 5)', 'Extent to which African countries conducted independent policies during the Cold War'),
    '6': ('LEQ (Question 6)', 'Extent to which religious traditions shaped South/Southeast Asian societies, c. 1200-1450'),
    '7': ('LEQ (Question 7)', 'Not attempted'),
    '8': ('LEQ (Question 8)', 'Not attempted'),
}

grouped: dict[str, list[dict]] = {}
for p in parts:
    qid = part_qid(p)
    grouped.setdefault(qid, []).append(p)

# ---------------------------------------------------------------------------
# PDF styles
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

styles = getSampleStyleSheet()

TITLE = ParagraphStyle('title', parent=styles['Title'],
                       fontSize=20, leading=24, textColor=INK,
                       spaceAfter=2, alignment=0)
SUBTITLE = ParagraphStyle('subtitle', parent=styles['Normal'],
                          fontSize=11, leading=14, textColor=MUTED)
H2 = ParagraphStyle('h2', parent=styles['Heading2'],
                    fontSize=14, leading=18, textColor=INK,
                    spaceBefore=14, spaceAfter=6)
H3 = ParagraphStyle('h3', parent=styles['Heading3'],
                    fontSize=11, leading=14, textColor=INK,
                    spaceBefore=6, spaceAfter=2)
BODY = ParagraphStyle('body', parent=styles['BodyText'],
                      fontSize=10, leading=14, textColor=INK)
BODY_SMALL = ParagraphStyle('body_sm', parent=styles['BodyText'],
                            fontSize=9, leading=12, textColor=INK)
MUTED_STYLE = ParagraphStyle('muted', parent=styles['BodyText'],
                             fontSize=9, leading=12, textColor=MUTED)
QUOTE = ParagraphStyle('quote', parent=styles['BodyText'],
                       fontSize=9, leading=12, textColor=INK,
                       leftIndent=10, rightIndent=6,
                       borderColor=LINE, borderWidth=0,
                       fontName='Helvetica-Oblique',
                       backColor=SOFT, borderPadding=(4, 6, 4, 6),
                       spaceAfter=6)
LABEL = ParagraphStyle('label', parent=styles['BodyText'],
                       fontSize=8, leading=10,
                       textColor=MUTED, fontName='Helvetica-Bold',
                       spaceAfter=2)
CELL_BOLD = ParagraphStyle('cb', parent=styles['BodyText'],
                           fontSize=10, leading=12, fontName='Helvetica-Bold',
                           textColor=INK)
CELL = ParagraphStyle('c', parent=styles['BodyText'],
                      fontSize=9, leading=11, textColor=INK)

# ---------------------------------------------------------------------------
# Document build
# ---------------------------------------------------------------------------

def clean(text):
    """Escape ampersands and line breaks for Paragraph."""
    if text is None:
        return ''
    t = str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    t = t.replace('\n', '<br/>')
    return t


def summary_table():
    """Header with score tally per question."""
    order = ['1', '2', '4', '5', '6']
    q_labels = {
        '1': 'SAQ 1', '2': 'SAQ 2', '3': 'SAQ 3', '4': 'SAQ 4',
        '5': 'DBQ',  '6': 'LEQ 6', '7': 'LEQ 7', '8': 'LEQ 8',
    }
    rows = [[Paragraph('<b>Question</b>', CELL), Paragraph('<b>Earned</b>', CELL),
             Paragraph('<b>Max</b>', CELL), Paragraph('<b>Status</b>', CELL)]]
    tot_e, tot_m = 0, 0
    for qid in order:
        if qid not in grouped:
            continue
        earned = sum(int(p['score'] or 0) for p in grouped[qid])
        max_s = sum(int(p['max_score'] or 0) for p in grouped[qid])
        tot_e += earned
        tot_m += max_s
        pct = (earned / max_s * 100) if max_s else 0
        tone = GREEN if pct >= 80 else (AMBER if pct >= 50 else RED)
        status_text = 'full credit' if earned == max_s else f'{pct:.0f}%'
        rows.append([
            Paragraph(q_labels.get(qid, qid), CELL),
            Paragraph(f'<b>{earned}</b>', CELL),
            Paragraph(str(max_s), CELL),
            Paragraph(f'<font color="{tone.hexval()}"><b>{status_text}</b></font>', CELL),
        ])
    # Also note skipped
    for qid in ['3', '7', '8']:
        rows.append([
            Paragraph(q_labels[qid], MUTED_STYLE),
            Paragraph('—', MUTED_STYLE),
            Paragraph('—', MUTED_STYLE),
            Paragraph('<i>not attempted</i>', MUTED_STYLE),
        ])
    rows.append([
        Paragraph('<b>Total (counted)</b>', CELL_BOLD),
        Paragraph(f'<b>{tot_e}</b>', CELL_BOLD),
        Paragraph(f'<b>{tot_m}</b>', CELL_BOLD),
        Paragraph(f'<b>{tot_e/tot_m*100:.1f}%</b>' if tot_m else '—', CELL_BOLD),
    ])
    tbl = Table(rows, colWidths=[1.4*inch, 0.9*inch, 0.9*inch, 1.4*inch])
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


def part_block(p: dict):
    earned_val = p.get('earned')
    score = int(p.get('score') or 0)
    max_s = int(p.get('max_score') or 0)
    full = score == max_s and max_s > 0
    partial = 0 < score < max_s
    if earned_val is True or full:
        tag, color, bg = 'EARNED', GREEN, BG_EARNED
    elif partial:
        tag, color, bg = 'PARTIAL', AMBER, colors.HexColor('#fffbeb')
    else:
        tag, color, bg = 'NOT EARNED', RED, BG_MISSED

    pid = p.get('part', '')
    task = p.get('task_verb') or ''
    # Readable part label (5_thesis_claim -> "Thesis/Claim (Q5)")
    label = pid
    m = re.match(r'(\d+)_(.+)', pid)
    if m:
        qnum, sub = m.group(1), m.group(2).replace('_', ' ').title()
        label = f'{sub} — Q{qnum}'
    else:
        label = f'Part {pid}'

    header_table = Table(
        [[
            Paragraph(f'<b><font size="11">{clean(label)}</font></b><br/>'
                      f'<font size="8" color="{MUTED.hexval()}">{clean(task)}</font>',
                      BODY_SMALL),
            Paragraph(f'<font color="{color.hexval()}"><b>{tag}</b></font><br/>'
                      f'<font size="9"><b>{score}</b> / {max_s}</font>',
                      BODY_SMALL),
        ]],
        colWidths=[5.3*inch, 1.5*inch],
    )
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BOX', (0, 0), (-1, -1), 0.5, color),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))

    bits = [header_table]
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


def section_header(qid: str):
    label, topic = question_meta.get(qid, (qid, ''))
    return [
        Paragraph(f'{label}', H2),
        Paragraph(f'<i>{clean(topic)}</i>', MUTED_STYLE),
        Spacer(1, 4),
    ]


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT), pagesize=letter,
        leftMargin=0.7*inch, rightMargin=0.7*inch,
        topMargin=0.65*inch, bottomMargin=0.65*inch,
        title='Kavin Lingham — AP World History: Modern FRQ feedback',
        author='AP Scoring',
    )
    story = []

    # ---------- Header
    story.append(Paragraph('Kavin Lingham — AP World History: Modern', TITLE))
    story.append(Paragraph(
        f'FRQ feedback from the most recent audit round &nbsp;·&nbsp; '
        f'{clean(created_at.replace("T", " "))}', SUBTITLE))
    story.append(Spacer(1, 10))

    # ---------- Score summary
    story.append(Paragraph('Score summary', H2))
    story.append(summary_table())
    story.append(Spacer(1, 10))

    # ---------- Overall analysis
    oa = g.get('overall_analysis') or {}
    story.append(Paragraph('Overall analysis', H2))
    for title, key in [
        ('Strengths', 'strengths'),
        ('Critical gaps', 'critical_gaps'),
        ('Performance level', 'performance_level'),
        ('Skill recommendations', 'skill_recommendations'),
    ]:
        val = oa.get(key)
        if val:
            story.append(Paragraph(title, H3))
            story.append(Paragraph(clean(val), BODY_SMALL))
            story.append(Spacer(1, 2))

    # ---------- Topic overview
    meta = g.get('question_metadata') or {}
    ts = meta.get('topic_summary')
    if ts:
        story.append(Spacer(1, 4))
        story.append(Paragraph('Prompts covered', H3))
        story.append(Paragraph(clean(ts), BODY_SMALL))

    # ---------- Per-question feedback
    order = ['1', '2', '4', '5', '6']
    for i, qid in enumerate(order):
        if qid not in grouped:
            continue
        if i == 0:
            story.append(PageBreak())
        else:
            story.append(Spacer(1, 6))
        for s in section_header(qid):
            story.append(s)
        # Sort parts: SAQ parts A/B/C, then alphabetical for DBQ/LEQ sub-keys
        qparts = sorted(grouped[qid], key=lambda p: p['part'])
        for p in qparts:
            story.append(part_block(p))

    # Not-attempted note
    story.append(Spacer(1, 4))
    story.append(Paragraph('Not attempted', H2))
    story.append(Paragraph(
        'Kavin did not attempt Question 3 (SAQ), Question 7 (LEQ), or Question 8 (LEQ). '
        'Under College Board counting rules only the required SAQs (Q1 + Q2) plus the '
        'best of the choice pair (Q3 or Q4) count toward the SAQ section, and only the '
        'best of the three LEQ choices (Q6/Q7/Q8) counts toward the LEQ section, so the '
        'skipped questions did not directly cost points — but attempting more of the '
        'optional items would have given room to improve the LEQ score.',
        BODY_SMALL))

    doc.build(story)
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    build()
