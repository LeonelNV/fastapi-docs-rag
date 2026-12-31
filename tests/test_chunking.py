import pytest

from docs_rag.chunking import (
    MAX_TOKENS,
    TARGET_TOKENS,
    chunk_page,
    estimate_tokens,
    page_url,
    split_section,
)
from docs_rag.markdown import Block, parse_blocks

PAGE = """# CORS { #cors }

Intro.

## Use `CORSMiddleware` { #use-corsmiddleware }

### Options { #options }

Text.

#### Detail { #detail }

More.

## Recap { #recap }

End.
"""


def test_sections_paths_and_urls():
    chunks = chunk_page("tutorial/cors.md", parse_blocks(PAGE))
    assert [(c.id, c.heading_path) for c in chunks] == [
        ("tutorial/cors.md#cors:0", "CORS"),
        # "Use CORSMiddleware" has no text of its own: it only appears in the path.
        ("tutorial/cors.md#options:0", "CORS > Use CORSMiddleware > Options"),
        ("tutorial/cors.md#recap:0", "CORS > Recap"),
    ]
    assert chunks[1].content == "Text.\n\n#### Detail\n\nMore."
    assert chunks[1].url == "https://fastapi.tiangolo.com/tutorial/cors/#options"
    assert {c.title for c in chunks} == {"CORS"}


@pytest.mark.parametrize(
    ("page", "path"),
    [("tutorial/index.md", "tutorial/"), ("async.md", "async/"), ("index.md", "")],
)
def test_page_url(page, path):
    assert page_url(page) == f"https://fastapi.tiangolo.com/{path}"


def test_long_section_is_split_without_losing_text():
    paragraphs = [Block("text", f"{i} " + "word " * 200) for i in range(10)]
    parts = split_section(paragraphs)
    assert len(parts) > 1
    assert all(estimate_tokens(part) <= TARGET_TOKENS for part in parts)
    assert "\n\n".join(parts) == "\n\n".join(b.text for b in paragraphs)


def test_code_is_not_cut_and_stays_with_the_text_before_it():
    code = Block("code", "```python\n" + "x = 1\n" * 900 + "```")
    assert TARGET_TOKENS < estimate_tokens(code.text) < MAX_TOKENS
    parts = split_section(
        [Block("text", "word " * 600), Block("text", "Example:"), code, Block("text", "After")]
    )
    assert parts[1] == f"Example:\n\n{code.text}"
    assert len(parts) == 3


def test_huge_text_is_split_by_lines_and_huge_code_fails():
    lines = "\n".join("- item " + "x" * 90 for _ in range(200))
    parts = split_section([Block("text", lines)])
    assert "\n".join(parts) == lines
    assert all(estimate_tokens(part) <= TARGET_TOKENS for part in parts)
    with pytest.raises(ValueError, match="code block over"):
        split_section([Block("code", "```\n" + "x\n" * 5000 + "```")])
