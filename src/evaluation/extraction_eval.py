"""Measure how well the extractor turns chat text into an intent plus record fields.

    python -m src.evaluation.extraction_eval --provider fake            # offline baseline
    python -m src.evaluation.extraction_eval --provider gemini --repeats 3  # real model, uses GEMINI_API_KEY

Every call is appended to <out>/<run-id>.jsonl as it happens, and a summary is
written to <out>/<run-id>_summary.md. Nothing is edited by hand.
"""

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from src.dialogue import extractor, llm
from src.evaluation.scoring import score_case, signature

CASES_FILE = Path("tests/fixtures/extraction_cases.json")


def load_cases(path: Path = CASES_FILE):
    data = json.loads(path.read_text(encoding="utf-8"))
    return datetime.fromisoformat(data["now"]), data["cases"]


def git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def run_header(provider: str, run_id: str, repeats: int, n_cases: int, now: datetime) -> dict:
    header = {"run_id": run_id, "provider": provider, "repeats": repeats, "cases": n_cases,
              "clock_given_to_model": now.isoformat(), "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "python": platform.python_version(), "platform": platform.platform(), "git_commit": git_commit()}
    if provider == "gemini":
        header.update({k: v for k, v in llm.settings().items() if k != "provider"})
        header.update({"timeout_seconds": llm.TIMEOUT_SECONDS, "attempts_per_call": llm.ATTEMPTS})
    return header


def run(provider: str, cases, now: datetime, repeats: int, pace: float, log) -> list[dict]:
    rows = []
    for repeat in range(1, repeats + 1):
        for case in cases:
            started = time.perf_counter()
            result, error = None, None
            try:
                result = extractor.extract(case["text"], now, use_llm=(provider == "gemini"))
            except llm.LLMError as exc:
                code = getattr(exc.__cause__, "code", None)  # HTTP status, when the cause was an HTTP error
                error = f"{exc} (HTTP {code})" if code else str(exc)
            row = {"case": case["id"], "repeat": repeat, "text": case["text"], "result": result, "error": error,
                   "latency_s": round(time.perf_counter() - started, 3), **score_case(case, result)}
            rows.append(row)
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            if provider == "gemini":
                time.sleep(pace)
    return rows


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}% ({part}/{whole})" if whole else "n/a"


def summarise(rows: list[dict], cases: list[dict], repeats: int) -> dict:
    by_id = {c["id"]: c for c in cases}
    calls = len(rows)
    expected = sum(r["n_expected"] for r in rows)
    returned = sum(r["n_returned"] for r in rows)
    right = sum(len(r["right"]) for r in rows)
    latencies = sorted(r["latency_s"] for r in rows if r["error"] is None)
    sigs = defaultdict(set)
    for r in rows:
        sigs[r["case"]].add(signature(r["result"]))
    by_category = defaultdict(lambda: [0, 0, 0])  # calls, exact, intent ok
    for r in rows:
        stats = by_category[by_id[r["case"]]["category"]]
        stats[0] += 1
        stats[1] += r["exact"]
        stats[2] += r["intent_ok"]
    return {
        "calls": calls, "failed_calls": sum(r["error"] is not None for r in rows),
        "intent_correct": sum(r["intent_ok"] for r in rows),
        "fields_expected": expected, "fields_returned": returned, "fields_right": right,
        "fields_wrong": sum(len(r["wrong"]) for r in rows),
        "fields_missed": sum(len(r["missed"]) for r in rows),
        "fields_unsupported": sum(len(r["unsupported"]) for r in rows),
        "exact": sum(r["exact"] for r in rows),
        "consistent_cases": sum(len(s) == 1 and None not in s for s in sigs.values()),
        "cases": len(cases), "repeats": repeats,
        "latency": {"median": statistics.median(latencies), "p95": latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))],
                    "max": latencies[-1]} if latencies else None,
        "by_category": dict(by_category),
    }


def render(header: dict, s: dict, rows: list[dict], cases: list[dict]) -> str:
    out = [f"# Extraction evaluation: {header['run_id']}", "",
           "Measures the extractor only: chat text in, intent and fields out. It does not run the rules or the backend.", "",
           "## Settings", "", "| Item | Value |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in header.items() if k != "run_id"]
    out += ["", "## Results", "", "| Metric | Result |", "|---|---|",
            f"| Calls | {s['calls']} ({s['cases']} cases x {s['repeats']} repeats) |",
            f"| Calls that failed (no usable answer) | {pct(s['failed_calls'], s['calls'])} |",
            f"| Intent correct | {pct(s['intent_correct'], s['calls'])} |",
            f"| Whole extraction exactly right | {pct(s['exact'], s['calls'])} |",
            f"| Field recall (stated values found with the right value) | {pct(s['fields_right'], s['fields_expected'])} |",
            f"| Field precision (returned values that are right) | {pct(s['fields_right'], s['fields_returned'])} |",
            f"| Wrong values | {s['fields_wrong']} |", f"| Stated values missed | {s['fields_missed']} |",
            f"| Unsupported fields (returned but not stated) | {s['fields_unsupported']} |"]
    if s["repeats"] > 1:
        out.append(f"| Identical answer on every repeat | {pct(s['consistent_cases'], s['cases'])} of cases |")
    if s["latency"] and header["provider"] == "gemini":
        lat = s["latency"]
        out.append(f"| Latency per call (median / p95 / max) | {lat['median']:.2f} s / {lat['p95']:.2f} s / {lat['max']:.2f} s |")
    out += ["", "## By category", "", "| Category | Calls | Exactly right | Intent correct |", "|---|---|---|---|"]
    out += [f"| {name} | {c} | {pct(e, c)} | {pct(i, c)} |" for name, (c, e, i) in sorted(s["by_category"].items())]
    out += ["", "## Every mismatch", ""]
    by_id = {c["id"]: c for c in cases}
    shown = set()
    for r in rows:
        if r["exact"] or r["case"] in shown:
            continue
        shown.add(r["case"])
        case = by_id[r["case"]]
        problems = [f"intent expected `{case['intent']}`, got `{(r['result'] or {}).get('intent')}`"] if not r["intent_ok"] else []
        problems += [f"{k}: {v}" for k, v in (("wrong", r["wrong"]), ("missed", r["missed"]), ("unsupported", r["unsupported"])) if v]
        problems += ["point reference differs"] if not r["ref_ok"] else []
        problems += ["no reviewer note returned"] if not r["note_ok"] else []
        out += [f"- **{case['id']}** ({case['category']}, repeat {r['repeat']}): \"{case['text']}\"",
                f"  - {'; '.join(problems)}",
                f"  - got: `{json.dumps(r['result'], ensure_ascii=False)}`" if r["result"] else f"  - error: {r['error']}"]
    if not shown:
        out.append("None.")
    out += ["", "## How to read this", "",
            "- Latency is the whole call as the chat sees it: network time plus any retries (up to 3 attempts).",
            "- Token use is not measured: the client does not expose it.",
            "- 'Unsupported' counts any field the user did not state. The prompt tells the model never to guess, so inferring `WGS84` from 'N' and 'E' counts against it.",
            "- Text is compared ignoring case; a changed point ID (for example `P91` for `P-91`) is an error; numbers and times are compared by value.",
            "- Cases are in `tests/fixtures/extraction_cases.json`; the raw per-call log is next to this file."]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--provider", choices=["fake", "gemini"], required=True)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--pace", type=float, default=0.5, help="seconds to wait between Gemini calls")
    parser.add_argument("--limit", type=int, help="only the first N cases (for a quick check)")
    parser.add_argument("--run-id")
    parser.add_argument("--out", default="evidence/extraction_eval")
    args = parser.parse_args(argv)

    now, cases = load_cases()
    cases = cases[:args.limit] if args.limit else cases
    if args.provider == "gemini":
        llm.load_env()
        if not os.environ.get("GEMINI_API_KEY"):
            print("GEMINI_API_KEY is not set (put it in .env).", file=sys.stderr)
            return 2
    run_id = args.run_id or f"{args.provider}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    header = run_header(args.provider, run_id, args.repeats, len(cases), now)
    with open(out_dir / f"{run_id}.jsonl", "w", encoding="utf-8") as log:
        log.write(json.dumps({"header": header}) + "\n")
        rows = run(args.provider, cases, now, args.repeats, args.pace, log)
    summary = summarise(rows, cases, args.repeats)
    (out_dir / f"{run_id}_summary.md").write_text(render(header, summary, rows, cases), encoding="utf-8")
    print(f"{run_id}: exact {pct(summary['exact'], summary['calls'])}, intent {pct(summary['intent_correct'], summary['calls'])}, "
          f"failed calls {summary['failed_calls']} -> {out_dir / (run_id + '_summary.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
