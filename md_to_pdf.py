"""Convert the AP FRQ Justifications markdown to a single PDF in Downloads."""
from pathlib import Path
from markdown_pdf import MarkdownPdf, Section

SRC = Path("/Users/austinway/Downloads/AP FRQ Justifications.md")
OUT = Path("/Users/austinway/Downloads/APFRQ scores.pdf")

md_text = SRC.read_text()

pdf = MarkdownPdf(toc_level=3, optimize=True)

css = """
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10pt; line-height: 1.35; color: #222; }
h1 { font-size: 22pt; margin-top: 18pt; border-bottom: 2px solid #222; padding-bottom: 4pt; }
h2 { font-size: 16pt; margin-top: 14pt; border-bottom: 1px solid #888; padding-bottom: 3pt; }
h3 { font-size: 13pt; margin-top: 12pt; color: #1a3f8b; }
h4 { font-size: 11pt; margin-top: 9pt; color: #333; background: #f1f1f1; padding: 3pt 6pt; border-left: 3px solid #1a3f8b; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 9pt; }
th, td { border: 1px solid #bbb; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { background: #e6ebf5; }
blockquote { border-left: 3px solid #1a3f8b; background: #f8faff; margin: 6pt 0; padding: 4pt 10pt; font-style: italic; }
ul, ol { margin: 4pt 0 4pt 18pt; padding: 0; }
li { margin: 1pt 0; }
hr { border: none; border-top: 1px dashed #999; margin: 12pt 0; }
code { background: #f1f1f1; padding: 1pt 3pt; border-radius: 2pt; font-family: "Menlo", monospace; font-size: 9pt; }
"""

pdf.add_section(Section(md_text, toc=True), user_css=css)
pdf.meta["title"] = "AP FRQ Grading — Per-Point Justifications"
pdf.meta["author"] = "AP FRQ Grader"
pdf.save(str(OUT))
print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")
