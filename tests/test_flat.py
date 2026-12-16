"""A flat brain: every page in vault/brain/, nodes by front matter, private notes."""

import json

import pytest

from brain import flat, moves, pages, project, site, sources, structure
from brain.pages import split_front_matter
from brain.project import BrainError
from conftest import git
from test_brain import added, brain_dir, commit_all, wiki  # noqa: F401  (fixtures)
from test_structure import NODES


def front(path):
    return split_front_matter(path.read_text(encoding="utf-8"))[0]


def folder_brain(brain_dir, wiki):
    """A brain organised by folders: the wiki's Guides under workflows, Software under software."""
    added(brain_dir, wiki)
    structure.configure(project.load(brain_dir), NODES)
    b = project.load(brain_dir)
    moves.move(b, "team-wiki/Guides", "nodes/workflows")
    moves.move(project.load(brain_dir), "team-wiki/Software.md", "nodes/software")
    return project.load(brain_dir)


def flattened(brain_dir, wiki):
    folder_brain(brain_dir, wiki)
    flat.flatten(project.load(brain_dir))
    structure.refresh(project.load(brain_dir))
    return project.load(brain_dir)


# ------------------------------------------------------------------ front matter


def test_brain_keys_do_not_count_as_edits():
    text = "---\ntitle: A\nsource: w\n---\n\nBody.\n"
    data = text.encode()
    recorded = pages.content_sha(data)
    tagged = pages.set_front(text, nodes=["fept", "theory"], suggested_nodes=["software"])
    assert "nodes: [fept, theory]" in tagged and "title: A" in tagged
    assert pages.unedited(tagged.encode(), recorded)
    assert not pages.unedited(tagged.replace("Body", "Edited").encode(), recorded)
    assert pages.strip_keys(tagged) == text


def test_carry_keys_keeps_nodes_on_refresh():
    old = b"---\ntitle: A\nnodes:\n- fept\n---\n\nOld.\n"
    new = b"---\ntitle: A\n---\n\nNew.\n"
    out = pages.carry_keys(old, new).decode()
    assert split_front_matter(out)[0]["nodes"] == ["fept"] and "New." in out


def test_names_are_unique_without_case():
    names = flat.Names(["brain/Defects.md"])
    assert names.page("nodes/workflows/DFT/Defects.md") == "brain/Defects-DFT.md"
    assert names.page("nodes/materials/FePt/defects.md") == "brain/defects-FePt.md"
    assert names.page("nodes/materials/FePt/index.md") == "brain/FePt.md"
    assert names.file("nodes/materials/FePt/files/image.png") == "files/image.png"
    assert names.file("nodes/workflows/DFT/files/image.png") == "files/DFT-image.png"


# ------------------------------------------------------------------ flatten


def test_flatten_turns_folders_into_nodes_and_links_follow(brain_dir, wiki):
    b = flattened(brain_dir, wiki)
    v = brain_dir / "vault"
    assert b.config["layout"] == "flat"
    assert not (v / "nodes").exists() and not (v / "team-wiki").exists()
    assert front(v / "brain" / "workflows.md")["node"] is True
    guides = front(v / "brain" / "Guides.md")
    assert guides["node"] is True and guides["part_of"] == ["workflows"]
    assert front(v / "brain" / "Getting-started.md")["nodes"] == ["Guides"]
    # the head node page brain/software.md has its name (without case): the page gets a longer one
    assert front(v / "brain" / "Software-2.md")["nodes"] == ["software"]
    # pages left in the source's folder are loose: in no node
    assert "nodes" not in front(v / "brain" / "Scratch.md")
    text = (v / "brain" / "Getting-started.md").read_text()
    assert "brain/Installing.md#requirements" in text
    assert "files/plot.png" in text and (v / "files" / "plot.png").is_file()
    files = b.lock["sources"]["proj-wiki"]["files"]
    assert "brain/Getting-started.md" in files and "files/plot.png" in files
    assert b.lock["redirects"]["nodes/workflows/Guides/Getting-started.md"] == "brain/Getting-started.md"
    assert "vault/private/" in (brain_dir / ".gitignore").read_text()
    assert "vault/brain/" in (brain_dir / "AGENTS.md").read_text()


def test_flatten_a_brain_made_before_head_nodes(brain_dir, wiki):
    """A brain with only source folders: head nodes and rules written in brain.yml."""
    added(brain_dir, wiki)
    b = project.load(brain_dir)
    b.config["head_nodes"] = [{"name": "workflows", "description": "how we work"},
                              {"name": "software", "description": "codes we use"}]
    source = b.config["sources"][0]
    source["node"] = "workflows"
    source["place"] = {"Guides/": "workflows/guides", "Software": "software"}
    b.save_config()
    flat.flatten(project.load(brain_dir))
    structure.refresh(project.load(brain_dir))
    v = brain_dir / "vault"
    assert front(v / "brain" / "guides.md") == {"title": "guides", "node": True, "part_of": ["workflows"]}
    assert front(v / "brain" / "Getting-started.md")["nodes"] == ["guides"]
    assert front(v / "brain" / "Software-team-wiki.md")["nodes"] == ["software"]
    assert front(v / "brain" / "Scratch.md")["nodes"] == ["workflows"]       # the source's node
    assert front(v / "brain" / "workflows.md")["node"] is True
    assert project.load(brain_dir).source(source["id"])["place"]["Guides/"] == "workflows/guides"


def test_flatten_dry_run_changes_nothing(brain_dir, wiki):
    folder_brain(brain_dir, wiki)
    out = flat.flatten(project.load(brain_dir), dry_run=True)
    assert "dry run" in out[-1]
    assert (brain_dir / "vault" / "nodes" / "workflows" / "Guides").is_dir()
    assert project.load(brain_dir).config.get("layout") is None


def test_flatten_needs_head_nodes_and_runs_once(brain_dir, wiki):
    added(brain_dir, wiki)
    with pytest.raises(BrainError, match="head nodes"):
        flat.flatten(project.load(brain_dir))
    structure.configure(project.load(brain_dir), NODES)
    flat.flatten(project.load(brain_dir))
    with pytest.raises(BrainError, match="already flat"):
        flat.flatten(project.load(brain_dir))


# ------------------------------------------------------------------ updates from sources


def test_update_refreshes_flat_pages_and_keeps_their_nodes(brain_dir, wiki):
    flattened(brain_dir, wiki)
    commit_all(brain_dir)
    (wiki / "Guides" / "Getting-started.md").write_text("Updated guide. See [Installing](Guides/Installing).\n")
    (wiki / "Guides" / "Upgrading.md").write_text("How to upgrade.\n")
    commit_all(wiki, "wiki change")
    report = sources.update(project.load(brain_dir), "proj-wiki")
    v = brain_dir / "vault"
    assert "brain/Getting-started.md" in report.refreshed
    page = (v / "brain" / "Getting-started.md").read_text()
    assert "Updated guide" in page and "brain/Installing.md" in page
    assert front(v / "brain" / "Getting-started.md")["nodes"] == ["Guides"]
    # a new page beside the Guides goes into their node
    assert "brain/Upgrading.md" in report.added
    assert front(v / "brain" / "Upgrading.md")["nodes"] == ["Guides"]


def test_add_into_a_flat_brain(brain_dir, wiki, tmp_path):
    flattened(brain_dir, wiki)
    other = tmp_path / "notes"
    other.mkdir()
    (other / "Cluster.md").write_text("Cluster notes.\n")
    out = sources.add(project.load(brain_dir), str(other), node="software")
    assert "vault/brain/" in out
    assert front(brain_dir / "vault" / "brain" / "Cluster.md")["nodes"] == ["software"]
    with pytest.raises(BrainError, match="no node"):
        sources.add(project.load(brain_dir), str(other), sid="again", node="nowhere")


# ------------------------------------------------------------------ brain update


def test_refresh_lists_pages_in_their_nodes(brain_dir, wiki):
    flattened(brain_dir, wiki)
    v = brain_dir / "vault"
    workflows = (v / "brain" / "workflows.md").read_text()
    assert "[Guides](brain/Guides.md)" in workflows
    guides = (v / "brain" / "Guides.md").read_text()
    assert "[Getting started](brain/Getting-started.md)" in guides
    assert "[Software](brain/Software-2.md)" in (v / "brain" / "software.md").read_text()
    contents = (v / "contents" / "index.md").read_text()
    assert "[Workflows](brain/workflows.md)" in contents
    assert "[Workflows](brain/workflows.md)" in (v / "brain" / "index.md").read_text()
    assert "Pages to place" not in (brain_dir / "knowledge" / "tasks.md").read_text()


def test_loose_pages_get_suggestions_and_rejections_are_remembered(brain_dir, wiki):
    flattened(brain_dir, wiki)
    page = brain_dir / "vault" / "brain" / "Python-tools.md"
    page.write_text("---\ntitle: Python tools\n---\n\nInstallation of Python environments and tools we use: "
                    "codes, installation, environments.\n", encoding="utf-8")
    structure.refresh(project.load(brain_dir))
    assert front(page)["suggested_nodes"] == ["software"]
    assert "Python tools" in (brain_dir / "vault" / "brain" / "software.md").read_text()
    # someone removes the suggestion: it is not made again
    page.write_text(pages.set_front(page.read_text(), suggested_nodes=None), encoding="utf-8")
    structure.refresh(project.load(brain_dir))
    assert "suggested_nodes" not in front(page)
    assert project.load(brain_dir).lock["rejected"]["brain/Python-tools.md"] == ["software"]


def test_connected_pages_are_proposed_as_a_node(brain_dir, wiki):
    flattened(brain_dir, wiki)
    names = ["Alpha", "Beta", "Gamma", "Delta"]
    for n in names:
        links = " ".join(f"[{m}](brain/{m}.md)" for m in names if m != n)
        (brain_dir / "vault" / "brain" / f"{n}.md").write_text(f"---\ntitle: {n}\n---\n\nMagnon notes. {links}\n")
    structure.refresh(project.load(brain_dir))
    tasks = (brain_dir / "knowledge" / "tasks.md").read_text()
    assert "## Possible nodes" in tasks
    assert all(f"brain/{n}.md" in tasks.split("## Possible nodes")[1].split("##")[0] for n in names)


def test_unknown_nodes_are_listed(brain_dir, wiki):
    flattened(brain_dir, wiki)
    (brain_dir / "vault" / "brain" / "Odd.md").write_text("---\ntitle: Odd\nnodes: [nowhere]\n---\n\nOdd.\n")
    structure.refresh(project.load(brain_dir))
    assert "`nowhere`, used by `brain/Odd.md`" in (brain_dir / "knowledge" / "tasks.md").read_text()


# ------------------------------------------------------------------ private notes


def test_private_notes_stay_local_and_can_be_shared(brain_dir, wiki):
    flattened(brain_dir, wiki)
    commit_all(brain_dir)
    note = brain_dir / "vault" / "brain" / "Getting-started-idea.md"
    note.write_text("---\ntitle: My idea\nprivate: true\n---\n\nGetting started guide idea: installing "
                    "first, then analysis. See [Installing](brain/Installing.md).\n", encoding="utf-8")
    structure.refresh(project.load(brain_dir))
    v = brain_dir / "vault"
    assert not note.exists() and (v / "private" / "Getting-started-idea.md").is_file()
    status = project.git(brain_dir, "status", "--porcelain").stdout
    assert "private" not in status
    for p in (v / "brain").glob("*.md"):
        assert "private/" not in p.read_text(), p.name
    data = flat.site_data(project.load(brain_dir))
    assert data["pages"]["private/Getting-started-idea"]["private"] is True
    flat.share(project.load(brain_dir), "Getting-started-idea")
    shared = v / "brain" / "Getting-started-idea.md"
    assert shared.is_file() and "private" not in front(shared)
    assert "brain/Getting-started-idea.md" in project.git(brain_dir, "status", "--porcelain", "-uall").stdout


# ------------------------------------------------------------------ the site


def test_site_draws_a_flat_brain_from_its_nodes(brain_dir, wiki):
    b = flattened(brain_dir, wiki)
    tabs = site.tabs_for(b)
    assert "brain/" in tabs[0]["match"]
    data = flat.site_data(b)
    page = data["pages"]["brain/Getting-started"]
    assert page["nodes"] == ["Guides"] and page["cluster"] == "workflows"
    assert "brain/Installing" in page["links"]
    assert data["pages"]["brain/Guides"]["partOf"] == ["workflows"]
    assert data["pages"]["brain/workflows"]["head"] is True
    dest = site.prepare(b, site.template())
    explorer = json.loads((dest / "kb-explorer.json").read_text())
    assert explorer["rank"]["brain/workflows"] == 2 and "brain/Getting-started" in explorer["flat"]["pages"]
    assert 'ignorePatterns: [".trash"' in (dest / "quartz.config.ts").read_text()
    assert '"private"' not in (dest / "quartz.config.ts").read_text().split("ignorePatterns")[1].split("]")[0]
