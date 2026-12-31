"""Checks on the real documentation. The first run downloads it into data/."""

from pathlib import Path

import pytest

from docs_rag.chunking import MAX_TOKENS, estimate_tokens
from docs_rag.ingest import DATA_DIR, EXPECTED_FILES, build_chunks, write_jsonl
from docs_rag.markdown import FenceTracker
from docs_rag.source import ensure_corpus

pytestmark = pytest.mark.corpus


@pytest.fixture(scope="module")
def root():
    return ensure_corpus(Path(__file__).parents[1] / DATA_DIR)


@pytest.fixture(scope="module")
def result(root):
    return build_chunks(root)


def test_all_files_and_includes_are_processed(result):
    assert result.files == EXPECTED_FILES
    assert len({c.page for c in result.chunks}) == EXPECTED_FILES
    assert result.includes == 454 + 7  # {* ... *} and {! ... !}
    assert result.unexpanded == 0


def test_every_section_with_text_has_a_chunk(result):
    # 983 headings of level 1 to 3, of which 13 have no text of their own.
    assert len({(c.page, c.anchor) for c in result.chunks}) == 983 - 13


def test_chunks_are_well_formed(result):
    assert len({c.id for c in result.chunks}) == len(result.chunks)
    for chunk in result.chunks:
        assert chunk.content.strip(), chunk.id
        assert estimate_tokens(chunk.content) <= MAX_TOKENS, chunk.id
        fence = FenceTracker()
        states = [fence.feed(line) for line in chunk.content.splitlines()]
        assert not fence.marks, f"open code block in {chunk.id}"
        assert states.count("open") == states.count("close"), chunk.id


def test_running_twice_gives_the_same_file(root, result, tmp_path):
    write_jsonl(result.chunks, tmp_path / "a.jsonl")
    write_jsonl(build_chunks(root).chunks, tmp_path / "b.jsonl")
    assert (tmp_path / "a.jsonl").read_bytes() == (tmp_path / "b.jsonl").read_bytes()
