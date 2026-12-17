"""ProvenAim command line.

Commands:
  intake   --resumes A.pdf B.pdf --profile profile.md --out data/evidence.json
  score    --evidence data/evidence.json --jd jd.txt --company X --title Y [--no-llm]
  tailor   --evidence data/evidence.json --jd jd.txt --company X --title Y --archetype A1 --out DIR
  check    --package DIR/package.json --evidence data/evidence.json --jd jd.txt
  track    --ledger data/ledger.json [--export-md ledger.md]

There is deliberately NO submit command. ProvenAim prepares; a human submits.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from provenaim import evidence as ev  # noqa: E402
from provenaim import score as score_mod  # noqa: E402
from provenaim import tailor as tailor_mod  # noqa: E402
from provenaim import track as track_mod  # noqa: E402
from provenaim.check import check_package  # noqa: E402


def _criteria(path: str | None) -> dict:
    p = Path(path) if path else ROOT / "criteria.json"
    return json.loads(p.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="provenaim")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("intake")
    p.add_argument("--resumes", nargs="+", required=True)
    p.add_argument("--profile")
    p.add_argument("--out", required=True)

    p = sub.add_parser("score")
    p.add_argument("--evidence", required=True)
    p.add_argument("--jd", required=True)
    p.add_argument("--company", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--criteria")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--model")
    p.add_argument("--out")

    p = sub.add_parser("tailor")
    p.add_argument("--evidence", required=True)
    p.add_argument("--jd", required=True)
    p.add_argument("--company", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--archetype", required=True)
    p.add_argument("--criteria")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--model")
    p.add_argument("--out", required=True)

    p = sub.add_parser("check")
    p.add_argument("--package", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--jd", required=True)

    p = sub.add_parser("track")
    p.add_argument("--ledger", required=True)
    p.add_argument("--export-md")

    args = ap.parse_args(argv)

    if args.cmd == "intake":
        base = ev.build_evidence_base([Path(r) for r in args.resumes],
                                      Path(args.profile) if args.profile else None,
                                      Path(args.out))
        print(json.dumps({"fact_count": base["fact_count"], "sources": base["sources"]}))
        return 0

    if args.cmd == "score":
        base = ev.load_evidence_base(Path(args.evidence))
        jd = Path(args.jd).read_text(encoding="utf-8", errors="replace")
        res = score_mod.score_job(base, jd, args.company, args.title,
                                  _criteria(args.criteria),
                                  use_llm=not args.no_llm, model=args.model)
        if args.out:
            Path(args.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("company", "title", "score", "score_raw",
                                              "recommendation", "scoring_method", "one_line") if k in res}, indent=1))
        return 0

    if args.cmd == "tailor":
        base = ev.load_evidence_base(Path(args.evidence))
        jd = Path(args.jd).read_text(encoding="utf-8", errors="replace")
        pkg = tailor_mod.tailor_job(base, jd, args.company, args.title,
                                    args.archetype, _criteria(args.criteria),
                                    use_llm=not args.no_llm, model=args.model)
        out = tailor_mod.render_package_files(pkg, base, Path(args.out))
        print(json.dumps({"package_dir": out["dir"], "antifab": out["antifab"],
                          "method": pkg["method"]}))
        return 0 if out["antifab"] == "PASS" else 3

    if args.cmd == "check":
        base = ev.load_evidence_base(Path(args.evidence))
        jd = Path(args.jd).read_text(encoding="utf-8", errors="replace")
        pkg = json.loads(Path(args.package).read_text(encoding="utf-8"))
        res = check_package(pkg, base, jd)
        print(json.dumps(res, indent=1))
        return 0 if res["status"] == "PASS" else 3

    if args.cmd == "track":
        rows = track_mod.load_ledger(Path(args.ledger))
        if args.export_md:
            Path(args.export_md).write_text(track_mod.export_markdown(rows), encoding="utf-8")
        print(json.dumps(track_mod.funnel(rows), indent=1))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
