"""Double blind audit of the 120 seasons by two AI reviewers. Criteria: docs/poc2/AUDIT_CRITERIA.md.

``deliver/`` holds the only files that a reviewer may see. The original answers stay in ``private/``.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

from ..config import REPO_ROOT, VALIDATION_DIR
from ..report import read_csv, write_csv
from . import review

REVIEWERS = ("claude", "chatgpt")
BATCH, BATCHES = 20, 6
THRESHOLD = 0.95  # the original one: docs/poc2/REVIEW_GUIDE.md and DECISION.md
CASE = ("tid", "url", "title", "broadcast_start", "channel", "episodes", "candidate", "candidate_title",
        "candidate_start", "candidate_end", "candidate_episodes")
ANSWER = ("proposal", "coverage", "other_record", "evidence", "confidence", "notes")
CONFIDENCE = {"high", "medium", "low"}
DECLARATION = {"reviewer": "", "started": "", "finished": "", "web_access": None, "saw_previous_answers": None, "incidents": ""}
INSTRUCTIONS = REPO_ROOT / "docs" / "poc2" / "AUDIT_INSTRUCTIONS.md"
LABELS = VALIDATION_DIR / "poc2" / "season_labels_v2.csv"
PROMPT = """\
Te adjunto season-review.zip, un paquete con 120 fichas de temporadas de anime para investigar.

1. Descomprímelo y lee INSTRUCTIONS.md entero antes de empezar.
2. Confirma que puedes consultar la web. Si no puedes, dímelo y no sigas.
3. Haz solo el lote 1: investiga cada ficha en la web y entrégame answers/batch_1.csv completo, como archivo descargable.

Después te pediré los demás lotes, uno a uno. Trabaja solo con el paquete y con tus propias búsquedas.

--- Para cada lote siguiente, enviar solo esta línea, cambiando el número: ---
Continúa con el lote 2, con las mismas instrucciones.

--- Tras el lote 6: ---
Rellena declaration.json según INSTRUCTIONS.md y entrégamelo.
"""


def _csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def package_files(sheet: list[dict], instructions: str) -> dict[str, str]:
    """Everything that the reviewers receive. Columns are copied by name: nothing else can slip in."""
    if len(sheet) != BATCH * BATCHES or len({r["tid"] for r in sheet}) != len(sheet):
        raise ValueError(f"the original sheet must have {BATCH * BATCHES} different rows")
    files = {"INSTRUCTIONS.md": instructions.replace("\r\n", "\n"), "declaration.json": json.dumps(DECLARATION, indent=2) + "\n"}
    cases = [{"case": n, **{c: r[c] for c in CASE}} for n, r in enumerate(sheet, 1)]
    for b in range(BATCHES):
        part = cases[b * BATCH:(b + 1) * BATCH]
        files[f"cases/batch_{b + 1}.csv"] = _csv(part)
        files[f"answers/batch_{b + 1}.csv"] = _csv([{"case": r["case"], "tid": r["tid"], **dict.fromkeys(ANSWER, "")} for r in part])
    return files


def zip_bytes(files: dict[str, str]) -> bytes:
    """Same files, same bytes: the published hash identifies what was delivered."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"season-review/{name}", (2026, 12, 30, 0, 0, 0))
            info.create_system, info.external_attr = 3, 0o644 << 16
            z.writestr(info, files[name].encode("utf-8"))
    return out.getvalue()


def prepare(root: Path, original: Path) -> dict[str, str]:
    """Write deliver/, private/ and the empty returned/ folders. Returns the hashes to publish."""
    if any((root / "returned").rglob("*.csv")):
        raise SystemExit(f"{root / 'returned'} already has answers: the package can no longer change")
    sheet, labels = read_csv(original), read_csv(LABELS)
    if {r["tid"] for r in sheet} != {r["tid"] for r in labels}:
        raise SystemExit("the original sheet and the original answers do not describe the same rows")
    package = zip_bytes(package_files(sheet, INSTRUCTIONS.read_text(encoding="utf-8")))
    deliver, private = root / "deliver", root / "private"
    for folder in (deliver, private, *(root / "returned" / who for who in REVIEWERS)):
        folder.mkdir(parents=True, exist_ok=True)
    (deliver / "season-review.zip").write_bytes(package)
    (deliver / "PROMPT.txt").write_text(PROMPT, encoding="utf-8", newline="\n")
    (private / "original_answers.csv").write_bytes(LABELS.read_bytes())
    (private / "original_sheet.csv").write_bytes(original.read_bytes())
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (deliver / "season-review.zip", deliver / "PROMPT.txt",
                      private / "original_answers.csv", private / "original_sheet.csv")}


def load_answers(folder: Path) -> tuple[list[dict], dict]:
    rows = []
    for path in sorted(folder.glob("batch_*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as fh:
            rows += [{k: (v or "").strip() for k, v in r.items() if isinstance(k, str) and not isinstance(v, list)}
                     for r in csv.DictReader(fh)]
    path = folder / "declaration.json"
    return rows, json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def invalid(rows: list[dict], declaration: dict, classes: dict[str, str]) -> list[str]:
    """Reasons why an audit cannot be compared yet. None of them reveals an expected answer."""
    out = []
    if declaration.get("web_access") is not True:
        out.append("declaration: web access not confirmed")
    if declaration.get("saw_previous_answers") is not False:
        out.append("declaration: independence not confirmed")
    if missing := {"tid", *ANSWER} - set.intersection(*(set(r) for r in rows)) if rows else {"tid", *ANSWER}:
        return [*out, f"missing files or columns: {', '.join(sorted(missing))}"]
    tids = [r["tid"] for r in rows]
    if sorted(tids) != sorted(classes):
        out.append(f"{len(set(classes) - set(tids))} rows missing, {len(tids) - len(set(tids) & set(classes))} repeated or unknown")
    for r in rows:
        if not r["proposal"] or not r["coverage"]:
            out.append(f"{r['tid']}: not answered")
        if "http" not in r["evidence"]:
            out.append(f"{r['tid']}: evidence has no link")
        if r["confidence"] not in CONFIDENCE:
            out.append(f"{r['tid']}: confidence must be high, medium or low")
        if review.UNSURE in (r["proposal"], r["coverage"]) and not r["notes"]:
            out.append(f"{r['tid']}: explain the doubt in notes")
    return out + review.problems(rows, classes)


def criteria(who: str, original: list[dict], rows: list[dict]) -> list[dict]:
    """C1, C2 and C3 for one reviewer. An unsure answer only agrees with another unsure answer."""
    with_proposal = [r for r in original if r["proposal"] != review.NO_PROPOSAL]
    everything = {r["question"]: r for r in review.agreement(original, rows)}
    judged = review.agreement(with_proposal, rows)[0]
    return [{"reviewer": who, "criterion": name, "same": r["same"], "rows": r["rows"], "value": r["value"],
             "ci95_low": r["ci95_low"], "ci95_high": r["ci95_high"], "threshold": THRESHOLD,
             "met": int(r["same"] >= THRESHOLD * r["rows"]), "differences": r["differences"]}
            for name, r in (("C1_proposal_all", everything["proposal"]), ("C2_proposal_with_candidate", judged),
                            ("C3_coverage_all", everything["coverage"]))]


def compare(root: Path, classes: dict[str, str]) -> tuple[dict[str, list[dict]], dict[str, list[dict]], bool]:
    """Nothing is measured until both audits are complete and valid, so no partial result can influence the other."""
    original = read_csv(root / "private" / "original_answers.csv")
    if original != read_csv(LABELS):
        raise SystemExit("the original answers have changed since the package was made")
    answers, faults = {}, []
    for who in REVIEWERS:
        answers[who], declaration = load_answers(root / "returned" / who)
        faults += [f"{who}: {x}" for x in invalid(answers[who], declaration, classes)]
    if faults:
        raise SystemExit("the audit is not valid yet; nothing has been compared:\n" + "\n".join(faults))
    checks = [row for who in REVIEWERS for row in criteria(who, original, answers[who])]
    first, second = (answers[who] for who in REVIEWERS)
    by_tid = [{r["tid"]: r for r in rows} for rows in (original, first, second)]
    differences = [{"tid": tid, "question": q, **dict(zip(("original", *REVIEWERS), got))}
                   for tid in by_tid[0] for q in ("proposal", "coverage")
                   if len(set(got := [rows[tid][q] for rows in by_tid])) > 1]
    write_csv(root / "private" / "differences.csv", differences or [{"tid": "", "question": "", "original": ""}])
    return {"criteria": checks, "between_reviewers": review.agreement(first, second)}, answers, all(r["met"] for r in checks)
