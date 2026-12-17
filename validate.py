#!/usr/bin/env python3
"""ProvenAim validation harness.

Runs the full pipeline offline (deterministic mode) against synthetic
fixtures and asserts the invariants the product promises:
  1. Intake builds a sourced evidence base.
  2. A strong-fit JD scores at/above the tailor threshold; a JD carrying
     automatic no-go items (managing-managers requirement, below-bar comp)
     is gate-capped below it.
  3. A tailored package passes the anti-fabrication check.
  4. A deliberately fabricated bullet FAILS the anti-fabrication check.
  5. The CLI exposes no submit command (human-in-the-loop by design).
  6. The ledger funnel counts interviews as the success metric.

Exit 0 = all checks pass.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from provenaim import evidence as ev          # noqa: E402
from provenaim import score as score_mod      # noqa: E402
from provenaim import tailor as tailor_mod    # noqa: E402
from provenaim import track as track_mod      # noqa: E402
from provenaim.check import check_package     # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond:
        FAILURES.append(name)


def main() -> int:
    criteria = json.loads((ROOT / "criteria.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="provenaim-validate-"))

    base = ev.build_evidence_base([ROOT / "fixtures" / "resume_A1.txt"],
                                  ROOT / "fixtures" / "profile.md",
                                  tmp / "evidence.json")
    check("intake builds evidence base", base["fact_count"] >= 15,
          f"({base['fact_count']} facts)")
    check("facts carry source locations",
          all(f["source_file"] and f["source_line"] for f in base["facts"]))

    jd_strong = (ROOT / "fixtures" / "jd_strong.txt").read_text()
    jd_nogo = (ROOT / "fixtures" / "jd_nogo.txt").read_text()

    s1 = score_mod.score_job(base, jd_strong, "ExampleCo",
                             "VP of Engineering, AI Platform", criteria, use_llm=False)
    check("strong JD scores >= tailor threshold", s1["score"] >= criteria["tailor_threshold"],
          f"(score {s1['score']}, method {s1['scoring_method']})")
    check("strong JD has evidence for/against", bool(s1["evidence_for"]))

    s2 = score_mod.score_job(base, jd_nogo, "ExampleSoft",
                             "Director of Engineering", criteria, use_llm=False)
    check("no-go JD is gate-capped below threshold", s2["score"] < criteria["tailor_threshold"],
          f"(score {s2['score']}, cap {s2['gates']['score_cap']})")
    check("no-go JD flags managing-managers", "managing_managers_required" in s2["gates"]["hard_flags"])
    check("no-go JD flags below-bar comp", "comp_below_bar" in s2["gates"]["hard_flags"])

    pkg = tailor_mod.tailor_job(base, jd_strong, "ExampleCo",
                                "VP of Engineering, AI Platform", "A1", criteria, use_llm=False)
    check("tailored package passes anti-fabrication", pkg["antifab"]["status"] == "PASS",
          f"({pkg['antifab']['failures']})")
    out = tailor_mod.render_package_files(pkg, base, tmp / "pkg")
    check("package files rendered", (tmp / "pkg" / "tailored_resume.md").exists() and
          (tmp / "pkg" / "evidence_trace.md").exists())

    bad = json.loads(json.dumps(pkg))
    bad["resume_bullets"] = bad["resume_bullets"][:1] + [
        {"fact_id": bad["resume_bullets"][0]["fact_id"],
         "text": "Led a team of 900 engineers to deliver a $50 million AI programme"}]
    bad_res = check_package(bad, base, jd_strong)
    check("fabricated bullet FAILS anti-fabrication", bad_res["status"] == "FAIL")

    bad2 = json.loads(json.dumps(pkg))
    bad2["cover_letter"] = (bad2["cover_letter"] +
                            " Previously I managed a $12 million budget at Globex [A1-0001].")
    bad2_res = check_package(bad2, base, jd_strong)
    check("unsourced number in cover letter FAILS", bad2_res["status"] == "FAIL",
          f"({bad2_res['failures'][:1]})")

    cli_src = (ROOT / "provenaim" / "cli.py").read_text()
    check("CLI has no submit command", '"submit"' not in cli_src and "'submit'" not in cli_src)

    rows = []
    track_mod.upsert(rows, "ExampleCo", "VP", state="SCORED", score=4.5)
    track_mod.upsert(rows, "ExampleCo", "VP", state="INTERVIEW")
    f = track_mod.funnel(rows)
    check("ledger funnel counts interviews", f["interviews"] == 1 and f["success_metric"] == "interviews")

    r = subprocess.run([sys.executable, str(ROOT / "provenaim.py"), "score",
                        "--evidence", str(tmp / "evidence.json"),
                        "--jd", str(ROOT / "fixtures" / "jd_strong.txt"),
                        "--company", "ExampleCo", "--title", "VP", "--no-llm"],
                       capture_output=True, text=True, timeout=120)
    check("CLI score runs end-to-end", r.returncode == 0, f"(rc {r.returncode})")

    print(f"\nvalidate.py: {'ALL PASS' if not FAILURES else 'FAILURES: ' + ', '.join(FAILURES)}")
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    raise SystemExit(main())
