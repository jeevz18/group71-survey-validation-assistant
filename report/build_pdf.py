"""Build report/Group_71_A1_PhaseI_Report.pdf from report/REPORT.md.

Needs only Python, the `markdown` package and Google Chrome or Microsoft Edge
(no Node, pandoc or LaTeX). The Mermaid diagrams are drawn by mermaid.js inside
the browser, so the first build needs an internet connection.

    pip install -r report/requirements-report.txt
    python report/build_pdf.py              # writes report/Group_71_A1_PhaseI_Report.pdf
    python report/build_pdf.py --out draft.pdf

It also writes report/report.html, which you can open and print by hand
(Ctrl+P, "Save as PDF") if the automatic print does not work on your machine.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

REPORT_DIR = Path(__file__).resolve().parent
SOURCE = REPORT_DIR / "REPORT.md"
HTML_OUT = REPORT_DIR / "report.html"
PDF_OUT = REPORT_DIR / "Group_71_A1_PhaseI_Report.pdf"
MERMAID_JS = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "microsoft-edge",
]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt;
       line-height: 1.45; color: #1d1d1d; max-width: 180mm; margin: 0 auto; }
h1 { font-size: 22pt; color: #1f3864; border-bottom: 2px solid #4472c4; padding-bottom: 4px; }
h2 { font-size: 15pt; color: #1f3864; margin-top: 22px; border-bottom: 1px solid #b4c6e7;
     break-after: avoid; }
h3 { font-size: 12.5pt; color: #2f5496; break-after: avoid; }
h4 { font-size: 11pt; color: #2f5496; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9pt; }
th, td { border: 1px solid #b4c6e7; padding: 4px 6px; vertical-align: top; text-align: left; }
th { background: #d9e2f3; }
tr { break-inside: avoid; }
code { font-family: Consolas, "Courier New", monospace; font-size: 9pt;
       background: #f3f3f3; padding: 0 2px; }
pre { background: #f6f8fa; border: 1px solid #e1e4e8; padding: 8px; font-size: 8.5pt;
      white-space: pre-wrap; word-wrap: break-word; }
pre code { background: none; padding: 0; }
pre.mermaid { background: none; border: none; text-align: center; break-inside: avoid; }
pre.mermaid svg { max-width: 100% !important; max-height: 215mm; height: auto; }
pre.mermaid + p { break-before: avoid; }
img { max-width: 100%; display: block; margin: 8px auto; border: 1px solid #ddd;
      break-inside: avoid; }
p > em:only-child { color: #444; }
a { color: #2f5496; word-break: break-all; hyphens: none; }
p, li { overflow-wrap: anywhere; }
.toc { border: 1px solid #b4c6e7; padding: 6px 14px; margin: 10px 0 18px; font-size: 10pt; }
.toc ul { list-style: none; padding-left: 14px; }
.todo { background: #fff2cc; }
"""


def to_html(md_text: str) -> str:
    # Drop the maintainers' comment block at the top of REPORT.md.
    md_text = re.sub(r"\A\s*<!--.*?-->\s*", "", md_text, flags=re.S)
    # Make bare web addresses real links. Otherwise the PDF holds them as plain text,
    # and PDF viewers that guess links drop the hyphen where a long address wraps.
    md_text = re.sub(
        r"(?<![(<`\"=])(https?://[^\s<>()`|*]+?)(?=[.,;:]?(?:\s|$|\||\*|\)))",
        r"<\1>",
        md_text,
    )
    body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "toc", "sane_lists", "attr_list"],
        extension_configs={"toc": {"toc_depth": "2-3", "title": "Contents"}},
        output_format="html5",
    )
    # Mermaid blocks: <pre><code class="language-mermaid">...</code></pre> -> <pre class="mermaid">
    body = re.sub(
        r'<pre><code class="language-mermaid">(.*?)</code></pre>',
        r'<pre class="mermaid">\1</pre>',
        body,
        flags=re.S,
    )
    # Contents after the cover page (the first page break).
    toc = markdown.Markdown(
        extensions=["toc"], extension_configs={"toc": {"toc_depth": "2-2"}}
    )
    toc.convert(md_text)
    toc_html = f'<div class="toc"><strong>Contents</strong>{toc.toc}</div>'
    marker = '<div style="page-break-after: always;"></div>'
    if marker in body:
        body = body.replace(marker, marker + toc_html + marker, 1)
    else:
        body = toc_html + body
    # Highlight anything still to fill, so it cannot be missed in a draft.
    body = re.sub(r"(\[TO FILL[^\]]*\])", r'<span class="todo">\1</span>', body)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Geospatial Land-Survey Field-Record Validation Assistant: Group 71, Assignment 1 Phase I Report</title>
<style>{CSS}</style>
<script src="{MERMAID_JS}"></script>
</head><body>
{body}
<script>
  mermaid.initialize({{ startOnLoad: false, theme: "default", securityLevel: "loose",
                        flowchart: {{ useMaxWidth: true }} }});
  mermaid.run({{ querySelector: "pre.mermaid" }})
    .catch(e => {{ console.error(e); }});
</script>
</body></html>
"""


def find_browser() -> str | None:
    for b in BROWSERS:
        if os.path.isabs(b) and Path(b).exists():
            return b
        if not os.path.isabs(b) and shutil.which(b):
            return shutil.which(b)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=PDF_OUT, help="PDF to write")
    args = ap.parse_args()

    md_text = SOURCE.read_text(encoding="utf-8")
    remaining = [
        f"  line {n}: {line.strip()[:110]}"
        for n, line in enumerate(md_text.splitlines(), 1)
        if "[TO FILL" in line and n > 25  # skip the instructions in the top comment
    ]
    HTML_OUT.write_text(to_html(md_text), encoding="utf-8")
    print(f"HTML written: {HTML_OUT}")

    browser = find_browser()
    if not browser:
        print("No Chrome or Edge found. Open report/report.html and print it to PDF.")
        return 1
    out = args.out.resolve()
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=30000",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={out}",
            HTML_OUT.as_uri(),
        ]
        subprocess.run(cmd, check=False, capture_output=True, timeout=180)
    if not out.exists() or out.stat().st_size == 0:
        print("The browser did not write the PDF. Open report/report.html and print it to PDF.")
        return 1
    print(f"PDF written:  {out} ({out.stat().st_size // 1024} KB)")
    if remaining:
        print(f"\nWARNING: {len(remaining)} '[TO FILL' placeholder(s) are still in REPORT.md "
              "(highlighted yellow in the PDF):")
        print("\n".join(remaining))
    return 0


if __name__ == "__main__":
    sys.exit(main())
