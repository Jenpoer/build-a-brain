"""`brain check`: is the brain sound enough to publish? And its reviewed connections.

Checks, without changing anything:
- every link in every page points at a page or file that exists;
- every reviewed connection in knowledge/relationships.json joins two pages that exist,
  has a `type` and a `reason`, is not a page connected to itself or a duplicate, and does
  not use a navigation page (home, contents, a node's page list) as an end;
- every page has a title, and no `aliases` name is used twice or is another page's name.

CI runs it before building the site, so a broken brain is not published.

Reviewed connections are knowledge/relationships.json, a list of
    {"source": "brain/A.md", "target": "brain/B.md", "type": "uses-method",
     "reason": "Describes a calculation step in a DFT workflow."}
`brain update` writes each page's connections as its "Knowledge connections" section;
the home graph draws them as solid lines.
"""

from __future__ import annotations

import json
import posixpath
import re
from urllib.parse import unquote

from brain.links import find_targets, is_external, split_anchor
from brain.pages import set_block, split_front_matter
from brain.project import Brain

RELATIONSHIPS = "knowledge/relationships.json"
# The section brains made before `brain update` wrote it used (a script of their own).
LEGACY_RE = re.compile(r"\n*<!-- knowledge-connections:start -->.*?<!-- knowledge-connections:end -->\n*", re.S)


def relationships(brain: Brain) -> tuple[list[dict], str | None]:
    """The reviewed connections, and an error if the file cannot be read."""
    path = brain.root / RELATIONSHIPS
    if not path.is_file():
        return [], None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [], f"{RELATIONSHIPS} is not valid JSON: {exc}"
    if not isinstance(data, list):
        return [], f"{RELATIONSHIPS} must be a list of connections"
    return [r for r in data if isinstance(r, dict)], None


def _pages(brain: Brain) -> dict[str, str]:
    out = {}
    for p in sorted(brain.vault.rglob("*.md")):
        rel = p.relative_to(brain.vault).as_posix()
        if not any(part.startswith(".") for part in rel.split("/")):
            out[rel] = p.read_text(encoding="utf-8", errors="replace")
    return out


def check(brain: Brain) -> tuple[list[str], dict]:
    """(problems, counts). No problems means the brain can be published."""
    from brain.moves import SVG_HREF_RE, _files, _resolve
    pages = _pages(brain)
    files = _files(brain)
    fronts = {p: split_front_matter(t)[0] for p, t in pages.items()}
    errors: list[str] = []

    for p, text in pages.items():
        if not fronts[p].get("title") and p != "index.md":
            errors.append(f"{p}: no title")
        dests = [t.dest for t in find_targets(text)] + [m.group(2) for m in SVG_HREF_RE.finditer(text)]
        for dest in dests:
            if is_external(dest) or dest.startswith("#") or dest.startswith("mailto:"):
                continue
            path = split_anchor(dest)[0]
            if not path.strip():
                continue
            found = _resolve(path, posixpath.dirname(p), files)
            if found is None:
                errors.append(f"{p}: link to `{unquote(path)}`, which does not exist")
            elif found[0].startswith("private/") and not p.startswith("private/"):
                errors.append(f"{p}: link to `{found[0]}`, which is private (not published): cite it instead")

    names = {p[:-3].lower() for p in pages} | {posixpath.basename(p)[:-3].lower() for p in pages}
    aliases: dict[str, str] = {}
    for p, front in fronts.items():
        for a in front.get("aliases") or []:
            key = str(a).lower()
            if key in aliases and aliases[key] != p:
                errors.append(f"{p}: alias `{a}` is also an alias of {aliases[key]}")
            elif key in names and key not in (p[:-3].lower(), posixpath.basename(p)[:-3].lower()):
                errors.append(f"{p}: alias `{a}` is the name of another page")
            aliases[key] = p

    rel, problem = relationships(brain)
    if problem:
        errors.append(problem)
    seen = set()
    for r in rel:
        key = (r.get("source"), r.get("target"))
        label = f"connection {key[0]} -> {key[1]}"
        if key in seen:
            errors.append(f"{label}: listed twice")
        seen.add(key)
        for end in key:
            if end not in pages:
                errors.append(f"{label}: `{end}` is not a page")
            elif fronts[end].get("knowledge_role") == "navigation":
                errors.append(f"{label}: `{end}` is a navigation page")
        if key[0] == key[1]:
            errors.append(f"{label}: a page connected to itself")
        if not r.get("type") or not r.get("reason"):
            errors.append(f"{label}: needs a type and a reason")
    return errors, {"pages": len(pages), "connections": len(rel), "aliases": len(aliases)}


def connections_section(brain: Brain, page: str, rel: list[dict], titles: dict[str, str]) -> str:
    """A page's reviewed connections, as its "Knowledge connections" section."""
    rows = [r for r in rel if r.get("source") == page and r.get("target") in titles]
    if not rows:
        return ""
    lines = ["## Knowledge connections", ""]
    for r in rows:
        kind = str(r.get("type") or "related").replace("-", " ")
        reason = f" — {r['reason']}" if r.get("reason") else ""
        lines.append(f"- **{kind}:** [{titles[r['target']]}](<{r['target']}>){reason}")
    return "\n".join(lines)


def write_connections(brain: Brain, texts: dict[str, str], titles: dict[str, str],
                      writes: dict[str, str]) -> int:
    """Put each page's "Knowledge connections" section in `writes` (pages -> new text):
    written by `brain update`, between <!-- brain:connections start/end -->, replacing the
    section a brain's own script used to write. Returns how many pages have one."""
    rel, _problem = relationships(brain)
    count = 0
    for p, text in texts.items():
        current = writes.get(p, text)
        base = LEGACY_RE.sub("\n", current).rstrip("\n") + "\n" if LEGACY_RE.search(current) else current
        body = connections_section(brain, p, rel, titles)
        count += bool(body)
        new = set_block(base, "connections", body)
        if new != text:
            writes[p] = new
    return count

