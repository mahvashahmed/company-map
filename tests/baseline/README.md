# tests/baseline — what to compare a new run against

This folder is empty on purpose. The old company briefs were cleared out of
`data/` so the new research loop could be tested on fresh companies only, and
those briefs are the only sensible baseline for a fresh company.

## How to build one

For a company that has not been researched yet:

1. Run the old one-pass workflow and save the result:

   ```
   /research-company Acme Health
   cp data/acme-health.json tests/baseline/acme-health.json
   ```

2. Run the new loop on the same company:

   ```
   /company-research Acme Health
   ```

3. Compare them:

   ```
   python3 scripts/score_run.py acme-health
   ```

The comparison looks at six things: how many sections have content, how many
different publishers back them, how many sections carry a confidence score, the
average score, how many contradictions were surfaced, and how many pages it took
to read.

The old file is kept deliberately. The point of the comparison is to show that the
new way produced a better brief from the same research effort — and the old file is
the only way to show that.
