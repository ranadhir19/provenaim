"""Applications ledger.

States are exact and are never blurred: SCORED is not an application and
PACKAGE_PREPARED is not a submission. SUBMITTED can only be recorded by a
human action outside this tool (the tool has no submit function at all).
The success metric is interviews, not application count.
"""
import json
from datetime import date
from pathlib import Path

STATES = ["SCORED", "PACKAGE_PREPARED", "SUBMITTED", "SCREEN", "INTERVIEW",
          "OFFER", "REJECTED", "CLOSED", "SKIPPED"]


def load_ledger(path: Path) -> list[dict]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def save_ledger(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")


def upsert(rows: list[dict], company: str, title: str, **fields) -> dict:
    for r in rows:
        if r["company"].lower() == company.lower() and r["title"].lower() == title.lower():
            r.update(fields)
            return r
    row = {"company": company, "title": title, "date": str(date.today()), **fields}
    rows.append(row)
    return row


def funnel(rows: list[dict]) -> dict:
    counts = {s: 0 for s in STATES}
    for r in rows:
        counts[r.get("state", "SCORED")] = counts.get(r.get("state", "SCORED"), 0) + 1
    submitted = sum(counts[s] for s in ("SUBMITTED", "SCREEN", "INTERVIEW", "OFFER", "REJECTED"))
    return {"counts": counts, "submitted": submitted,
            "interviews": counts["INTERVIEW"] + counts["OFFER"],
            "success_metric": "interviews"}


def export_markdown(rows: list[dict]) -> str:
    out = ["# ProvenAim ledger export", "",
           "| Date | Company | Role | Score | State | Package | Notes |",
           "|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda x: -(x.get("score") or 0)):
        out.append(f"| {r.get('date','')} | {r['company']} | {r['title']} | "
                   f"{r.get('score','')} | {r.get('state','')} | "
                   f"{r.get('package','')} | {r.get('notes','')} |")
    f = funnel(rows)
    out += ["", f"Funnel: {f['counts']}", f"Interviews (the success metric): {f['interviews']}"]
    return "\n".join(out)
