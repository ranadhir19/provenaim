"""Evidence base: intake of resume variants + profile facts.

Every fact is a single sourced unit (one resume line/bullet or one profile
line) with a stable ID and its source location (file + line number), so any
later tailored claim can cite exactly where it came from.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


def _resume_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            out = subprocess.run(
                ["pdftotext", "-layout", str(path), "-"],
                capture_output=True, text=True, timeout=60, check=True,
            )
            return out.stdout
        except Exception:
            try:
                from pypdf import PdfReader  # type: ignore
                reader = PdfReader(str(path))
                return "\n".join((p.extract_text() or "") for p in reader.pages)
            except Exception as exc:  # pragma: no cover
                raise RuntimeError(f"cannot extract text from {path}: {exc}")
    return path.read_text(encoding="utf-8", errors="replace")


_NOISE = re.compile(r"^\s*(page\s+\d+|\d+\s*$)", re.I)


def extract_facts(path: Path, source_label: str) -> list[dict]:
    """Split a resume/profile document into sourced fact units."""
    text = _resume_text(path)
    facts = []
    for i, raw in enumerate(text.splitlines(), start=1):
        line = re.sub(r"\s+", " ", raw).strip(" \t•-*·")
        if len(line) < 18 or _NOISE.match(line):
            continue
        if re.fullmatch(r"[\W_]+", line):
            continue
        fid = f"{source_label}-{i:04d}"
        facts.append({
            "id": fid,
            "text": line,
            "source_file": path.name,
            "source_line": i,
            "sha1": hashlib.sha1(line.encode()).hexdigest()[:10],
        })
    return facts


def build_evidence_base(resume_paths: list[Path], profile_path: Path | None,
                        out_path: Path) -> dict:
    facts: list[dict] = []
    for p in resume_paths:
        label = p.stem
        # Shorten variant label: Ranadhir_Ghosh_Resume_A1_... or resume_A1 -> A1
        m = re.search(r"(A\d)(?:_|$|-)", p.stem)
        if m:
            label = m.group(1)
        facts.extend(extract_facts(p, label))
    if profile_path and profile_path.exists():
        facts.extend(extract_facts(profile_path, "PROFILE"))
    base = {
        "fact_count": len(facts),
        "sources": sorted({f["source_file"] for f in facts}),
        "facts": facts,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(base, indent=1), encoding="utf-8")
    return base


def load_evidence_base(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


_STOP = set("the and for with our your you are will this that from have has "
            "who can all any per etc including include required experience "
            "years year work working team teams role roles job".split())


def keywords(text: str) -> set[str]:
    toks = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text.lower())
    out = set()
    for t in toks:
        t = t.strip(".-")
        if t.endswith("s") and len(t) > 3:
            t = t[:-1]  # light stemming: roadmaps -> roadmap, systems -> system
        if t not in _STOP and len(t) > 2:
            out.add(t)
    return out


def match_facts(base: dict, jd_text: str, limit: int = 40) -> list[dict]:
    """Rank evidence facts by keyword overlap with the JD."""
    jd_kw = keywords(jd_text)
    scored = []
    for f in base["facts"]:
        fk = keywords(f["text"])
        overlap = jd_kw & fk
        if len(overlap) >= 2:
            scored.append((len(overlap), f, sorted(overlap)))
    scored.sort(key=lambda x: -x[0])
    out = []
    for n, f, ov in scored[:limit]:
        out.append({**f, "overlap": ov, "overlap_count": n})
    return out
