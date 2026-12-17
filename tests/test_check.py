"""brain check, reviewed connections on pages, and links repaired from redirects."""

import json

from brain import build, check, moves, project, structure
from brain.cli import main
from test_brain import brain_dir, wiki  # noqa: F401  (fixtures)
from test_flat import flattened


def relate(brain_dir, rows):
    (brain_dir / "knowledge").mkdir(exist_ok=True)
    (brain_dir / "knowledge" / "relationships.json").write_text(json.dumps(rows), encoding="utf-8")


def test_check_passes_a_sound_brain_and_reports_problems(brain_dir, wiki, capsys):
    flattened(brain_dir, wiki)
    relate(brain_dir, [{"source": "brain/Getting-started.md", "target": "brain/Installing.md",
                        "type": "uses-method", "reason": "Installing comes first."}])
    assert main(["--root", str(brain_dir), "check"]) == 0
    assert "all links and connections resolve" in capsys.readouterr().out
    page = brain_dir / "vault" / "brain" / "Scratch.md"
    page.write_text(page.read_text(encoding="utf-8") + "\nSee [gone](brain/Nowhere.md).\n")
    relate(brain_dir, [{"source": "brain/Getting-started.md", "target": "brain/Missing.md", "type": "input"},
                       {"source": "brain/Getting-started.md", "target": "brain/Getting-started.md",
                        "type": "x", "reason": "y"}])
    errors, counts = check.check(project.load(brain_dir))
    text = "\n".join(errors)
    assert "brain/Scratch.md: link to `brain/Nowhere.md`, which does not exist" in text
    assert "`brain/Missing.md` is not a page" in text and "needs a type and a reason" in text
    assert "a page connected to itself" in text
    assert counts["connections"] == 2
    assert main(["--root", str(brain_dir), "check"]) == 1


def test_update_writes_connections_and_replaces_a_scripts_section(brain_dir, wiki):
    flattened(brain_dir, wiki)
    page = brain_dir / "vault" / "brain" / "Getting-started.md"
    page.write_text(page.read_text(encoding="utf-8") + "\n<!-- knowledge-connections:start -->\n## Knowledge connections\n\n"
                    "- old\n<!-- knowledge-connections:end -->\n")
    relate(brain_dir, [{"source": "brain/Getting-started.md", "target": "brain/Installing.md",
                        "type": "uses-method", "reason": "Installing comes first."}])
    structure.refresh(project.load(brain_dir))
    text = page.read_text(encoding="utf-8")
    assert "knowledge-connections:start" not in text and "- old" not in text
    assert ("<!-- brain:connections start -->\n## Knowledge connections\n\n- **uses method:** "
            "[Installing](<brain/Installing.md>) — Installing comes first.") in text
    # the section does not make the imported page count as edited
    b = project.load(brain_dir)
    record = b.lock["sources"]["proj-wiki"]["files"]["brain/Getting-started.md"]
    from brain.pages import unedited
    assert unedited(page.read_bytes(), record["sha"])
    relate(brain_dir, [])
    structure.refresh(project.load(brain_dir))
    assert "brain:connections" not in page.read_text(encoding="utf-8")


def test_links_to_old_paths_are_repaired_also_in_svg_charts(brain_dir, wiki):
    flattened(brain_dir, wiki)
    v = brain_dir / "vault"
    page = v / "brain" / "Scratch.md"
    page.write_text(page.read_text(encoding="utf-8") + '\n<svg data-brain-inline><a href="team-wiki/Guides/Installing.md">'
                    "<text>x</text></a></svg>\nAnd [old](nodes/workflows/Guides/Installing.md).\n")
    out = moves.follow_redirects(project.load(brain_dir))
    assert out and "2 links to old paths repaired" in out[0]
    text = page.read_text(encoding="utf-8")
    assert 'href="brain/Installing.md"' in text and "[old](brain/Installing.md)" in text
    # a move rewrites links in inlined SVG charts too
    moves.move(project.load(brain_dir), "brain/Installing.md", "brain/Installation.md")
    assert 'href="brain/Installation.md"' in page.read_text(encoding="utf-8")


def test_new_brains_check_before_publishing():
    assert "$BRAIN check\n      $BRAIN site" in build.CI
