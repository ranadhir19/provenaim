# IP / Legal Compliance Record — ProvenAim

Date: 2026-12-17. Author of record: Ranadhir Ghosh (sole author).

## Name originality
- Working suggestion "FitProof" was REJECTED after a market check on
  2026-12-17: fitproof.ca is an existing, live product in exactly this
  category (evidence-based job-fit reports and tailored resumes,
  "Nothing is invented"). "VeriFit" was also rejected (an existing
  anti-hallucination career engine / CV tailoring suite). "ClaimTrace"
  was rejected (multiple existing products, incl. a claim-verification
  API and an MCP server in the adjacent claim-checking space).
- Chosen name: **ProvenAim**. Web searches on 2026-12-17 for
  "ProvenAim" as a software product returned no product using the name
  (results concerned unrelated companies). No repo named `provenaim`
  exists in the author's own GitHub portfolio (checked against his
  project records before creation). The name is original to this
  project: "prove" (every claim traced to evidence) + "aim" (fewer,
  better-aimed applications).

## Code and copy originality
- All code and documentation in this repository were written for this
  project. The product concept follows the gap analysis in the author's
  own Career-Ops market research (2026-12-17): from that reference only
  the IDEA was taken (local-first, human-in-the-loop, evidence-checked
  tailoring) — no code, text, structure, prompts, or naming were copied
  from Career-Ops or any competitor. Career-Ops is MIT-licensed in any
  case; no Career-Ops code is included or derived from here.
- Fixtures (`fixtures/`) are synthetic, written for this repo's tests;
  they describe a fictional candidate ("Jordan Example").

## Dependencies and licences
- Runtime: Python 3 standard library only. No third-party packages.
- Optional external tool at runtime: `pdftotext` (Poppler, GPL) invoked
  as a subprocess for PDF text extraction; it is not bundled or linked.
- Optional service at runtime: the Groq API via the user's own
  pre-configured connector (free tier); no credential is stored in or
  distributed with this repository.

## Data boundary
- Candidate personal data (evidence base, tailored packages, ledger)
  is never committed: `data/` and `packages/` are git-ignored, and the
  published repository contains code, prompts, criteria, and synthetic
  fixtures only.

## Secrets scan
- Repository content was scanned with the author's employer-reference
  scanner before the first push: 0 real hits (see commit record).
- No API keys, tokens, or credentials exist anywhere in this repo; the
  LLM client receives its credential at request time through the
  connector's surrogate exchange.
