#!/usr/bin/env python3
"""
Check a company file against the schema, the source rules, and the confidence rubric.

    python3 scripts/check_company.py <slug>       # one company
    python3 scripts/check_company.py --all        # every company in data/
    python3 scripts/check_company.py --backfill   # add an estimated score to files that lack one

What it checks:
  - the file has every section the viewer expects
  - every section has a confidence label and a sources list
  - no banned source (Wikipedia) is cited
  - "verified" really has what it needs behind it
  - the confidence score agrees with the verified/reported label
  - when working notes exist: every fact points at a page that was actually opened,
    and the score in the file matches the score the evidence supports
"""

import json
import os
import sys
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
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

REQUIRED_SECTIONS = [s for s in SECTIONS if s != "alsoFound"]

BANNED_DOMAINS = [
    "wikipedia.org",
    "wikimedia.org",
    "wikiwand.com",
]

STALE_DAYS = 548  # roughly 18 months

# Sections where the numbers go stale, so a fresh source matters.
POINT_IN_TIME_SECTIONS = {"funding"}

# Domain patterns for working out what kind of source a link is.
SOURCE_PATTERNS = [
    ("data-provider", ["crunchbase.com", "tracxn.com", "pitchbook.com", "dealroom.co", "cbinsights.com"]),
    ("review-site", ["glassdoor.com", "ambitionbox.com", "blind.com", "indeed.com", "levels.fyi", "comparably.com"]),
    ("journalism", ["reuters.com", "bloomberg.com", "techcrunch.com", "theinformation.com", "fortune.com",
                    "forbes.com", "wsj.com", "nytimes.com", "businessinsider.com", "cnbc.com", "bbc.com",
                    "thehindu.com", "indianexpress.com", "economictimes.indiatimes.com", "inc42.com", "yourstory.com",
                    "variety.com", "hollywoodreporter.com", "gamedeveloper.com", "pymnts.com", "coindesk.com",
                    "bafta.org", "theregister.com", "guinnessworldrecords.com", "finsmes.com", "youtube.com"]),
]


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{path}: invalid JSON ({exc})")


def domain_of(url):
    if not url or "://" not in url:
        return ""
    return url.split("://", 1)[1].split("/", 1)[0].lower().replace("www.", "")


def is_banned(url):
    d = domain_of(url)
    return any(d == bad or d.endswith("." + bad) for bad in BANNED_DOMAINS)


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def company_tokens(company):
    """Words in the company name, used to spot the company's own website."""
    cleaned = "".join(c if c.isalnum() else " " for c in (company or "").lower())
    return [t for t in cleaned.split() if len(t) > 3]


def classify_source(url, tokens):
    """Work out what kind of source a link is, from its domain."""
    domain = domain_of(url)
    if not domain:
        return "other"
    for kind, patterns in SOURCE_PATTERNS:
        if any(domain == p or domain.endswith("." + p) for p in patterns):
            return kind
    if domain.endswith(".gov"):
        return "primary"
    if any(token in domain for token in tokens):
        return "primary"
    return "other"


def section_is_empty(block):
    """True when a section has no content worth showing."""
    if not isinstance(block, dict):
        return True
    items = block.get("items")
    if isinstance(items, list):
        return len(items) == 0
    if "problemsSolved" in block:
        keys = ("description", "founded", "headquarters", "industry", "currentLeader", "vision")
        has_top = any(block.get(k) for k in keys)
        has_stats = any((block.get("stats") or {}).values())
        return not has_top and not has_stats
    return False


def independent_sources(source_ids, sources_by_id):
    """Sources that count on their own: not derived from another source, not from the same
    publisher, and actually opened. A page that could only be seen as a search snippet
    is not evidence."""
    seen_urls = set()
    seen_domains = set()
    independent = []
    for sid in source_ids:
        src = sources_by_id.get(sid)
        if not src or src.get("derivedFrom"):
            continue
        if src.get("read") == "snippet":
            continue
        url = src.get("url", "")
        domain = domain_of(url)
        if url in seen_urls or domain in seen_domains:
            continue
        seen_urls.add(url)
        seen_domains.add(domain)
        independent.append(src)
    return independent


def evidence_score(claim, sources_by_id, today):
    """The rubric, applied to one claim. Returns a score 1-5."""
    kind = claim.get("kind", "fact")
    if kind == "conflict":
        return 2
    if kind == "inference":
        return 2

    srcs = independent_sources(claim.get("sourceIds", []), sources_by_id)
    if not srcs:
        # No source at all is weaker than a source that could not be opened.
        return 1 if not claim.get("sourceIds") else 2

    has_primary = any(s.get("type") == "primary" for s in srcs)

    stale = False
    if claim.get("pointInTime") or claim.get("section") in POINT_IN_TIME_SECTIONS:
        dates = [d for d in (parse_date(s.get("publishedAt")) for s in srcs) if d]
        if dates and (today - max(dates)).days > STALE_DAYS:
            stale = True

    if stale:
        return 2
    if len(srcs) >= 2 and has_primary:
        return 5
    if len(srcs) >= 2:
        return 4
    if len(srcs) == 1 and has_primary:
        return 4
    return 3


def compute_section_scores(notes, today):
    """Score every section from the claims in the working notes.

    The score comes from the claims that matter most — the ones marked "key". Other claims
    are still checked, but a minor weak detail does not drag the whole section down. A
    section that contains an unresolved disagreement is capped at 3.
    """
    sources_by_id = {s["id"]: s for s in notes.get("sources", []) if s.get("id")}
    per_section = {}
    for claim in notes.get("claims", []):
        per_section.setdefault(claim.get("section"), []).append(claim)

    scores = {}
    for section, claims in per_section.items():
        key_claims = [c for c in claims if c.get("key")]
        if not key_claims:
            key_claims = claims
        claim_scores = [evidence_score(c, sources_by_id, today) for c in key_claims]
        score = min(claim_scores) if claim_scores else None
        if any(c.get("kind") == "conflict" for c in claims) and score is not None:
            score = min(score, 3)
        scores[section] = score
    return scores


def check_structure(data, errors, warnings, has_notes=False):
    if not isinstance(data, dict):
        errors.append("file is not a JSON object")
        return

    for key in ("company", "slug", "researchedAt"):
        if not data.get(key):
            errors.append(f"missing or empty top-level field '{key}'")

    tokens = company_tokens(data.get("company", ""))

    for section in REQUIRED_SECTIONS:
        if section not in data:
            errors.append(f"section '{section}' is missing")
            continue
        block = data[section]
        if not isinstance(block, dict):
            errors.append(f"section '{section}' should be an object")
            continue
        label = block.get("confidence")
        if label not in ("verified", "reported"):
            errors.append(f"section '{section}' has confidence '{label}' (must be 'verified' or 'reported')")
        sources = block.get("sources")
        if not isinstance(sources, list):
            errors.append(f"section '{section}' has no 'sources' list")
            continue
        if not section_is_empty(block) and not sources:
            errors.append(f"section '{section}' has content but no sources")

        urls = [s.get("url", "") for s in sources if isinstance(s, dict)]
        for url in urls:
            if not url.startswith(("http://", "https://")):
                errors.append(f"section '{section}' has a source that is not a link: '{url}'")
            if is_banned(url):
                errors.append(f"section '{section}' cites a banned source: {url}")
        if len(urls) != len(set(urls)):
            warnings.append(f"section '{section}' lists the same link more than once")

        domains = {domain_of(u) for u in urls}
        kinds = {classify_source(u, tokens) for u in urls}
        has_primary = "primary" in kinds

        if label == "verified":
            if len(urls) < 2 and not has_primary:
                errors.append(
                    f"section '{section}' is marked 'verified' but has one non-primary source and nothing else"
                )
            elif len(urls) >= 2 and not has_primary and len(domains) < 2:
                warnings.append(
                    f"section '{section}' is marked 'verified' but every source is on one site ({', '.join(sorted(domains))})"
                )
        if label == "reported" and len(urls) >= 2 and len(domains) >= 2 and has_primary and not has_notes:
            warnings.append(
                f"section '{section}' is marked 'reported' but has {len(domains)} separate sites including the company's own — check the evidence before raising it"
            )


def check_scores(data, errors, warnings):
    """The 1-5 score must exist, be in range, and agree with the label."""
    for section in SECTIONS:
        block = data.get(section)
        if not isinstance(block, dict):
            continue
        score = block.get("confidenceScore")
        label = block.get("confidence")
        if score is None:
            if "confidenceScore" not in block:
                warnings.append(f"section '{section}' has no confidenceScore yet")
            continue
        if not isinstance(score, int) or score < 1 or score > 5:
            errors.append(f"section '{section}' has confidenceScore '{score}' (must be 1-5)")
            continue
        if label == "verified" and score < 4:
            errors.append(f"section '{section}' is 'verified' but scored {score} (verified needs 4 or 5)")
        if label == "reported" and score >= 4:
            errors.append(f"section '{section}' is 'reported' but scored {score} (reported must be 3, 2 or 1)")


def check_against_notes(data, notes, errors, warnings, today):
    """Cross-check the finished file against the working notes."""
    sources_by_id = {s["id"]: s for s in notes.get("sources", []) if s.get("id")}
    opened_urls = {s.get("url") for s in notes.get("sources", [])}
    snippet_urls = {s.get("url") for s in notes.get("sources", []) if s.get("read") == "snippet"}

    computed = compute_section_scores(notes, today)

    for claim in notes.get("claims", []):
        ids = claim.get("sourceIds", [])
        for sid in ids:
            if sid not in sources_by_id:
                errors.append(f"claim '{claim.get('id')}' points at unknown source '{sid}'")
            else:
                src = sources_by_id[sid]
                if src.get("derivedFrom") and src["derivedFrom"] not in ids:
                    warnings.append(
                        f"claim '{claim.get('id')}' cites a source that only repeats another source — that is one source, not two"
                    )

    for section in SECTIONS:
        block = data.get(section)
        if not isinstance(block, dict):
            continue
        urls = [s.get("url", "") for s in block.get("sources", []) if isinstance(s, dict)]
        for url in urls:
            if url not in opened_urls:
                errors.append(
                    f"section '{section}' cites {url}, which is not in the working notes — that page was never opened"
                )
            elif url in snippet_urls:
                warnings.append(
                    f"section '{section}' cites {url}, which could not be opened (search snippet only) — it supports the claim but does not raise the score"
                )
        if section in computed and "confidenceScore" in block:
            if block["confidenceScore"] != computed[section]:
                errors.append(
                    f"section '{section}' is scored {block['confidenceScore']} but the evidence supports {computed[section]}"
                )
            elif computed[section] >= 4 and block.get("confidence") == "reported":
                warnings.append(
                    f"section '{section}' is marked 'reported' but the evidence supports {computed[section]} — it should be 'verified'"
                )
        elif section not in computed and not section_is_empty(block):
            warnings.append(f"section '{section}' has content but no claims in the working notes")

    for gap in notes.get("gaps", []):
        if gap.get("status") == "open":
            warnings.append(f"gap still open in '{gap.get('section')}': {gap.get('reason')}")


def estimate_score(data):
    """A conservative score for a file with no working notes. A lower bound, not a grade.

    Yields (section, score, label_needs_downgrade).
    """
    tokens = company_tokens(data.get("company", ""))
    for section in REQUIRED_SECTIONS:
        block = data.get(section)
        if not isinstance(block, dict):
            continue
        sources = [s for s in (block.get("sources") or []) if isinstance(s, dict)]
        urls = [s.get("url", "") for s in sources]
        domains = {d for d in (domain_of(u) for u in urls) if d}
        kinds = {classify_source(u, tokens) for u in urls}
        has_primary = "primary" in kinds
        has_journalism = "journalism" in kinds
        empty = section_is_empty(block)

        # A section backed only by aggregators and review sites is not cross-verified.
        only_aggregators = bool(urls) and not has_primary and not has_journalism

        if empty or not urls:
            est = None
        elif only_aggregators:
            est = 3 if len(domains) >= 2 else 2
        elif block.get("confidence") == "verified":
            est = 5 if (has_primary and len(domains) >= 2 and section not in POINT_IN_TIME_SECTIONS) else 4
        elif len(domains) >= 2:
            est = 3
        else:
            est = 2

        downgrade = block.get("confidence") == "verified" and est is not None and est < 4
        yield section, est, downgrade


def backfill(slugs, rescore=False):
    changed = 0
    for slug in slugs:
        path = os.path.join(DATA, f"{slug}.json")
        data = load_json(path)
        if not isinstance(data, dict):
            continue
        touched = False
        for section, est, downgrade in estimate_score(data):
            block = data.get(section)
            if not isinstance(block, dict):
                continue
            if not rescore and "confidenceScore" in block:
                continue
            if downgrade and block.get("confidence") == "verified":
                block["confidence"] = "reported"
                touched = True
            block["confidenceScore"] = est
            block["confidenceNote"] = (
                "Estimated from the source list. This company has no working notes yet, "
                "so the score is a lower bound and no page was re-checked."
            )
            block["confidenceEstimated"] = True
            touched = True
        if touched:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
            changed += 1
            print(f"  scored {slug}")
    print(f"\n{changed} file(s) updated.")


def check_one(slug, verbose=True):
    data_path = os.path.join(DATA, f"{slug}.json")
    data = load_json(data_path)
    if data is None:
        print(f"{slug}: no file at data/{slug}.json")
        return 1

    errors, warnings = [], []
    notes = load_json(os.path.join(RESEARCH, slug, "notes.json"))
    check_structure(data, errors, warnings, has_notes=bool(notes))
    check_scores(data, errors, warnings)

    if notes:
        check_against_notes(data, notes, errors, warnings, date.today())
    else:
        warnings.append(f"no working notes at research/{slug}/notes.json — the score cannot be checked against evidence")

    if verbose:
        mark = "FAIL" if errors else ("WARN" if warnings else "PASS")
        print(f"\n{slug}: {mark}")
        for err in errors:
            print(f"  error   {err}")
        for warn in warnings:
            print(f"  warning {warn}")
        if not errors and not warnings:
            print("  everything checks out")
    return 1 if errors else 0


def main(argv):
    args = argv[1:]
    if not args:
        print(__doc__.strip())
        return 2

    if args[0] in ("--backfill", "--rescore"):
        rescore = args[0] == "--rescore"
        slugs = args[1:] or [
            os.path.splitext(f)[0] for f in sorted(os.listdir(DATA)) if f.endswith(".json") and f != "manifest.json"
        ]
        backfill(slugs, rescore=rescore)
        return 0

    if args[0] == "--all":
        slugs = [os.path.splitext(f)[0] for f in sorted(os.listdir(DATA)) if f.endswith(".json") and f != "manifest.json"]
        failures = 0
        for slug in slugs:
            failures += check_one(slug)
        print(f"\n{len(slugs)} file(s) checked, {failures} with errors.")
        return 1 if failures else 0

    failures = 0
    for slug in args:
        failures += check_one(slug)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
