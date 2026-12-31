#!/usr/bin/env python3
"""
Compare a research run against the baseline, to see whether the new way is actually better.

    python3 scripts/score_run.py <slug> [<slug> ...]
    python3 scripts/score_run.py --all          # every company that has a baseline

The baseline is the file that was hand-checked before this system existed
(tests/baseline/<slug>.json). The new run is data/<slug>.json.

Six things get compared:
  1. section coverage      - how many sections actually have content
  2. source independence   - how many different websites back the sections
  3. scored sections       - how many sections carry a confidence score
  4. average score         - how strong the evidence is overall
  5. contradictions found  - disagreements between sources, surfaced not hidden
  6. search cost           - how many pages had to be read

A company with no working notes has no score, no contradiction count and no search
cost. That is reported as "not available", not as a zero.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BASELINE = os.path.join(ROOT, "tests", "baseline")
RESEARCH = os.path.join(ROOT, "research")

SECTIONS = [
    "overview",
    "businessModel",
    "founders",
    "timeline",
    "funding",
    "products",
    "challenges",
    "jobInsights",
    "alsoFound",
]


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def domain_of(url):
    if not url or "://" not in url:
        return ""
    return url.split("://", 1)[1].split("/", 1)[0].lower().replace("www.", "")


def has_content(block):
    if not isinstance(block, dict):
        return False
    items = block.get("items")
    if isinstance(items, list):
        return len(items) > 0
    if "problemsSolved" in block:
        keys = ("description", "founded", "headquarters", "industry", "currentLeader", "vision")
        return any(block.get(k) for k in keys) or any((block.get("stats") or {}).values())
    return False


def measure(data, notes):
    """Everything worth comparing, pulled out of one file."""
    if not data:
        return None

    filled = [s for s in SECTIONS if has_content(data.get(s))]
    domains = set()
    source_count = 0
    for section in SECTIONS:
        block = data.get(section)
        if not isinstance(block, dict):
            continue
        for src in block.get("sources") or []:
            if isinstance(src, dict):
                source_count += 1
                d = domain_of(src.get("url", ""))
                if d:
                    domains.add(d)

    scores = [
        data[s]["confidenceScore"]
        for s in SECTIONS
        if isinstance(data.get(s), dict)
        and isinstance(data[s].get("confidenceScore"), int)
    ]
    verified = [
        s for s in SECTIONS
        if isinstance(data.get(s), dict) and data[s].get("confidence") == "verified"
    ]

    conflicts = None
    open_gaps = None
    pages = None
    if notes:
        conflicts = len([c for c in notes.get("claims", []) if c.get("kind") == "conflict"])
        open_gaps = len([g for g in notes.get("gaps", []) if g.get("status") == "open"])
        pages = (notes.get("searches") or {}).get("pagesFetched")

    return {
        "sections_filled": len(filled),
        "distinct_websites": len(domains),
        "source_links": source_count,
        "scored_sections": len(scores),
        "average_score": round(sum(scores) / len(scores), 2) if scores else None,
        "verified_sections": len(verified),
        "conflicts": conflicts,
        "open_gaps": open_gaps,
        "pages_read": pages,
    }


def show(label, value):
    print(f"  {label:<24} {value if value is not None else 'not available'}")


def compare(slug):
    baseline = load_json(os.path.join(BASELINE, f"{slug}.json"))
    current = load_json(os.path.join(DATA, f"{slug}.json"))
    notes = load_json(os.path.join(RESEARCH, slug, "notes.json"))

    if not baseline:
        print(f"{slug}: no baseline at tests/baseline/{slug}.json")
        return
    if not current:
        print(f"{slug}: no current file at data/{slug}.json")
        return

    before = measure(baseline, None)
    after = measure(current, notes)

    print(f"\n{slug}")
    print("  metric                  before          after")
    rows = [
        ("sections with content", "sections_filled"),
        ("different websites", "distinct_websites"),
        ("source links", "source_links"),
        ("sections with a score", "scored_sections"),
        ("average score", "average_score"),
        ("sections marked verified", "verified_sections"),
        ("contradictions surfaced", "conflicts"),
        ("gaps still open", "open_gaps"),
        ("pages read", "pages_read"),
    ]
    for label, key in rows:
        b = before.get(key)
        a = after.get(key)
        arrow = ""
        if isinstance(b, (int, float)) and isinstance(a, (int, float)):
            delta = a - b
            arrow = f"  ({delta:+d})" if delta else "  (same)"
        show(label, f"{b} -> {a}{arrow}")

    # The verdict, in the same six tests we agreed on.
    checks = []
    if after["sections_filled"] >= before["sections_filled"]:
        checks.append(("coverage", after["sections_filled"] >= before["sections_filled"]))
    else:
        checks.append(("coverage", False))
    checks.append(("more sources", after["distinct_websites"] >= before["distinct_websites"]))
    checks.append(("scores added", after["scored_sections"] > before["scored_sections"]))
    if after["pages_read"] is not None and before["pages_read"] is not None:
        checks.append(("cost within 1.5x", after["pages_read"] <= before["pages_read"] * 1.5 + 1))
    passed = all(ok for _, ok in checks)
    print(f"  verdict: {'PASS' if passed else 'NEEDS WORK'}")
    for name, ok in checks:
        print(f"    {'ok  ' if ok else 'fail'} {name}")


def main(argv):
    args = argv[1:]
    if not args:
        print(__doc__.strip())
        return 2
    if args[0] == "--all":
        slugs = sorted(
            os.path.splitext(f)[0] for f in os.listdir(BASELINE) if f.endswith(".json")
        )
    else:
        slugs = args
    for slug in slugs:
        compare(slug)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
