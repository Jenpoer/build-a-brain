"""Published PDFs that are not open access stay private."""

from brain import check, licences, project, structure
from brain.cli import main
from test_brain import brain_dir, wiki  # noqa: F401  (fixtures)
from test_flat import flattened


def pdf(text: str) -> bytes:
    """A one-page PDF whose text is `text`."""
    lines = text.replace("\\", "").replace("(", "").replace(")", "").splitlines()
    stream = "BT /F1 10 Tf 40 800 Td " + " ".join(f"({line}) Tj 0 -14 Td" for line in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            "/Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")


OPEN = "A paper\nhttps://doi.org/10.1021/x\nThis article is licensed under CC-BY 4.0"
CLOSED = "A paper\nhttps://doi.org/10.1016/y\n2025 Elsevier Ltd. All rights are reserved, including text and data mining"
INTERNAL = "WP1: defects and dopants\nThe plan for the team"


def test_classify():
    assert licences.classify(OPEN) == "open"
    assert licences.classify(CLOSED) == "reserved"
    assert licences.classify("Published by Springer, Copyright 2024") == "withheld"
    assert licences.classify(INTERNAL) == "internal"
    assert licences.classify(None) == "unknown"
    assert licences.classify(licences.read_text_bytes(pdf(CLOSED))) == "reserved"


def test_papers_that_are_not_open_access_move_to_private(brain_dir, wiki, capsys):
    flattened(brain_dir, wiki)
    v = brain_dir / "vault"
    lit = v / "raw" / "project_1" / "literature"
    lit.mkdir(parents=True)
    (lit / "open.pdf").write_bytes(pdf(OPEN))
    (lit / "closed.pdf").write_bytes(pdf(CLOSED))
    (v / "raw" / "plan.pdf").write_bytes(pdf(INTERNAL))
    assert main(["--root", str(brain_dir), "update"]) == 0
    out = capsys.readouterr().out
    assert "1 published PDFs are not open access" in out and "publisher reserves" in out
    assert (v / "private" / "project_1" / "literature" / "closed.pdf").is_file()
    assert not (lit / "closed.pdf").exists()
    assert (lit / "open.pdf").is_file() and (v / "raw" / "plan.pdf").is_file()
    assert "private" not in project.git(brain_dir, "status", "--porcelain", "-uall").stdout
    # --silent leaves the list out; a PDF listed under publish: stays shared
    (lit / "closed2.pdf").write_bytes(pdf(CLOSED + "\nanother"))
    main(["--root", str(brain_dir), "update", "--silent"])
    assert "not open access" not in capsys.readouterr().out
    assert (v / "private" / "project_1" / "literature" / "closed2.pdf").is_file()
    b = project.load(brain_dir)
    b.config["publish"] = ["raw/kept.pdf"]
    b.save_config()
    (v / "raw" / "kept.pdf").write_bytes(pdf(CLOSED + "\nkept"))
    structure.refresh(project.load(brain_dir))
    assert (v / "raw" / "kept.pdf").is_file()


def test_check_reports_shared_pages_linking_private_files(brain_dir, wiki):
    flattened(brain_dir, wiki)
    v = brain_dir / "vault"
    (v / "private").mkdir(exist_ok=True)
    (v / "private" / "paper.pdf").write_bytes(pdf(CLOSED))
    page = v / "brain" / "Scratch.md"
    page.write_text(page.read_text(encoding="utf-8") + "\n[paper](private/paper.pdf)\n", encoding="utf-8")
    errors, _ = check.check(project.load(brain_dir))
    assert any("which is private (not published)" in e for e in errors)
