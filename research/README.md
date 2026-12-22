# research/ — the working papers

One folder per company, holding what the agent did while researching it.

This folder is the audit trail. `data/<slug>.json` holds the finished brief that the website shows; `research/<slug>/` holds the evidence behind it. They are kept apart on purpose:

- The brief can be regenerated at any time. The working papers record how the last one was made.
- You can delete a company's working papers without touching what the website shows.
- You can check any claim yourself: open `notes.json`, find the claim, follow its `sourceIds` to the pages that were actually opened.

## The three files

**`plan.json`** — what the agent set out to find, before it started. For each section: the fact needed and the kind of source needed for it.

**`notes.json`** — every page opened, every claim made, every gap found.

- `sources[]` — one entry per page actually opened. `type` is `primary`, `journalism`, `data-provider`, `review-site` or `other`. `derivedFrom` names the source this page is repeating, which is how two articles that both quote one press release get counted as **one** source.
- `claims[]` — one entry per fact, pointing at the sources that back it. `kind` is `fact` (a source states it), `synthesis` (assembled by the agent), `inference` (the agent reasoned past the sources) or `conflict` (sources disagree). `pointInTime` marks facts that go stale, like headcount or valuation.
- `gaps[]` — what was missing. `status` is `open`, `closed` or `not-available`.

**`report.json`** — the final scorecard: the score for every section, every gap still open with its reason, and how much of the search budget was used.

## Where the confidence score comes from

The score in `data/<slug>.json` is not a feeling. It is computed from `notes.json`:

- Count the independent sources behind each claim (a source that only repeats another does not count).
- Note whether one of them is primary — the company's own site, an official release, a regulatory filing.
- Note whether the newest source is old enough for the fact to have gone stale.
- The claim scores 5, 4, 3, 2 or 1 by the rubric in `.claude/skills/company-research/SKILL.md`.
- The section scores the **lowest** of its claims.

`python3 scripts/check_company.py <slug>` recomputes all of this and fails the file if the number in the brief does not match the evidence.
