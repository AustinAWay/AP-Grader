"""
Convert all scored sample response PDFs to markdown for each subject.
Reads from subjects/{slug}/scored_sample_responses_pdf/
Writes to subjects/{slug}/scored_sample_responses/
"""

import fitz
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBJECTS_DIR = os.path.join(BASE_DIR, "subjects")

SUBJECTS = [
    "apush", "apwh", "ap_euro", "ap_us_gov", "ap_comp_gov",
    "ap_english_lang", "ap_english_lit", "ap_art_history",
]


def convert_subject(subject):
    pdf_dir = os.path.join(SUBJECTS_DIR, subject, "scored_sample_responses_pdf")
    md_dir = os.path.join(SUBJECTS_DIR, subject, "scored_sample_responses")
    os.makedirs(md_dir, exist_ok=True)

    if not os.path.isdir(pdf_dir):
        print(f"  No PDF directory for {subject}, skipping")
        return 0

    converted = 0
    for pdf_file in sorted(os.listdir(pdf_dir)):
        if not pdf_file.endswith(".pdf"):
            continue

        name = pdf_file.replace(".pdf", "")
        md_path = os.path.join(md_dir, f"{name}.md")

        if os.path.exists(md_path) and os.path.getsize(md_path) > 100:
            converted += 1
            continue

        pdf_path = os.path.join(pdf_dir, pdf_file)
        try:
            doc = fitz.open(pdf_path)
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

            with open(md_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            converted += 1
            print(f"  Converted {name}")
        except Exception as e:
            print(f"  ERROR converting {name}: {e}")

    return converted


def main():
    subjects = sys.argv[1:] if len(sys.argv) > 1 else SUBJECTS
    total = 0

    for subject in subjects:
        print(f"\n{'='*50}")
        print(f"Converting PDFs for {subject}")
        print(f"{'='*50}")
        count = convert_subject(subject)
        total += count
        print(f"  {count} files for {subject}")

    print(f"\nTotal converted: {total}")


if __name__ == "__main__":
    main()
