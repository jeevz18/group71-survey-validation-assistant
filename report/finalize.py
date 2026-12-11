"""Put the Microsoft Stream link and the four video timestamps into the submission files.

Run once the edited video is on Stream (and playback has been checked with a
faculty-access account):

    python report/finalize.py --stream "https://<tenant>.sharepoint.com/..." \\
        --times 00:00-04:30 04:30-09:10 09:10-13:40 13:40-18:00

--times are member 1 (Sai), 2 (Jeevitha), 3 (Dayashri), 4 (Spoorthy), as mm:ss-mm:ss.

It fills STREAM_LINK.txt, report/REPORT.md and CONTRIBUTIONS.md, sets the
report date, and lists any "[TO FILL" left. Then build the PDF with
python report/build_pdf.py, commit, push, and tag assignment-1.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "report" / "REPORT.md"
CONTRIB = ROOT / "CONTRIBUTIONS.md"
STREAM = ROOT / "STREAM_LINK.txt"

LINK_PLACEHOLDER = "**[TO FILL: Stream link]**"
TIME_PLACEHOLDER = "**[TO FILL: mm:ss–mm:ss]**"
TIME_RE = re.compile(r"^(\d{1,2}):([0-5]\d)[-–](\d{1,2}):([0-5]\d)$")


def parse_times(values: list[str]) -> list[str]:
    if len(values) != 4:
        sys.exit("--times needs exactly four ranges: member 1, 2, 3, 4.")
    out, last_end = [], -1
    for i, v in enumerate(values, 1):
        m = TIME_RE.match(v.strip())
        if not m:
            sys.exit(f"Member {i}: '{v}' is not mm:ss-mm:ss.")
        a = int(m[1]) * 60 + int(m[2])
        b = int(m[3]) * 60 + int(m[4])
        if b <= a:
            sys.exit(f"Member {i}: the end {v} is not after the start.")
        if a < last_end:
            print(f"Note: member {i} starts before member {i - 1} ends.")
        last_end = b
        out.append(f"{m[1]}:{m[2]}–{m[3]}:{m[4]}")
    if last_end > 20 * 60:
        print("WARNING: the last part ends after 20:00; the brief asks for 12 to 20 minutes.")
    if last_end < 12 * 60:
        print("WARNING: the last part ends before 12:00; the brief asks for 12 to 20 minutes.")
    return out


def fill_matrix(text: str, times: list[str]) -> tuple[str, int]:
    """Replace the timestamp placeholder in the matrix rows '| 1: ...', '| 2: ...'."""
    count = 0
    lines = text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        m = re.match(r"\| ([1-4]): ", line)
        if m and TIME_PLACEHOLDER in line:
            lines[idx] = line.replace(TIME_PLACEHOLDER, times[int(m[1]) - 1], 1)
            count += 1
    return "".join(lines), count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stream", required=True, help="the Microsoft Stream URL")
    ap.add_argument("--times", nargs=4, required=True, metavar="MM:SS-MM:SS")
    ap.add_argument("--date", default=dt.date.today().strftime("%d %B %Y").lstrip("0"),
                    help="report date (default: today)")
    args = ap.parse_args()

    url = args.stream.strip()
    if not url.startswith("https://"):
        sys.exit("The Stream link should start with https://")
    times = parse_times(args.times)

    # STREAM_LINK.txt: the last line is the URL.
    s = STREAM.read_text(encoding="utf-8")
    s = s.replace("TO FILL: Stream URL", url) if "TO FILL: Stream URL" in s else s
    if url not in s:
        lines = s.rstrip("\n").splitlines()
        lines[-1] = url
        s = "\n".join(lines)
    STREAM.write_text(s.rstrip("\n") + "\n", encoding="utf-8")
    print(f"STREAM_LINK.txt   link set")

    for path in (REPORT, CONTRIB):
        t = path.read_text(encoding="utf-8")
        links = t.count(LINK_PLACEHOLDER)
        t = t.replace(LINK_PLACEHOLDER, url)
        t, n = fill_matrix(t, times)
        if path == REPORT:
            t = re.sub(r"- \*\*Draft of:\*\* .*", f"- **Date:** {args.date}", t, count=1)
        path.write_text(t, encoding="utf-8")
        print(f"{path.relative_to(ROOT)}   link x{links}, timestamps x{n}")

    left = []
    for path in (REPORT, CONTRIB):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "[TO FILL" in line and not (path == REPORT and n < 25):
                left.append(f"  {path.relative_to(ROOT)}:{n}: {line.strip()[:100]}")
    if left:
        print(f"\nStill to fill ({len(left)}):")
        print("\n".join(left))
    else:
        print("\nNo placeholders left.")
    print("\nNext: python report/build_pdf.py, then commit, push and tag assignment-1.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
