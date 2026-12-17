# ProvenAim

**Apply to fewer jobs. Prove every claim.**

ProvenAim is a local-first, human-in-the-loop job-application preparation
system for senior professionals. It was designed from a market study of
AI job-application tools (Career-Ops and 16 competitors): the crowded end
of that market optimises application *volume*; ProvenAim optimises
*provable fit*.

## What it does

1. **Intake** — builds a candidate *evidence base* from resume variants
   and a profile file. Every fact is stored with its source location
   (file + line), so anything generated later can cite where it came from.
2. **Score** — scores a job description 1.0–5.0 against the evidence base.
   Deterministic gates in code encode the candidate's standing criteria
   (compensation bars incl. the high-cost-location base+total rule,
   location patterns, automatic no-go items such as a managing-managers
   requirement or below-bar published comp) and *cap* the score; an LLM
   rubric (free-tier, via the configured Groq connector) adds judgement
   with evidence for and against — never a bare number.
3. **Tailor** — for roles scoring ≥ 4.0, assembles a package: a tailored
   resume built from evidence facts *verbatim* (selection and ordering
   only), a cover letter and a hiring-manager message with inline
   `[FACT-ID]` citations, and an evidence-trace report.
4. **Anti-fabrication check** — a deterministic verifier, not a prompt
   instruction: verbatim-bullet equality, citation existence, and a scan
   that fails the package if any number in the letters appears in no
   cited fact, the job description, or the profile's stated salary
   expectation.
5. **Track** — a local ledger with exact states (SCORED ≠ application,
   PACKAGE_PREPARED ≠ submission). The success metric is **interviews**,
   not application count.

## What it never does

ProvenAim **never submits anything**. There is no submit command.
Submission is a separate human action under the candidate's own rules.
Free-text/essay application answers, if drafted at all, are drafts only.

## Run it

```bash
python3 provenaim.py intake --resumes Resume_A1.pdf Resume_A2.pdf \
    --profile profile.md --out data/evidence.json
python3 provenaim.py score --evidence data/evidence.json --jd jd.txt \
    --company "ExampleCo" --title "VP of Engineering, AI Platform"
python3 provenaim.py tailor --evidence data/evidence.json --jd jd.txt \
    --company "ExampleCo" --title "VP of Engineering, AI Platform" \
    --archetype A1 --out packages/exampleco-vp
python3 provenaim.py check --package packages/exampleco-vp/package.json \
    --evidence data/evidence.json --jd jd.txt
python3 provenaim.py track --ledger data/ledger.json --export-md ledger.md
python3 validate.py   # self-test on synthetic fixtures (offline)
```

Scoring/tailoring prompts live in `prompts/` as files. Criteria live in
`criteria.json`. Personal data (evidence base, packages, ledger) belongs
in `data/` and `packages/`, which are git-ignored: the code is shareable,
the candidate's record is not.

## LLM use

Free tier only, through the already-configured Groq connector
(`custom.groq`); the credential is attached by the connector's surrogate
exchange and is never stored by this tool. Google AI Studio's free tier
is deliberately not used for candidate data (its free-tier terms restrict
it to public material). With `--no-llm`, scoring falls back to a labelled
deterministic coverage score and tailoring to a template — the gates and
the anti-fabrication check are deterministic in every mode.

## Licence

MIT. See `LICENSE` and `IP_LEGAL_COMPLIANCE.md`.
