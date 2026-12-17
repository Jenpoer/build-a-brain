"""Published papers are shared only if they are open access.

A PDF in vault/raw/ that looks like a published paper (a DOI, a publisher, a copyright
notice) but carries no open-access licence (Creative Commons, "open access") is moved to the
same folders under vault/private/, which git ignores: it stays on this computer, is never
committed or published, and backing up vault/private/ keeps it. Run by `brain update` and
`brain sync`, which say which PDFs they moved (`--silent` leaves that out).

PDFs that do not look published (a team's own documents) are shared as usual. A PDF the
check gets wrong can be listed under `publish:` in brain.yml (paths under vault/raw/), and
is then always shared.

A note about a paper kept private can still be published: it cites the paper (title,
authors, DOI) and keeps `harvested_from: private/...`, but does not link the file, which is
not on the site. When the PDF reserves text and data mining or AI-training rights, an AI
assistant writes the citation only and leaves the summary to a person.
"""

from __future__ import annotations

import hashlib
import re

from brain.project import Brain

OPEN_RE = re.compile(r"creative\s*commons|\bcc[\s-]?by\b|\bcc0\b|open\s+access|licensed\s+under\s+a?\s*cc",
                     re.I)
PUBLISHED_RE = re.compile(r"doi\.org/10\.|\bdoi:\s*10\.|©|\(c\)\s*\d{4}|copyright\s+(?:©\s*)?\d{4}"
                          r"|all\s+rights\s+(?:are\s+)?reserved|elsevier|springer|wiley|taylor\s*&\s*francis"
                          r"|american\s+chemical\s+society|american\s+physical\s+society|iop\s+publishing"
                          r"|royal\s+society\s+of\s+chemistry|nature\s+publishing|ieee", re.I)
RESERVED_RE = re.compile(r"text\s+and\s+data\s+mining|ai\s+training", re.I)


def read_text(path) -> str | None:
    """The text of a PDF's first two and last pages, and its metadata; None if unreadable."""
    return read_text_bytes(path.read_bytes())


def read_text_bytes(data: bytes) -> str | None:
    import io
    try:
        import pypdf
    except ImportError:
        return None
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        pages = list(reader.pages)
        chosen = pages[:2] + (pages[-1:] if len(pages) > 2 else [])
        text = "\n".join((p.extract_text() or "") for p in chosen)
        meta = " ".join(str(v) for v in (reader.metadata or {}).values())
        return f"{meta}\n{text}"
    except Exception:  # noqa: BLE001  (a damaged or encrypted PDF)
        return None


def classify(text: str | None) -> str:
    """open, internal (does not look published), withheld (published, not open access),
    reserved (withheld, and the publisher reserves text and data mining or AI training),
    or unknown (unreadable)."""
    if text is None:
        return "unknown"
    if OPEN_RE.search(text):
        return "open"
    if not PUBLISHED_RE.search(text):
        return "internal"
    return "reserved" if RESERVED_RE.search(text) else "withheld"


def keep_private(brain: Brain) -> tuple[list[str], list[str]]:
    """Move published, non-open-access PDFs from vault/raw/ to vault/private/ (same folders).
    Returns (lines to show, unreadable PDFs). Decisions are remembered in brain.lock by the
    file's fingerprint, so each PDF is read once."""
    from brain import flat, moves
    raw = brain.vault / flat.FILES
    if not raw.is_dir():
        return [], []
    publish = {str(p).strip("/").removeprefix("vault/") for p in brain.config.get("publish") or []}
    seen = brain.lock.get("pdfs") if isinstance(brain.lock.get("pdfs"), dict) else {}
    mapping, kinds, unknown = {}, {}, []
    for path in sorted(raw.rglob("*")):
        if path.suffix.lower() != ".pdf" or not path.is_file():
            continue
        rel = path.relative_to(brain.vault).as_posix()
        if rel in publish:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        known = seen.get(digest)
        kind = known or classify(read_text(path))
        seen[digest] = kind
        if kind == "unknown":
            unknown.append(rel)
        elif kind in ("withheld", "reserved"):
            mapping[rel] = flat.PRIVATE + rel[len(flat.FILES):]
            kinds[rel] = kind
    brain.lock["pdfs"] = seen
    if not mapping:
        brain.save_lock()
        return [], unknown
    moves.apply_moves(brain, mapping)
    lines = [f"{len(mapping)} published PDFs are not open access: moved to vault/{flat.PRIVATE}/ "
             "(this computer only, never committed or published):"]
    for old, new in mapping.items():
        note = "; publisher reserves text and data mining / AI training" if kinds[old] == "reserved" else ""
        lines.append(f"  {old} -> {new}{note}")
    lines.append("  If one is open access after all, list it under `publish:` in brain.yml.")
    return lines, unknown
