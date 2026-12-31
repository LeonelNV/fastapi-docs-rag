import io
import tarfile

from docs_rag.source import extract_needed, list_pages


def test_extracts_only_needed_files_and_lists_corpus_pages(tmp_path):
    names = [
        "docs/en/docs/tutorial/index.md",
        "docs/en/docs/advanced/security/scopes.md",
        "docs/en/docs/async.md",
        "docs/en/docs/release-notes.md",
        "docs/es/docs/async.md",
        "docs_src/cors/tutorial001.py",
        "fastapi/openapi/docs.py",
        "fastapi/routing.py",
    ]
    archive = tmp_path / "repo.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name in names:
            tar.addfile(tarfile.TarInfo(f"fastapi-abc/{name}"), io.BytesIO())

    root = tmp_path / "repo"
    extract_needed(archive, root)

    assert (root / "docs_src/cors/tutorial001.py").is_file()
    assert (root / "fastapi/openapi/docs.py").is_file()
    assert not (root / "fastapi/routing.py").exists()
    assert not (root / "docs/es").exists()
    pages = list_pages(root)
    assert "tutorial/index.md" in pages
    assert "advanced/security/scopes.md" in pages
    assert "release-notes.md" not in pages
