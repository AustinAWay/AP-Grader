"""
Build sample_index.json for each subject from the markdown files.
Extracts metadata: filename, year, set, question, question_type, units, concepts.
"""

import json
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBJECTS_DIR = os.path.join(BASE_DIR, "subjects")


def extract_concepts(text, max_concepts=6):
    """Extract key concept phrases from the markdown text."""
    concepts = []
    text_lower = text.lower()
    for pattern in [
        r'(?:describe|explain|identify|define)\s+(.{15,80}?)(?:\.|$)',
        r'(?:how|why)\s+(.{15,80}?)(?:\.|$)',
    ]:
        for m in re.finditer(pattern, text_lower):
            phrase = m.group(1).strip()
            if len(phrase) > 15 and phrase not in concepts:
                concepts.append(phrase)
                if len(concepts) >= max_concepts:
                    return concepts
    return concepts


def parse_filename(fname):
    """Parse year, set, question from a filename like 2023_set1_saq2.md."""
    name = fname.replace(".md", "")
    parts = name.split("_")

    year = int(parts[0]) if parts[0].isdigit() else None
    set_num = None
    question = None

    for p in parts[1:]:
        if p.startswith("set"):
            set_num = int(p.replace("set", ""))
        else:
            question = p

    return year, set_num, question


HISTORY_QUESTION_TYPES = {
    "saq1": "saq_stimulus",
    "saq2": "saq_stimulus",
    "saq3": "saq_no_stimulus",
    "saq4": "saq_no_stimulus",
    "dbq": "dbq",
    "leq2": "leq",
    "leq3": "leq",
    "leq4": "leq",
}

GOV_QUESTION_TYPES = {
    "q1": "concept_application",
    "q2": "quantitative_analysis",
    "q3": "scotus_comparison",
    "q4": "argument_essay",
}

COMP_GOV_QUESTION_TYPES = {
    "q1": "conceptual_analysis",
    "q2": "quantitative_analysis",
    "q3": "comparative_analysis",
    "q4": "argument_essay",
}

ENGLISH_LANG_QUESTION_TYPES = {
    "q1": "synthesis",
    "q2": "rhetorical_analysis",
    "q3": "argument",
}

ENGLISH_LIT_QUESTION_TYPES = {
    "q1": "poetry_analysis",
    "q2": "prose_analysis",
    "q3": "literary_argument",
}

ART_HISTORY_QUESTION_TYPES = {
    "q1": "comparison",
    "q2": "visual_contextual_analysis",
    "q3": "visual_analysis",
    "q4": "contextual_analysis",
    "q5": "attribution",
    "q6": "continuity_change",
}

APUSH_UNIT_KEYWORDS = {
    1: ["columbian exchange", "native", "indigenous", "1491", "pre-contact"],
    2: ["colonial", "colony", "colonies", "jamestown", "plymouth", "puritan", "mercantilism"],
    3: ["revolution", "independence", "declaration", "constitution", "founding", "federalist"],
    4: ["democracy", "jackson", "manifest destiny", "reform", "abolition", "market revolution"],
    5: ["civil war", "reconstruction", "slavery", "secession", "confederate", "emancipation"],
    6: ["gilded age", "industrialization", "immigration", "urbanization", "labor", "railroad"],
    7: ["progressive", "world war", "great depression", "new deal", "wwi", "wwii", "roaring"],
    8: ["cold war", "civil rights", "vietnam", "containment", "great society", "counterculture"],
    9: ["globalization", "reagan", "conservative", "terrorism", "technology", "post-cold war"],
}

APWH_UNIT_KEYWORDS = {
    1: ["song", "mongol", "dar al-islam", "silk road", "1200", "tang", "byzantine"],
    2: ["exploration", "columbian exchange", "maritime", "atlantic", "trading post", "1450"],
    3: ["empire", "ottoman", "mughal", "safavid", "qing", "tokugawa", "absolutism"],
    4: ["enlightenment", "revolution", "atlantic revolution", "haitian", "industrial"],
    5: ["imperialism", "nationalism", "scramble for africa", "meiji", "opium war"],
    6: ["world war", "wwi", "wwii", "russian revolution", "great depression", "genocide"],
    7: ["cold war", "decolonization", "non-aligned", "proxy war", "communist"],
    8: ["globalization", "technology", "environment", "migration", "human rights"],
    9: ["continuity", "change", "causation", "comparison", "contextualization"],
}

AP_EURO_UNIT_KEYWORDS = {
    1: ["renaissance", "humanism", "printing press", "italian city-states", "patronage"],
    2: ["reformation", "protestant", "catholic", "counter-reformation", "thirty years"],
    3: ["absolutism", "constitutionalism", "louis xiv", "parliament", "scientific revolution"],
    4: ["enlightenment", "french revolution", "napoleon", "philosophe", "natural rights"],
    5: ["industrial", "congress of vienna", "nationalism", "liberalism", "conservatism"],
    6: ["imperialism", "unification", "realpolitik", "bismarck", "scramble"],
    7: ["world war", "wwi", "russian revolution", "totalitarianism", "fascism", "wwii"],
    8: ["cold war", "decolonization", "european union", "welfare state", "iron curtain"],
    9: ["globalization", "european integration", "immigration", "technology", "environment"],
}

AP_US_GOV_UNIT_KEYWORDS = {
    1: ["constitution", "federalism", "separation of powers", "checks and balances", "amendment"],
    2: ["congress", "presidency", "bureaucracy", "courts", "judicial review", "executive"],
    3: ["civil liberties", "civil rights", "bill of rights", "due process", "equal protection"],
    4: ["political ideology", "party", "election", "voting", "media", "interest group"],
    5: ["policy", "social policy", "economic policy", "fiscal", "budget"],
}

AP_COMP_GOV_UNIT_KEYWORDS = {
    1: ["sovereignty", "legitimacy", "regime", "state", "nation", "government type"],
    2: ["political institution", "executive", "legislature", "judiciary", "bureaucracy"],
    3: ["political culture", "participation", "civil society", "media", "election"],
    4: ["party system", "electoral system", "interest group", "social movement"],
    5: ["policy", "economic", "social", "supranational", "globalization"],
}


def get_units(text, unit_keywords):
    text_lower = text.lower()
    matched = []
    for unit, keywords in unit_keywords.items():
        for kw in keywords:
            if kw in text_lower:
                if unit not in matched:
                    matched.append(unit)
                break
    return sorted(matched)[:3]


def build_subject_index(subject):
    md_dir = os.path.join(SUBJECTS_DIR, subject, "scored_sample_responses")
    if not os.path.isdir(md_dir):
        print(f"  No markdown directory for {subject}")
        return []

    index = []
    for fname in sorted(os.listdir(md_dir)):
        if not fname.endswith(".md"):
            continue

        year, set_num, question = parse_filename(fname)
        if not year or not question:
            continue

        md_path = os.path.join(md_dir, fname)
        with open(md_path, "r", encoding="utf-8") as f:
            text = f.read()[:5000]

        entry = {
            "filename": fname,
            "year": year,
            "question": question,
        }
        if set_num:
            entry["set"] = set_num

        if subject in ("apush", "apwh", "ap_euro"):
            entry["question_type"] = HISTORY_QUESTION_TYPES.get(question, "unknown")
            kw_map = {
                "apush": APUSH_UNIT_KEYWORDS,
                "apwh": APWH_UNIT_KEYWORDS,
                "ap_euro": AP_EURO_UNIT_KEYWORDS,
            }[subject]
            entry["units"] = get_units(text, kw_map)
        elif subject == "ap_us_gov":
            entry["question_type"] = GOV_QUESTION_TYPES.get(question, "unknown")
            entry["units"] = get_units(text, AP_US_GOV_UNIT_KEYWORDS)
        elif subject == "ap_comp_gov":
            entry["question_type"] = COMP_GOV_QUESTION_TYPES.get(question, "unknown")
            entry["units"] = get_units(text, AP_COMP_GOV_UNIT_KEYWORDS)
        elif subject == "ap_english_lang":
            entry["question_type"] = ENGLISH_LANG_QUESTION_TYPES.get(question, "unknown")
        elif subject == "ap_english_lit":
            entry["question_type"] = ENGLISH_LIT_QUESTION_TYPES.get(question, "unknown")
        elif subject == "ap_art_history":
            entry["question_type"] = ART_HISTORY_QUESTION_TYPES.get(question, "unknown")

        entry["concepts"] = extract_concepts(text)
        index.append(entry)

    return index


def main():
    subjects = sys.argv[1:] if len(sys.argv) > 1 else [
        "apush", "apwh", "ap_euro", "ap_us_gov", "ap_comp_gov",
        "ap_english_lang", "ap_english_lit", "ap_art_history",
    ]

    for subject in subjects:
        print(f"Building index for {subject}...")
        index = build_subject_index(subject)
        if index:
            out_path = os.path.join(SUBJECTS_DIR, subject, "sample_index.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(index, f, indent=2, ensure_ascii=False)
            print(f"  Wrote {len(index)} entries to {out_path}")
        else:
            print(f"  No entries found for {subject}")


if __name__ == "__main__":
    main()
