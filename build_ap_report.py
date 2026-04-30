#!/usr/bin/env python3
"""Build the final AP composite score report (CSV + color-coded PDF).

Weighting follows each exam's official College Board section percentages:

    AP Human Geography (2016 Practice Exam form):
        MCQ 50% + FRQ 50%   (FRQ = 3 × 7 pts = /21)
        MCQ on this form is /72; we score by percentage.

    AP U.S. History (2018 MCA practice form):
        MCQ 40% + SAQ 20% + DBQ 25% + LEQ 15%
        Section maxes (CB "counted"): MCQ /55 (this form /54), SAQ /9, DBQ /7, LEQ /6.
        SAQ counted = Q1 + Q2 + max(Q3, Q4); LEQ counted = max of the 3 LEQ choices.

    AP World History: Modern (2020 Practice Exam 2):
        MCQ 40% + SAQ 20% + DBQ 25% + LEQ 15%
        Section maxes: MCQ /55, SAQ /9, DBQ /7, LEQ /6 (same rules as APUSH).

Composite AP score cut points (approximate published %):
    APHG  5 >= 70   4 >= 58   3 >= 48   2 >= 39   1 <  39
    APUSH 5 >= 75   4 >= 62   3 >= 48   2 >= 34   1 <  34
    APWH  5 >= 73   4 >= 58   3 >= 42   2 >= 27   1 <  27
"""
from __future__ import annotations
import csv
import os
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Subject definitions
# ---------------------------------------------------------------------------

SUBJECTS = {
    'APHG': {
        'full': 'AP Human Geography (2016 Practice Exam)',
        'mcq_max': 72,
        'frq_max': 21,
        'weights': {'mcq': 0.50, 'frq': 0.50},
        'cuts': {5: 70, 4: 58, 3: 48, 2: 39},
        'formula_line': 'Composite% = (MCQ/72)×50 + (FRQ/21)×50',
    },
    'APUSH': {
        'full': 'AP U.S. History (2018 Practice MCA)',
        'mcq_max': 54,
        'saq_max': 9, 'dbq_max': 7, 'leq_max': 6,
        'weights': {'mcq': 0.40, 'saq': 0.20, 'dbq': 0.25, 'leq': 0.15},
        'cuts': {5: 75, 4: 62, 3: 48, 2: 34},
        'formula_line': 'Composite% = (MCQ/54)×40 + (SAQ/9)×20 + (DBQ/7)×25 + (LEQ/6)×15',
    },
    'APWH': {
        'full': 'AP World History: Modern (2020 Practice Exam 2)',
        'mcq_max': 55,
        'saq_max': 9, 'dbq_max': 7, 'leq_max': 6,
        'weights': {'mcq': 0.40, 'saq': 0.20, 'dbq': 0.25, 'leq': 0.15},
        'cuts': {5: 73, 4: 58, 3: 42, 2: 27},
        'formula_line': 'Composite% = (MCQ/55)×40 + (SAQ/9)×20 + (DBQ/7)×25 + (LEQ/6)×15',
    },
}

# ---------------------------------------------------------------------------
# Roster data
# ---------------------------------------------------------------------------

# APHG roster: (name, mcq_raw or None, frq_raw or None)
APHG_ROSTER = [
    ('Adrienne Laswell',  58, 18),
    ('Aheli Shah',        47, 13),
    ('Ali Romman',        56, 13),
    ('Austin Lin',        60, 16),
    ('Benny Valles',      37, 10),
    ('Boris Dudarev',     54, 14),
    ('Branson Pfiester',  54, 10),
    ('Erika Rigby',       47, 15),
    ('Evan Klein',        54, 19),
    ('Grady Swanson',     57, 17),
    ('Grey Walker',       42, 11),
    ('Gus Castillo',      40, 11),
    ('Isabella Vicente',  None, None),
    ('Jacob Kuchinsky',   63, 18),
    ('Jaiden Bhakta',     None, None),
    ('Jessica Owenby',    55, 19),
    ('LiamM Moore',       None, None),
    ('Luca Sanchez',      32,  7),
    ('Maxime Auvray',     None, None),
    ('Reece Knight',      None, None),
    ('Ross Margraves',    None, None),
    ('Sydney Barba',      51, 15),
    ('Vera Li',           65, 18),
    ('Zayen Szpitalak',   59, 11),
]

# APUSH: (name, mcq_raw or None, SAQ, DBQ, LEQ) — None values = absent
APUSH_ROSTER = [
    ('Aidan Wong',         None, None, None, None),
    ('Ananya Kakarlapudi', 47,    9, 7, 6),
    ('Austin Way',         43,    8, 6, 4),
    ('Caleb Walker',       38,    7, 6, 5),
    ('Cruce Saunders',     None, None, None, None),
    ('Ella Gremont',       44,    8, 5, 6),
    ('Geetesh Parelly',    44,    9, 5, 5),
    ('Jeremy Wang',        None, None, None, None),
    ('Maddy Grams',        48,    9, 6, 5),
    ('Malaika Negrete',    None, None, None, None),
    ('Paty Margain',       46,    8, 5, 5),
    ('Sara Beth Way',      40,    7, 3, 4),
    ('Sloka Vudumu',       48,    9, 5, 4),
]

# APWH: (name, mcq_raw or None, SAQ, DBQ, LEQ)
APWH_ROSTER = [
    ('Aoife Huey',            None, None, None, None),
    ('Artemis Schiettecatte', None, None, None, None),
    ('Ella Dietz',            41,   6, 6, 5),
    ('Emma Cotner',           29,   6, 6, 5),
    ('Jackson Price',         49,   8, 3, 4),
    ('Juliana Orloff',        None, None, None, None),
    ('Kavin Lingham',         47,   9, 2, 2),
    ('Liamek Lenhardt',       42,   8, 6, 5),
    ('Lincoln Thomas',        None, None, None, None),
    ('Michael Cai',           48,   7, 4, 2),
    ('Mollie McDougald',      None, None, None, None),
    ('Saeed Tarawneh',        44,   6, 5, 5),
    ('Stella Cole',           46,   7, 6, 4),   # FRQ from earlier batch (not regraded in latest CSV)
    ('Stella Grams',          43,   8, 6, 5),
]

# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

@dataclass
class Result:
    subject: str
    name: str
    mcq_raw: float | None
    mcq_max: int
    mcq_pct: float | None
    # APHG keeps a single frq total; history exams expand into SAQ/DBQ/LEQ
    frq_total: int | None = None
    frq_max: int = 0
    frq_pct: float | None = None
    saq: int | None = None
    saq_pct: float | None = None
    dbq: int | None = None
    dbq_pct: float | None = None
    leq: int | None = None
    leq_pct: float | None = None
    composite_pct: float | None = None
    ap_score: int | None = None
    status: str = 'full'                 # 'full' | 'frq-only' | 'absent'
    math_line: str = ''                  # human-readable formula line


def ap_score_from_composite(comp: float | None, cuts: dict) -> int | None:
    if comp is None:
        return None
    for score in (5, 4, 3, 2):
        if comp >= cuts[score]:
            return score
    return 1


def score_aphg(name: str, mcq: int | None, frq: int | None) -> Result:
    meta = SUBJECTS['APHG']
    mcq_max = meta['mcq_max']; frq_max = meta['frq_max']
    mcq_pct = (mcq / mcq_max * 100) if mcq is not None else None
    frq_pct = (frq / frq_max * 100) if frq is not None else None
    if mcq is None and frq is None:
        return Result('APHG', name, mcq, mcq_max, None,
                      frq_total=frq, frq_max=frq_max,
                      status='absent', math_line='(absent)')
    if mcq_pct is not None and frq_pct is not None:
        comp = mcq_pct * meta['weights']['mcq'] + frq_pct * meta['weights']['frq']
        status = 'full'
        math = (f"({mcq}/{mcq_max}={mcq_pct:.1f}%)×0.50 + "
                f"({frq}/{frq_max}={frq_pct:.1f}%)×0.50 = {comp:.2f}%")
    else:
        comp = mcq_pct if mcq_pct is not None else frq_pct
        status = 'frq-only'
        math = f"{'MCQ' if mcq_pct is not None else 'FRQ'} only → {comp:.2f}%"
    score = ap_score_from_composite(comp, meta['cuts']) if status == 'full' else None
    return Result('APHG', name, mcq, mcq_max, mcq_pct,
                  frq_total=frq, frq_max=frq_max, frq_pct=frq_pct,
                  composite_pct=comp, ap_score=score, status=status,
                  math_line=math)


def score_history(subject: str, name: str, mcq, saq, dbq, leq) -> Result:
    meta = SUBJECTS[subject]
    mcq_max = meta['mcq_max']
    s_max, d_max, l_max = meta['saq_max'], meta['dbq_max'], meta['leq_max']
    frq_max = s_max + d_max + l_max
    if mcq is None and saq is None and dbq is None and leq is None:
        return Result(subject, name, None, mcq_max, None,
                      frq_max=frq_max, status='absent', math_line='(absent)')
    mcq_pct = (mcq / mcq_max * 100) if mcq is not None else None
    saq_pct = (saq / s_max * 100) if saq is not None else None
    dbq_pct = (dbq / d_max * 100) if dbq is not None else None
    leq_pct = (leq / l_max * 100) if leq is not None else None
    frq_total = None
    frq_pct = None
    if None not in (saq, dbq, leq):
        frq_total = saq + dbq + leq
        frq_pct = frq_total / frq_max * 100
    w = meta['weights']
    if None not in (mcq_pct, saq_pct, dbq_pct, leq_pct):
        comp = (mcq_pct * w['mcq'] + saq_pct * w['saq']
                + dbq_pct * w['dbq'] + leq_pct * w['leq'])
        status = 'full'
        math = (f"({mcq}/{mcq_max}={mcq_pct:.1f}%)×0.40 + "
                f"({saq}/{s_max}={saq_pct:.1f}%)×0.20 + "
                f"({dbq}/{d_max}={dbq_pct:.1f}%)×0.25 + "
                f"({leq}/{l_max}={leq_pct:.1f}%)×0.15 = {comp:.2f}%")
    elif frq_pct is not None and mcq_pct is None:
        comp = frq_pct
        status = 'frq-only'
        math = f"FRQ only: SAQ {saq}/{s_max}, DBQ {dbq}/{d_max}, LEQ {leq}/{l_max} = {comp:.2f}%"
    elif mcq_pct is not None and frq_pct is None:
        comp = mcq_pct
        status = 'frq-only'
        math = f"MCQ only: {mcq}/{mcq_max} = {comp:.2f}%"
    else:
        comp = None; status = 'absent'; math = '(absent)'
    score = ap_score_from_composite(comp, meta['cuts']) if status == 'full' else None
    return Result(subject, name, mcq, mcq_max, mcq_pct,
                  frq_total=frq_total, frq_max=frq_max, frq_pct=frq_pct,
                  saq=saq, saq_pct=saq_pct,
                  dbq=dbq, dbq_pct=dbq_pct,
                  leq=leq, leq_pct=leq_pct,
                  composite_pct=comp, ap_score=score, status=status,
                  math_line=math)


def run_all() -> list[Result]:
    results: list[Result] = []
    for name, mcq, frq in APHG_ROSTER:
        results.append(score_aphg(name, mcq, frq))
    for name, mcq, saq, dbq, leq in APUSH_ROSTER:
        results.append(score_history('APUSH', name, mcq, saq, dbq, leq))
    for name, mcq, saq, dbq, leq in APWH_ROSTER:
        results.append(score_history('APWH', name, mcq, saq, dbq, leq))
    return results


# ---------------------------------------------------------------------------
# CSV output
# ---------------------------------------------------------------------------

def write_csv(results: list[Result], path: Path) -> None:
    cols = [
        'Subject', 'Student', 'Status',
        'MCQ Raw', 'MCQ Max', 'MCQ %',
        'SAQ', 'SAQ Max', 'SAQ %',
        'DBQ', 'DBQ Max', 'DBQ %',
        'LEQ', 'LEQ Max', 'LEQ %',
        'FRQ Total', 'FRQ Max', 'FRQ %',
        'Composite %', 'AP Score', 'Math',
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in results:
            meta = SUBJECTS[r.subject]
            s_max = meta.get('saq_max', '')
            d_max = meta.get('dbq_max', '')
            l_max = meta.get('leq_max', '')
            w.writerow([
                r.subject, r.name, r.status,
                r.mcq_raw if r.mcq_raw is not None else '',
                r.mcq_max,
                f"{r.mcq_pct:.2f}" if r.mcq_pct is not None else '',
                r.saq if r.saq is not None else '',
                s_max,
                f"{r.saq_pct:.2f}" if r.saq_pct is not None else '',
                r.dbq if r.dbq is not None else '',
                d_max,
                f"{r.dbq_pct:.2f}" if r.dbq_pct is not None else '',
                r.leq if r.leq is not None else '',
                l_max,
                f"{r.leq_pct:.2f}" if r.leq_pct is not None else '',
                r.frq_total if r.frq_total is not None else '',
                r.frq_max,
                f"{r.frq_pct:.2f}" if r.frq_pct is not None else '',
                f"{r.composite_pct:.2f}" if r.composite_pct is not None else '',
                r.ap_score if r.ap_score is not None else '',
                r.math_line,
            ])


# ---------------------------------------------------------------------------
# PDF output (color-coded)
# ---------------------------------------------------------------------------

def write_pdf(results: list[Result], path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                    Table, TableStyle, PageBreak)

    # Score-based row colours (subtle background)
    TONE = {
        5: colors.HexColor('#d4edda'),  # green
        4: colors.HexColor('#cfe2ff'),  # blue
        3: colors.HexColor('#fff3cd'),  # yellow
        2: colors.HexColor('#f8d7da'),  # red-light
        1: colors.HexColor('#f5c2c7'),  # red
    }
    ABSENT = colors.HexColor('#eeeeee')

    doc = SimpleDocTemplate(
        str(path), pagesize=landscape(letter),
        leftMargin=0.5 * inch, rightMargin=0.5 * inch,
        topMargin=0.5 * inch, bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('title', parent=styles['Title'],
                                 fontSize=18, spaceAfter=4)
    h2 = ParagraphStyle('h2', parent=styles['Heading2'],
                        fontSize=13, textColor=colors.HexColor('#1f2937'),
                        spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle('body', parent=styles['BodyText'],
                          fontSize=9, leading=12)
    small = ParagraphStyle('small', parent=styles['BodyText'],
                           fontSize=8, leading=10,
                           textColor=colors.HexColor('#4b5563'))
    math_style = ParagraphStyle('math', parent=styles['Code'],
                                fontSize=8, leading=10,
                                textColor=colors.HexColor('#374151'))

    story = []
    story.append(Paragraph('AP Composite Scores — Spring 2026', title_style))
    story.append(Paragraph(
        'Weightings follow each exam\'s official College Board section percentages. '
        'Composite percentages are converted to a predicted AP score (1–5) using '
        'published cut points for each subject.', body))
    story.append(Spacer(1, 10))

    # ---- Legend
    legend = Table([
        [Paragraph('<b>Legend</b>', small)],
        [Paragraph('Score 5 — extremely well qualified', small)],
        [Paragraph('Score 4 — well qualified', small)],
        [Paragraph('Score 3 — qualified (credit-earning at most colleges)', small)],
        [Paragraph('Score 2 — possibly qualified', small)],
        [Paragraph('Score 1 — no recommendation', small)],
        [Paragraph('Absent — did not submit either MCQ or FRQ', small)],
    ], colWidths=[3.5 * inch])
    legend_style = TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#d1d5db')),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e5e7eb')),
        ('BACKGROUND', (0, 1), (-1, 1), TONE[5]),
        ('BACKGROUND', (0, 2), (-1, 2), TONE[4]),
        ('BACKGROUND', (0, 3), (-1, 3), TONE[3]),
        ('BACKGROUND', (0, 4), (-1, 4), TONE[2]),
        ('BACKGROUND', (0, 5), (-1, 5), TONE[1]),
        ('BACKGROUND', (0, 6), (-1, 6), ABSENT),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ])
    legend.setStyle(legend_style)
    story.append(legend)
    story.append(Spacer(1, 10))

    # ---- Per-subject sections
    def row_tone(r: Result):
        if r.status == 'absent':
            return ABSENT
        return TONE.get(r.ap_score) if r.ap_score is not None else None

    for subject in ('APHG', 'APUSH', 'APWH'):
        meta = SUBJECTS[subject]
        subj_results = [r for r in results if r.subject == subject]
        subj_results.sort(key=lambda r: (
            0 if r.status == 'absent' else -1,
            -(r.composite_pct if r.composite_pct is not None else -1),
        ))
        story.append(Paragraph(meta['full'], h2))
        cuts = meta['cuts']
        story.append(Paragraph(
            f"<b>Weighting:</b> {meta['formula_line']}<br/>"
            f"<b>AP score cut points:</b> 5 ≥ {cuts[5]}%  •  4 ≥ {cuts[4]}%  •  "
            f"3 ≥ {cuts[3]}%  •  2 ≥ {cuts[2]}%  •  1 < {cuts[2]}%",
            small))
        story.append(Spacer(1, 4))

        if subject == 'APHG':
            headers = ['Student', 'MCQ', 'MCQ %', 'FRQ', 'FRQ %', 'Composite %', 'AP Score']
            data = [headers]
            for r in subj_results:
                row = [
                    r.name,
                    f"{r.mcq_raw}/{r.mcq_max}" if r.mcq_raw is not None else '—',
                    f"{r.mcq_pct:.1f}%" if r.mcq_pct is not None else '—',
                    f"{r.frq_total}/{r.frq_max}" if r.frq_total is not None else '—',
                    f"{r.frq_pct:.1f}%" if r.frq_pct is not None else '—',
                    f"{r.composite_pct:.2f}%" if r.composite_pct is not None else '—',
                    str(r.ap_score) if r.ap_score is not None else '—',
                ]
                data.append(row)
            col_widths = [1.8 * inch, 0.9 * inch, 0.9 * inch,
                          0.9 * inch, 0.9 * inch, 1.2 * inch, 0.9 * inch]
        else:
            headers = ['Student', 'MCQ', 'MCQ %', 'SAQ', 'DBQ', 'LEQ',
                       'FRQ Tot', 'Composite %', 'AP Score']
            data = [headers]
            for r in subj_results:
                row = [
                    r.name,
                    f"{r.mcq_raw}/{r.mcq_max}" if r.mcq_raw is not None else '—',
                    f"{r.mcq_pct:.1f}%" if r.mcq_pct is not None else '—',
                    f"{r.saq}/{SUBJECTS[subject]['saq_max']}" if r.saq is not None else '—',
                    f"{r.dbq}/{SUBJECTS[subject]['dbq_max']}" if r.dbq is not None else '—',
                    f"{r.leq}/{SUBJECTS[subject]['leq_max']}" if r.leq is not None else '—',
                    f"{r.frq_total}/{r.frq_max}" if r.frq_total is not None else '—',
                    f"{r.composite_pct:.2f}%" if r.composite_pct is not None else '—',
                    str(r.ap_score) if r.ap_score is not None else '—',
                ]
                data.append(row)
            col_widths = [1.8 * inch, 0.8 * inch, 0.8 * inch,
                          0.7 * inch, 0.7 * inch, 0.7 * inch,
                          0.9 * inch, 1.1 * inch, 0.9 * inch]

        table = Table(data, colWidths=col_widths, repeatRows=1)
        style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#111827')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9fafb')]),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#d1d5db')),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ])
        for i, r in enumerate(subj_results, start=1):
            tone = row_tone(r)
            if tone is not None:
                style.add('BACKGROUND', (0, i), (-1, i), tone)
            if r.status != 'full':
                style.add('TEXTCOLOR', (0, i), (-1, i), colors.HexColor('#6b7280'))
                style.add('FONTNAME', (0, i), (-1, i), 'Helvetica-Oblique')
            if r.ap_score is not None:
                score_col = len(data[0]) - 1
                style.add('FONTNAME', (score_col, i), (score_col, i), 'Helvetica-Bold')
        table.setStyle(style)
        story.append(table)
        story.append(Spacer(1, 10))

    # ---- Worked example per subject
    story.append(PageBreak())
    story.append(Paragraph('Worked examples — how each composite is calculated', h2))
    story.append(Paragraph(
        'Every composite shown above is computed by weighting each section\'s '
        '<b>percentage</b> score using the College Board section weights. Below is '
        'one real student per subject showing the full arithmetic.', body))
    story.append(Spacer(1, 6))

    def find(subject, name):
        for r in results:
            if r.subject == subject and r.name == name:
                return r
        return None

    examples = [
        ('APHG', 'Evan Klein',
         'APHG weights MCQ 50% and FRQ 50%. There is no sub-breakdown because '
         'all three FRQs carry equal value (7 pts each).'),
        ('APUSH', 'Ananya Kakarlapudi',
         'APUSH weights MCQ 40%, SAQ 20%, DBQ 25%, LEQ 15%. Each section is '
         'converted to a percent of its max, then multiplied by its weight.'),
        ('APWH', 'Liamek Lenhardt',
         'APWH uses the same section weights as APUSH: MCQ 40%, SAQ 20%, DBQ 25%, '
         'LEQ 15%. Cut points differ (5 ≥ 73%, not 75%).'),
    ]
    for subj, name, note in examples:
        r = find(subj, name)
        if r is None: continue
        story.append(Paragraph(f"<b>{r.name} — {SUBJECTS[subj]['full']}</b>", body))
        story.append(Paragraph(note, small))
        story.append(Paragraph(r.math_line, math_style))
        story.append(Paragraph(
            f"→ composite {r.composite_pct:.2f}%  ⇒  AP score "
            f"<b>{r.ap_score}</b> (cut for {r.ap_score}: ≥ "
            f"{SUBJECTS[subj]['cuts'][r.ap_score]}%)", small))
        story.append(Spacer(1, 8))

    # ---- Sources & notes
    story.append(Paragraph('Sources & formulas', h2))
    src_items = [
        ('AP Human Geography',
         'Section I (MCQ) — 50% of composite; Section II (3 FRQ × 7 pts) — 50% of composite. '
         'Exam form used here is the 2016 Practice Exam with a 72-item MCQ bank; scoring is by percentage.'),
        ('AP U.S. History',
         'Section I Part A (MCQ, 55 Q, this form /54) — 40%; Section I Part B (SAQ, Q1+Q2+best of Q3/Q4, /9) — 20%; '
         'Section II Part A (DBQ, /7) — 25%; Section II Part B (LEQ, best of 3 choices, /6) — 15%.'),
        ('AP World History: Modern',
         'Same four-section structure as APUSH with identical weights (MCQ 40%, SAQ 20%, DBQ 25%, LEQ 15%). '
         'MCQ on this form is /55.'),
    ]
    for title, text in src_items:
        story.append(Paragraph(f"<b>{title}.</b> {text}", small))
        story.append(Spacer(1, 2))

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        '<b>Cut points (approximate, published).</b> Exact composite cut scores vary slightly '
        'by form year; values used here are widely referenced mid-range estimates. '
        'APHG: 5 ≥ 70, 4 ≥ 58, 3 ≥ 48, 2 ≥ 39. APUSH: 5 ≥ 75, 4 ≥ 62, 3 ≥ 48, 2 ≥ 34. '
        'APWH: 5 ≥ 73, 4 ≥ 58, 3 ≥ 42, 2 ≥ 27.', small))
    story.append(Paragraph(
        '<b>FRQ data sources.</b> APHG and APUSH FRQ totals come from the <i>APFRQ scores.pdf</i> '
        'master summary (the audit-stabilised final after multi-run averaging). '
        'APWH FRQ totals come from the user-designated authoritative batch '
        '<i>batch_20260417-094322-aa44c4 (1).csv</i>. Stella Cole\'s APWH FRQ (17/22) '
        'is carried from the earlier batch because she did not appear in the re-grade CSV but did sit the MCQ. '
        'Per-section SAQ/DBQ/LEQ breakdowns are reconstructed from the batch_results JSON '
        'using College Board counting rules (SAQ = Q1+Q2+best(Q3,Q4); LEQ = best of 3 choices).', small))
    story.append(Paragraph(
        '<b>MCQ data sources.</b> MCQ scores are pulled from the per-subject AP Classroom '
        '"Unit 0 Course Guide" HTML exports — each student\'s earned total out of the form\'s MCQ max.', small))

    doc.build(story)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    out_dir = Path(os.path.expanduser('~/Downloads'))
    out_dir.mkdir(parents=True, exist_ok=True)
    results = run_all()
    csv_path = out_dir / 'ap_composite_scores.csv'
    pdf_path = out_dir / 'ap_composite_scores.pdf'
    write_csv(results, csv_path)
    write_pdf(results, pdf_path)

    # Also print a tidy per-subject summary to stdout
    def line(r: Result) -> str:
        sc = r.ap_score if r.ap_score is not None else ('—' if r.status == 'absent' else '?')
        comp = f"{r.composite_pct:.1f}%" if r.composite_pct is not None else '—'
        return f"  {r.name:28s} {r.status:10s} comp={comp:>7s}  AP={sc}"
    for subj in ('APHG', 'APUSH', 'APWH'):
        print(f"\n=== {SUBJECTS[subj]['full']} ===")
        rows = [r for r in results if r.subject == subj]
        rows.sort(key=lambda r: (-(r.composite_pct if r.composite_pct is not None else -1)))
        for r in rows:
            print(line(r))

    print(f"\nCSV:  {csv_path}")
    print(f"PDF:  {pdf_path}")

if __name__ == '__main__':
    main()
