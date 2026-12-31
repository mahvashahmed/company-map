---
name: company-research
description: Research a company for interview prep with a self-checking loop. Plans the research, searches, reviews its own work for gaps, searches again for what it missed, scores every section 1-5 for confidence, and writes the company-map project's data/<slug>.json plus a research/<slug>/ working folder. Use when the user asks to research a company, build or refresh a company brief, or do a deep company write-up.
---

# Company research: the self-checking loop

This is the autonomous version of `/research-company`. Same output, different engine.

`/research-company` (the project command at `.claude/commands/research-company.md`) does one pass: search, judge, write.
This skill does a loop: plan, search, **check its own work for gaps**, search again for the worst gap, repeat, then stop and score.

**Read `${CLAUDE_SKILL_DIR}/references/research-company.md` first.** (a copy of the project command at `~/Desktop/mycodingproject/company-map/.claude/commands/research-company.md`) It holds the schema, the plain-English writing rules, the source hierarchy, and the banned-source list. That file is the single source of truth for those. This skill adds the loop, the working notes, and the confidence score. Do not re-derive the schema here, and do not change it.

**Project root:** `~/Desktop/mycodingproject/company-map`. Briefs go to `~/Desktop/mycodingproject/company-map/data/<slug>.json`, working notes to `~/Desktop/mycodingproject/company-map/research/<slug>/`. This skill reads and writes that project; it does not keep its own copy of the data.

## The budget (hard limits, never raise them)

| Limit | Value |
|---|---|
| Rounds of follow-up searching | 3 |
| Searches per gap | 3 |
| Web pages read per company | 25 |
| Minimum pages always read, regardless of plan | 3 |

The three "always read" pages are the floor of coverage, so the agent can never finish a company having looked at zero sources of a given kind:

1. The company's own About page
2. Its Crunchbase page
3. One employee-review page (Glassdoor or AmbitionBox)

If one of these was never opened, record it as **"never looked"** in the notes — which is a different, and worse, failure than "looked and found nothing."

## The loop

Run these in order. Do not skip to step 6.

**1. Plan.** Write `~/Desktop/mycodingproject/company-map/research/<slug>/plan.json`: for each of the 8 sections, what fact is needed and what kind of source is needed for it. Plus the three "always read" pages. See "Working notes" below for the shape.

**2. Search and read.** Use WebSearch to write a query, then WebFetch to open the most promising results. Open the company's own site and named journalism first; data providers are for cross-checking, never the only citation.

Prefer a targeted query over browsing. `site:sec.gov "Acme Health" filing` is a valid query.

**3. Log every page.** After each fetch, append it to `~/Desktop/mycodingproject/company-map/research/<slug>/notes.json`. Every claim must point at a source that was actually opened. No exceptions.

**4. Score each source.** Two questions, recorded per source in the notes:
- *Credibility:* `primary` (company site, official press release, regulatory filing) > `journalism` (named publication, dated) > `data-provider` (Crunchbase, Tracxn, PitchBook) > `review-site` (Glassdoor, AmbitionBox, Blind) > `other`.
- *Recency:* depends on the fact. A funding round, valuation, or headcount goes stale after 18 months. A founding year never does. Mark such claims `"pointInTime": true`.

**5. Find the gaps.** A section has a gap when any of these is true:
- A field from the schema is empty or null
- A fact has only one source behind it
- Two sources disagree on the same fact
- The newest source is older than 18 months and the fact is point-in-time

**6. Rank and chase one gap.** Score each gap 1–3 on three things: *impact* (does it block a whole section, or add one detail?), *uncertainty* (how shaky is the current answer?), *cheapness* (can one search fix it?). Rank by the total. Chase only the top gap. Then go back to step 5.

**7. Stop and score.** Stop when the budget is reached, or when two rounds in a row add no new independent source, or when the remaining gaps are not searchable (private company, no filings — mark them `not-available` and move on).

Then write `~/Desktop/mycodingproject/company-map/research/<slug>/report.json`: final scorecard, and every gap still open, with the reason.

## The confidence rubric (1–5)

Every section gets a `confidenceScore` from 1 to 5, plus a one-line `confidenceNote` saying why. 5 is highest, 1 is lowest.

| Score | Meaning |
|---|---|
| **5** | Two or more genuinely independent sources agree, at least one of them primary (company site, official release, regulatory filing). Recent enough for the fact type. Nothing contradicts it. |
| **4** | One primary source (the company's own site, an official release, a regulatory filing) states it directly. Or two or more independent named publications agree, with no primary among them. Recent enough, nothing contradicts it. |
| **3** | Exactly one credible, named source that could actually be opened. No contradiction. Not upgraded because no second publisher has it. |
| **2** | Two sources that do not agree. Or the agent's own inference. Or a source that could not be opened, is undated, or is an aggregator. Or the newest source is older than 18 months on a point-in-time fact. |
| **1** | Nothing usable — the claim cannot be tied to any page at all. |

**An empty section gets no score.** Use `"confidenceScore": null` with the note "no reliable information found". Absence is not low confidence — it is absence.

**Four rules that make the score mean something:**

- *Independence.* Two sources count as two only if they come from **different publishers** and neither repeats the other. Two articles both quoting one press release are one source. Two pages on the same site are one source. Record the repeat as `derivedFrom` on the source.
- *A page you could not open is not evidence.* If a site blocks the request and you only saw a search summary, record it with `"read": "snippet"`. It still goes in the brief as a lead, but it does not raise a score.
- *A single primary source is not a failure.* The company's own website saying what it sells is the best evidence there is for that fact. That is score 4 and counts as `verified`, which is the rule the original workflow already used.
- *Which claims set the score.* Mark the claims the section is actually about with `"key": true`. The section scores the **lowest** of its key claims — a minor weak detail does not drag the whole section down, though it is still checked. If the section contains an unresolved disagreement, it is capped at 3.

**Consistency with the existing label.** `confidence` stays in the file and must agree with the number:
- `verified` ⇔ score is 4 or 5
- `reported` ⇔ score is 3, 2, or 1

`~/Desktop/mycodingproject/company-map/scripts/check_company.py` fails the file if they disagree.

## Working notes

Three files per company, in `~/Desktop/mycodingproject/company-map/research/<slug>/`:

**`plan.json`** — what the agent set out to find.

```json
{
  "slug": "acme-health",
  "createdAt": "2026-12-22",
  "sections": [
    { "section": "funding", "need": "latest round, amount, valuation, investors", "sourceType": "primary + journalism" }
  ],
  "mustOpen": ["company about page", "crunchbase page", "one employee-review page"]
}
```

**`notes.json`** — every page opened, every claim, every gap.

```json
{
  "slug": "acme-health",
  "researchedAt": "2026-12-22",
  "sources": [
    {
      "id": "s1",
      "url": "https://acme.example/news/series-d",
      "label": "Acme Health — Series D announcement",
      "publishedAt": "2026-04-02",
      "type": "primary",
      "derivedFrom": null,
      "read": "fetched",
      "sections": ["funding"]
    },
    {
      "id": "s2",
      "url": "https://news.example/acme-series-d",
      "label": "Example News — Acme raises $40M",
      "publishedAt": "2026-04-03",
      "type": "journalism",
      "derivedFrom": "s1",
      "read": "fetched",
      "sections": ["funding"]
    }
  ],
  "claims": [
    {
      "id": "c1",
      "section": "funding",
      "text": "Raised $40M in a Series D",
      "sourceIds": ["s1", "s2"],
      "kind": "fact",
      "key": true,
      "pointInTime": true,
      "note": ""
    }
  ],
  "gaps": [
    { "section": "jobInsights", "reason": "employee-review page never opened", "status": "open" }
  ],
  "searches": { "queries": ["acme health series d funding"], "pagesFetched": 14, "rounds": 2 }
}
```

`kind` is one of: `fact` (a source says it), `synthesis` (assembled by the agent from facts), `inference` (the agent reasoned past the sources), `conflict` (sources disagree).

`status` is one of: `open`, `closed`, `not-available`.

**`report.json`** — the final scorecard and the list of gaps still open.

```json
{
  "slug": "acme-health",
  "researchedAt": "2026-12-22",
  "scores": { "overview": 5, "funding": 3, "jobInsights": null },
  "openGaps": [ { "section": "jobInsights", "reason": "no employee-review page could be reached" } ],
  "budgetUsed": { "pagesFetched": 14, "rounds": 2 }
}
```

## The output file

Write `~/Desktop/mycodingproject/company-map/data/<slug>.json` following the schema in `${CLAUDE_SKILL_DIR}/references/research-company.md`, plus two additions:

**A confidence score on every section.** Add to each section:

```json
"confidence": "verified",
"confidenceScore": 5,
"confidenceNote": "Company's own Series D announcement, confirmed by Example News; no contradicting source found."
```

**A ninth section, `alsoFound`.** Facts that are true and useful but do not fit any of the 8 sections — a founder's earlier sale, a market exit, an acquisition. This is a normal part of interview prep, and today it gets thrown away.

```json
"alsoFound": {
  "items": [ { "fact": "The founder previously sold a health-records startup in 2019.", "context": "Came up in the founding story interview." } ],
  "confidence": "reported",
  "confidenceScore": 3,
  "confidenceNote": "One founder interview.",
  "sources": [ { "url": "https://...", "label": "..." } ]
}
```

It is optional. Files without it still work.

## Before finishing, run the check

```
python3 ~/Desktop/mycodingproject/company-map/scripts/check_company.py <slug>
```

It verifies the file structure, banned sources, the `verified`/`reported` label against the score, that every claimed score matches the evidence in the notes, and that no fact points at a page that was never opened. Fix anything it flags. If it reports a section with no working notes, say so in the final summary rather than pretending it is verified.
