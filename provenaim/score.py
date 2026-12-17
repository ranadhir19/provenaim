"""Scoring: deterministic gates + LLM rubric (or deterministic fallback).

A score is never a bare number: the result carries the gate outcomes, the
evidence for and against (with fact IDs), and any capped-score reason.
"""
import json
import re
from pathlib import Path

from . import gates as gates_mod
from .evidence import keywords, match_facts

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def _deterministic_score(base, jd_text, matched):
    """Fallback when no LLM is available: requirement-line coverage.

    For each substantive JD line, check whether the evidence base shares
    enough vocabulary with it; the covered fraction maps onto 1-5."""
    lines = [ln.strip() for ln in jd_text.splitlines() if len(ln.strip()) > 30]
    fact_kw_sets = [keywords(f["text"]) for f in base["facts"]]
    covered = 0
    for ln in lines:
        lk = keywords(ln)
        if not lk:
            continue
        overlaps = sorted((len(lk & fk) for fk in fact_kw_sets), reverse=True)
        best = overlaps[0] if overlaps else 0
        top2 = sum(overlaps[:2])
        if best >= 3 or top2 >= 4 or (len(lk) <= 6 and best >= 2):
            covered += 1
    ratio = covered / max(len(lines), 1)
    score = round(1.0 + min(ratio, 0.8) / 0.8 * 4.0, 1)
    return score, ratio


def score_job(base: dict, jd_text: str, company: str, title: str,
              criteria: dict, use_llm: bool = True,
              model: str | None = None) -> dict:
    g = gates_mod.run_gates(jd_text, company, criteria)
    matched = match_facts(base, jd_text, limit=60)
    facts_block = "\n".join(f"{f['id']}: {f['text']}" for f in matched)
    result = {
        "company": company, "title": title,
        "gates": g, "matched_facts": [f["id"] for f in matched],
    }
    llm_out = None
    if use_llm:
        try:
            from . import llm
            prompt = (PROMPTS / "score.md").read_text().replace("{facts}", facts_block) \
                .replace("{company}", company).replace("{title}", title).replace("{jd}", jd_text[:14000])
            resp = llm.chat(prompt, model=model, max_tokens=2600)
            m = re.search(r"\{.*\}", resp["text"], re.S)
            if m:
                llm_out = json.loads(m.group(0))
                result["llm_model"] = resp["model"]
                result["llm_usage"] = resp["usage"]
        except Exception as exc:
            result["llm_error"] = str(exc)[:300]
    if llm_out:
        raw = float(llm_out.get("score", 3.0))
        result["score_raw"] = raw
        result["score"] = round(min(raw, g["score_cap"]), 1)
        result["archetype"] = llm_out.get("archetype")
        result["evidence_for"] = llm_out.get("evidence_for", [])
        result["evidence_against"] = llm_out.get("evidence_against", [])
        result["missing_requirements"] = llm_out.get("missing_requirements", [])
        result["one_line"] = llm_out.get("one_line", "")
        result["scoring_method"] = "llm_rubric+deterministic_gates"
    else:
        raw, cov = _deterministic_score(base, jd_text, matched)
        result["score_raw"] = raw
        result["score"] = round(min(raw, g["score_cap"]), 1)
        result["keyword_coverage"] = round(cov, 3)
        result["archetype"] = None
        result["evidence_for"] = [
            {"point": f"evidence fact matches JD vocabulary ({f['overlap_count']} shared terms)",
             "fact_ids": [f["id"]]} for f in matched[:6]]
        result["evidence_against"] = [
            {"point": f"gate: {k} = {v.get('status')}: {v.get('detail')}", "fact_ids": []}
            for k, v in g.items() if isinstance(v, dict) and v.get("status") in ("fail", "needs_approval")]
        result["one_line"] = "deterministic fallback score (LLM unavailable)"
        result["scoring_method"] = "deterministic_fallback+deterministic_gates"
    if result["score"] < result["score_raw"]:
        result["capped_by_gates"] = True
    result["recommendation"] = (
        "TAILOR" if result["score"] >= criteria["tailor_threshold"] else "SKIP")
    return result
