"""Tailoring: assemble a package in which every claim traces to a fact.

The tailored resume body is built from evidence facts VERBATIM (selection
and ordering only). The cover letter and hiring-manager message are
drafted by the LLM with inline [FACT-ID] citations, or by a deterministic
template fallback. The anti-fabrication check (check.py) then verifies
the whole package; a FAIL means the package must not be used.
"""
import json
import re
from pathlib import Path

from .check import check_package
from .evidence import match_facts

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
ARCHETYPE_NAMES = {
    "A1": "Agentic Platform", "A2": "Governed Enterprise AI",
    "A3": "Applied ML Platform", "A4": "Regulated Executive AI",
}


def _archetype_facts(base: dict, archetype: str) -> list[dict]:
    return [f for f in base["facts"] if f["id"].startswith(archetype + "-")]


def _fallback_package(base, archetype, jd_text, company, title, matched):
    facts = {f["id"]: f for f in base["facts"]}
    top = matched[:8]
    summary_ids = [f["id"] for f in top[:4]]
    pitch_fact = top[0]["id"] if top else None
    cover = (
        f"Dear {company} hiring team,\n\n"
        f"I am applying for the {title} role. My recent work is directly on this mandate: "
        + (f"{facts[pitch_fact]['text']} [{pitch_fact}]. " if pitch_fact else "")
        + "Across my career I have built and led engineering teams and shipped "
          "production AI systems in regulated enterprise environments, as detailed in the "
          "evidence cited in my resume.\n\n"
        "My salary expectation is $250,000-$350,000. I am a US permanent resident; no "
        "sponsorship is required.\n\nRanadhir Ghosh, PhD"
    )
    hm = (
        f"Hello — I lead governed agentic AI platform work in a regulated enterprise "
        f"and have applied for the {title} role at {company}. "
        + (f"Most relevant: {facts[pitch_fact]['text']} [{pitch_fact}]." if pitch_fact else "")
    )
    return {"headline_segment": title, "summary_fact_ids": summary_ids,
            "cover_letter": cover, "hiring_manager_message": hm,
            "pitch": hm, "method": "deterministic_fallback"}


def tailor_job(base: dict, jd_text: str, company: str, title: str,
               archetype: str, criteria: dict, use_llm: bool = True,
               model: str | None = None) -> dict:
    arch_facts = _archetype_facts(base, archetype)
    matched = match_facts(base, jd_text, limit=60)
    # Facts the tailor may use: the archetype's own facts first, then any
    # strongly matching fact from other variants/profile.
    usable = {f["id"]: f for f in arch_facts}
    for f in matched:
        usable.setdefault(f["id"], f)
    facts_block = "\n".join(f"{f['id']}: {f['text']}" for f in usable.values())

    plan = None
    if use_llm:
        try:
            from . import llm
            prompt = (PROMPTS / "tailor.md").read_text() \
                .replace("{archetype}", archetype) \
                .replace("{facts}", facts_block) \
                .replace("{company}", company).replace("{title}", title) \
                .replace("{jd}", jd_text[:12000])
            resp = llm.chat(prompt, model=model, max_tokens=3200)
            m = re.search(r"\{.*\}", resp["text"], re.S)
            if m:
                plan = json.loads(m.group(0))
                plan["method"] = f"llm:{resp['model']}"
        except Exception as exc:
            plan = {"llm_error": str(exc)[:300]}
    if not plan or "summary_fact_ids" not in plan:
        fb = _fallback_package(base, archetype, jd_text, company, title, matched)
        if plan and "llm_error" in plan:
            fb["llm_error"] = plan["llm_error"]
        plan = fb

    facts = {f["id"]: f for f in base["facts"]}
    summary_ids = [i for i in plan.get("summary_fact_ids", []) if i in facts][:5]
    if not summary_ids:
        summary_ids = [f["id"] for f in matched[:4]]
    bullets = [{"fact_id": fid, "text": facts[fid]["text"]} for fid in summary_ids]

    # Resume body: the archetype's facts in source order (verbatim), with
    # the selected summary facts surfaced first.
    body = [{"fact_id": f["id"], "text": f["text"]} for f in arch_facts]
    package = {
        "company": company, "title": title, "archetype": archetype,
        "headline_segment": plan.get("headline_segment", title),
        "resume_summary": "\n".join(f"- {facts[fid]['text']}" for fid in summary_ids),
        "resume_bullets": bullets + body,
        "cover_letter": plan.get("cover_letter", ""),
        "hiring_manager_message": plan.get("hiring_manager_message", ""),
        "pitch": plan.get("pitch", ""),
        "method": plan.get("method", "unknown"),
    }
    package["antifab"] = check_package(package, base, jd_text)
    package["selected_fact_ids"] = summary_ids
    return package


def render_package_files(package: dict, base: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    facts = {f["id"]: f for f in base["facts"]}
    resume = [f"# Tailored resume — for {package['company']}: {package['title']}",
              f"Archetype: {package['archetype']} ({ARCHETYPE_NAMES.get(package['archetype'], '')})",
              f"Headline segment: {package['headline_segment']}", "",
              "## Summary — selected for this role (verbatim evidence)"]
    for b in package["resume_bullets"][:5]:
        resume.append(f"- {b['text']} <!-- {b['fact_id']} -->")
    resume += ["", "## Full record (archetype resume, verbatim)"]
    for b in package["resume_bullets"][5:]:
        resume.append(f"- {b['text']} <!-- {b['fact_id']} -->")
    (out_dir / "tailored_resume.md").write_text("\n".join(resume), encoding="utf-8")
    (out_dir / "cover_letter.md").write_text(package["cover_letter"], encoding="utf-8")
    (out_dir / "hiring_manager_message.md").write_text(package["hiring_manager_message"], encoding="utf-8")
    trace = ["# Evidence trace", "",
             "Every tailored claim below cites the exact source it came from.", ""]
    seen = []
    for b in package["resume_bullets"]:
        if b["fact_id"] not in seen:
            seen.append(b["fact_id"])
    for fid in seen:
        f = facts[fid]
        trace.append(f"- `{fid}` — {f['source_file']} line {f['source_line']}: {f['text']}")
    trace += ["", f"Anti-fabrication check: **{package['antifab']['status']}**",
              f"Failures: {package['antifab']['failures'] or 'none'}",
              f"Warnings: {package['antifab']['warnings'] or 'none'}"]
    (out_dir / "evidence_trace.md").write_text("\n".join(trace), encoding="utf-8")
    (out_dir / "package.json").write_text(json.dumps(package, indent=1), encoding="utf-8")
    return {"dir": str(out_dir), "antifab": package["antifab"]["status"]}
