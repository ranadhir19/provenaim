"""Anti-fabrication check.

A package PASSES only if:
1. Every tailored-resume bullet marked with a fact citation is verbatim
   identical to that fact's text in the evidence base.
2. Every number appearing in the cover letter, hiring-manager message or
   resume summary appears in a cited evidence fact, in the job
   description, or is the profile's stated salary expectation.
3. Every cited fact ID exists in the evidence base.
Anything else is a FAIL with the offending items listed. This is a system
property, not a prompt instruction: the tailor cannot talk its way past it.
"""
import re

ALLOWED_NUMBERS = {"250,000", "350,000", "250000", "350000", "$250,000", "$350,000"}
_NUM = re.compile(r"\$?\d[\d,]*\.?\d*\s?(?:%|percent|million|billion|k\b)?", re.I)
_CITE = re.compile(r"\[([A-Za-z0-9]+-\d{4}|JD)\]")


def _numbers(text: str) -> set[str]:
    # Citations like [A1-0002] are references, not claims: remove them first.
    text = _CITE.sub(" ", text)
    out = set()
    for m in _NUM.finditer(text):
        tok = m.group(0).strip().lower().replace(" ", "").rstrip(".,;:")
        if len(tok) >= 2:
            out.add(tok)
    return out


def check_package(package: dict, base: dict, jd_text: str) -> dict:
    facts = {f["id"]: f for f in base["facts"]}
    failures: list[str] = []
    warnings: list[str] = []

    # 1. verbatim bullets
    for bullet in package.get("resume_bullets", []):
        fid = bullet.get("fact_id")
        if fid not in facts:
            failures.append(f"resume bullet cites unknown fact {fid}")
        elif bullet["text"].strip() != facts[fid]["text"].strip():
            failures.append(f"resume bullet for {fid} is not verbatim fact text")

    # 2+3. letters: citations exist; numbers are sourced.
    # The resume's bullets are themselves citations (each carries its fact
    # ID, rendered as a trace comment), so their facts source numbers too.
    cited_ids: set[str] = set()
    for bullet in package.get("resume_bullets", []):
        if bullet.get("fact_id") in facts:
            cited_ids.add(bullet["fact_id"])
    for field in ("cover_letter", "hiring_manager_message"):
        text = package.get(field, "") or ""
        cited_ids |= {c for c in _CITE.findall(text) if c != "JD"}
        for fid in _CITE.findall(text):
            if fid != "JD" and fid not in facts:
                failures.append(f"{field} cites unknown fact {fid}")
    sourced_numbers: set[str] = set()
    for fid in cited_ids:
        if fid in facts:
            sourced_numbers |= _numbers(facts[fid]["text"])
    jd_numbers = _numbers(jd_text)
    allowed = sourced_numbers | jd_numbers | {a.lower() for a in ALLOWED_NUMBERS}
    for field in ("cover_letter", "hiring_manager_message", "resume_summary"):
        text = package.get(field, "") or ""
        for tok in _numbers(text):
            norm = tok.replace("$", "")
            if tok not in allowed and norm not in {a.replace("$", "") for a in allowed}:
                failures.append(f"{field} contains unsourced number '{tok}'")
        # long factual-looking sentences without any citation -> warning
        for sent in re.split(r"(?<=[.!?])\s+", text):
            if len(sent) > 90 and "[" not in sent and field != "resume_summary":
                warnings.append(f"{field}: long uncited sentence (review): {sent[:80]}...")

    return {"status": "PASS" if not failures else "FAIL",
            "failures": failures, "warnings": warnings,
            "cited_fact_ids": sorted(cited_ids)}
