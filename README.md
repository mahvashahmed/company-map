# 🧭 Company Quest

**Know the company before you interview.**

Company Quest is a zero-backend research viewer for job-interview prep — it turns scattered facts about a company (founders, funding, timeline, products, challenges, job insights) into one clean, easy-to-read dashboard.

## ✨ What it does

Overview: what the company does, who runs it, and its stated vision
Business model: how it actually makes money, broken into revenue streams
Founders: backgrounds and the story behind the company
Timeline: the milestones that matter
Funding: rounds, investors, and valuation where verifiable
Products: what they ship and who they compete with
Challenges: risks and controversies worth knowing before you walk in
Job insights: culture signals pulled from employee review sites
Also found: true and useful facts that do not fit any of the sections above

Every section carries a **confidence score out of 5** — 5 is the strongest — plus a plain-English note saying why it got that score, and a badge for cross-verified or single-source.

### Example

![A company brief in the app](screenshots/stripe-example.png)

The company in this screenshot was researched before the database was cleared.

## 🔍 Researching a new company

The database starts empty, so every company in it was researched with one of the two workflows below. Each one gets its own file in `data/`.

Two ways in. Both produce the same file, `data/<slug>.json`.

**`/research-company Anthropic`** — the original workflow. One pass: search, judge, write.

**The `company-research` skill** — the self-checking version. It plans first, searches, then **reviews its own work for gaps**, searches again for the worst gap, repeats, then stops and scores itself. It also writes down what it read, so any claim can be checked.

### House rules both follow

- No Wikipedia, no unauthored SEO listicles, no competitor-blog hit pieces
- Conflicting sources get flagged, not silently resolved
- Every field is written in plain English — no unexplained jargon
- Empty beats invented: a section with no reliable source stays empty

### The confidence score

Every section gets a number from 1 to 5. It is not a feeling — it is computed from the evidence recorded in `research/<slug>/notes.json`, and `scripts/check_company.py` fails the file if the number does not match.

| Score | What it means |
|---|---|
| 5 | Two or more genuinely independent sources agree, one of them primary, recent enough, nothing contradicts it |
| 4 | One primary source (the company's own site, an official release, a filing), or two independent publications agreeing |
| 3 | One credible source that could be opened. No contradiction, no second publisher |
| 2 | Sources that disagree, the agent's own inference, a source that could not be opened, or a figure too old to trust |
| 1 | Nothing usable |

**Where it looks:**

| Category | Sources |
|---|---|
| 🏛️ Primary | Company's own site (About / Press / Newsroom), SEC & regulatory filings, official press releases, founders' own interviews/talks |
| 📰 Independent journalism | Reuters, Bloomberg, TechCrunch, The Information, trade press (last 12–18 months preferred) |
| 📊 Data providers | Crunchbase, PitchBook, Tracxn — for cross-checking funding figures, never as the sole citation |
| 💼 Professional | LinkedIn company & founder pages |
| 🗣️ Culture / jobs | Glassdoor, AmbitionBox, Blind, and the company's actual open job listings |

## 🗂️ Project structure

```
company-map/
├── index.html                    # the entire app — React (via CDN) + vanilla CSS, no build step
├── data/
│   ├── manifest.json             # index of researched companies
│   └── <slug>.json               # one file per company, matching a fixed schema
├── research/                     # the working papers — one folder per company
│   └── <slug>/
│       ├── plan.json             #   what the agent set out to find
│       ├── notes.json            #   every page opened, every claim, every gap
│       └── report.json           #   the scorecard and the gaps still open
├── scripts/
│   ├── check_company.py          # validates one file against the rules and the rubric
│   └── score_run.py              # compares a run against the baseline
├── tests/
│   └── baseline/                 # files from before this system existed, for comparison
└── .claude/
    ├── commands/
    │   └── research-company.md    # the one-pass research workflow
    └── skills/
        └── company-research/
            └── SKILL.md           # the self-checking research loop
```

### Checking a file

```
python3 scripts/check_company.py <slug>     # one company
python3 scripts/check_company.py --all      # every company
```

It fails a file if the schema is wrong, a banned source is cited, a section is marked `verified` without the evidence behind it, a score disagrees with the notes, or a fact points at a page that was never opened.

### Comparing two runs

```
python3 scripts/score_run.py the-mood-space
```

Compares the current file against the copy in `tests/baseline/`: section coverage, how many different publishers back it, how many sections carry a score, the average score, contradictions surfaced, gaps still open, and how many pages it took.

## 🛠️ Tech stack

- **React 18** + **Babel** — loaded straight from a CDN, compiled in-browser
- **Vanilla CSS** — no framework, no Tailwind
- **Plain JSON** — the entire "database" is files on disk

That's it. No servers to manage, no API keys, no dependencies to update.
