"""Deterministic gates: the standing screening criteria, in code.

These gates run before any model judgement. They encode the candidate's
hard rules (compensation bars, location patterns, automatic no-go items)
so a score can never quietly float past a failed gate: gates cap scores.
"""
import re

HIGH_COST_MARKERS = [
    "san francisco", "bay area", "san jose", "palo alto", "menlo park",
    "seattle", "los angeles", "san diego", "new york", "nyc",
    "boston", "santa clara", "redmond", "bellevue",
]

STAFFING_FIRMS = [
    "dice", "robert half", "teksystems", "insight global", "kforce",
    "randstad", "hays", "michael page",
]


def _money(s: str) -> float:
    return float(s.replace(",", ""))


def extract_comp(text: str) -> dict:
    """Find published salary ranges ($a - $b) in the posting."""
    ranges = []
    for m in re.finditer(r"\$\s?([\d]{2,3}(?:,?\d{3})+)\s*(?:-|–|—|to)\s*\$?\s?([\d]{2,3}(?:,?\d{3})+)", text):
        lo, hi = _money(m.group(1)), _money(m.group(2))
        if 50000 <= lo < hi <= 1500000:
            ranges.append((lo, hi))
    if not ranges:
        return {"published": False, "base_low": None, "base_high": None}
    lo, hi = max(ranges, key=lambda r: r[1])
    return {"published": True, "base_low": lo, "base_high": hi}


def detect_location(text: str) -> dict:
    t = text.lower()
    remote = bool(re.search(r"remote[-\s]?(first|us|usa|united states|work)|work from (home|anywhere)|fully remote|work remotely|remote option", t))
    hybrid = re.search(r"hybrid", t)
    hybrid_days = None
    m = re.search(r"(\d)\s*days?\s*(?:a|per)\s*week", t)
    if hybrid and m:
        hybrid_days = int(m.group(1))
    city = None
    for c in HIGH_COST_MARKERS:
        if c in t:
            city = c
            break
    if remote and not hybrid:
        pattern = "remote"
    elif hybrid:
        pattern = "hybrid"
    else:
        pattern = "onsite_or_unstated"
    return {"pattern": pattern, "hybrid_days": hybrid_days,
            "high_cost_marker": city, "remote_mentioned": remote}


def _section_has(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.I))


def run_gates(text: str, company: str, criteria: dict) -> dict:
    """Return gate results. `caps` limits the final score; `hard_flags`
    are automatic no-go items found in the posting text."""
    t = text.lower()
    gates: dict = {}
    hard_flags: list[str] = []
    soft_flags: list[str] = []

    # --- compensation ---
    comp = extract_comp(text)
    loc = detect_location(text)
    bar = criteria["comp"]
    if comp["published"]:
        if loc["high_cost_marker"]:
            need_base = bar["high_cost_base_min"] - bar["near_miss_tolerance"]
            ok_base = comp["base_high"] >= need_base
            # Total comp: look for bonus/equity percentages or eligibility.
            pct = [int(x) for x in re.findall(r"(\d{1,2})\s*%\s*(?:of salary|annual incentive|equity|target)", t)]
            if pct:
                total_top = comp["base_high"] * (1 + sum(pct) / 100.0)
                total_ok = total_top >= bar["high_cost_total_min"] - bar["near_miss_tolerance"]
                total_note = f"estimated total at top base with stated incentive/equity percentages: ${total_top:,.0f}"
            elif re.search(r"bonus|equity|stock|rsu", t):
                total_ok = None
                total_note = "bonus/equity mentioned without percentages; total unverifiable (Dec-04 policy: not a block)"
            else:
                total_ok = False
                total_note = "no bonus/equity component found in posting"
            comp_ok = ok_base and (total_ok is not False)
            gates["comp"] = {"status": "pass" if comp_ok else "fail",
                              "detail": f"published ${comp['base_low']:,.0f}-${comp['base_high']:,.0f}; high-cost bar base>=${bar['high_cost_base_min']:,} and total>=${bar['high_cost_total_min']:,}; {total_note}"}
            if not comp_ok:
                hard_flags.append("comp_below_high_cost_bar")
        else:
            ok = comp["base_high"] >= bar["standard_top_min"] - bar["near_miss_tolerance"]
            gates["comp"] = {"status": "pass" if ok else "fail",
                              "detail": f"published ${comp['base_low']:,.0f}-${comp['base_high']:,.0f}; standard bar: top of range >= ${bar['standard_top_min']:,}"}
            if not ok:
                hard_flags.append("comp_below_bar")
    else:
        gates["comp"] = {"status": "unverified",
                         "detail": "no published range; per 2026-12-04 policy this does not block; state the $250,000-$350,000 expectation in the application"}

    # --- location ---
    if loc["pattern"] == "remote":
        gates["location"] = {"status": "pass", "detail": "remote pattern"}
    elif loc["pattern"] == "hybrid":
        gates["location"] = {"status": "needs_approval",
                             "detail": f"hybrid pattern ({loc['hybrid_days'] or 'unspecified'} days/week) is not a standing approved pattern; the candidate's per-role approval is required before submitting"}
        soft_flags.append("location_needs_approval")
    else:
        gates["location"] = {"status": "needs_approval",
                             "detail": "no remote pattern stated (onsite or unstated); the candidate's per-role approval is required before submitting"}
        soft_flags.append("location_needs_approval")
    gates["location"]["detected"] = loc

    # --- automatic no-go items ---
    if _section_has(t, r"(leading|managing|manage|led|lead)\s+(?:of\s+)?(?:\w+\s+){0,2}?managers\b") or \
       _section_has(t, r"\d+\s*years?\s+(?:of\s+)?leading managers") or \
       _section_has(t, r"second[-\s]line (manager|management)"):
        hard_flags.append("managing_managers_required")
        gates["managing_managers"] = {"status": "fail",
            "detail": "posting requires leading/managing managers; the candidate has never had a direct report who was a people manager (profile record)"}
    if _section_has(t, r"(deep|required|expert).{0,40}(ehr|hipaa|phi)\b.{0,30}(required|knowledge|expertise)") or \
       _section_has(t, r"(ehr|hipaa)\s+(experience|knowledge|expertise)\s+(is\s+)?required"):
        hard_flags.append("ehr_hipaa_hard_requirement")
        gates["ehr_hipaa"] = {"status": "fail",
            "detail": "posting hard-requires EHR/HIPAA depth; not evidenced in the candidate record"}
    if _section_has(t, r"cloud[^.]{0,60}\b(aws|gcp|google cloud)\b[^.]{0,40}\brequired\b") and "azure" not in t.split("required")[0][-200:]:
        soft_flags.append("possible_cloud_mismatch_check_manually")
    if company.lower() in STAFFING_FIRMS or _section_has(t, r"staffing (firm|agency|company)"):
        hard_flags.append("staffing_firm")
    if _section_has(t, r"(pre[-\s]?sales|sales engineer).{0,30}(quota|core|primary)"):
        soft_flags.append("possible_presales_core")

    gates["hard_flags"] = hard_flags
    gates["soft_flags"] = soft_flags

    # --- score cap from gates ---
    cap = 5.0
    if "comp_below_bar" in hard_flags or "comp_below_high_cost_bar" in hard_flags:
        cap = min(cap, 2.0)
    if "managing_managers_required" in hard_flags:
        cap = min(cap, 2.5)
    if "ehr_hipaa_hard_requirement" in hard_flags:
        cap = min(cap, 2.5)
    if "staffing_firm" in hard_flags:
        cap = min(cap, 1.5)
    if "location_needs_approval" in soft_flags:
        cap = min(cap, 4.4)
    gates["score_cap"] = cap
    return gates
