"""Group the blocks of a page into chunks that can be searched and cited."""

import hashlib
from dataclasses import dataclass

from docs_rag.markdown import Block, plain_heading
from docs_rag.source import COMMIT

SITE_URL = "https://fastapi.tiangolo.com/"
TARGET_TOKENS = 800
MAX_TOKENS = 2000


@dataclass(frozen=True)
class Chunk:
    id: str
    page: str
    title: str
    heading_path: str
    anchor: str
    part: int
    url: str
    content: str
    content_hash: str
    source_commit: str


def estimate_tokens(text: str) -> int:
    """Rough estimate: 4 characters per token. No tokenizer needed."""
    return (len(text) + 3) // 4


def page_url(page: str) -> str:
    path = page.removesuffix(".md")
    path = "" if path == "index" else path.removesuffix("/index") + "/"
    return SITE_URL + path


def chunk_page(page: str, blocks: list[Block]) -> list[Chunk]:
    """One chunk per section (levels 1 to 3), or several when the section is long."""
    chunks: list[Chunk] = []
    path: list[str] = []
    anchor = ""
    body: list[Block] = []

    def close_section() -> None:
        for part, content in enumerate(split_section(body)):
            chunks.append(
                Chunk(
                    id=f"{page}#{anchor}:{part}",
                    page=page,
                    title=path[0],
                    heading_path=" > ".join(path),
                    anchor=anchor,
                    part=part,
                    url=f"{page_url(page)}#{anchor}",
                    content=content,
                    content_hash=hashlib.sha256(content.encode()).hexdigest(),
                    source_commit=COMMIT,
                )
            )
        body.clear()

    for block in blocks:
        if block.kind == "heading" and block.level <= 3:
            if path:
                close_section()
            path[block.level - 1 :] = [plain_heading(block.text)]
            anchor = block.anchor
        elif not path:
            raise ValueError(f"{page}: content before the title")
        elif block.kind == "heading":
            body.append(Block("text", f"{'#' * block.level} {block.text}"))
        else:
            body.append(block)
    close_section()
    return chunks


def split_section(blocks: list[Block]) -> list[str]:
    """Pack blocks up to TARGET_TOKENS. Code is never cut and may go up to MAX_TOKENS."""
    parts: list[str] = []
    for unit in _units(blocks):
        joined = f"{parts[-1]}\n\n{unit}" if parts else unit
        if parts and estimate_tokens(joined) <= TARGET_TOKENS:
            parts[-1] = joined
        else:
            parts.append(unit)
    return parts


def _units(blocks: list[Block]) -> list[str]:
    """Pieces that stay together: a paragraph, or a code block with the text before it."""
    units: list[str] = []
    previous = ""
    for block in blocks:
        if estimate_tokens(block.text) > MAX_TOKENS:
            if block.kind == "code":
                raise ValueError(f"code block over {MAX_TOKENS} tokens: {block.text[:80]!r}")
            units += _split_lines(block.text)
        elif (
            block.kind == "code"
            and previous == "text"
            and estimate_tokens(f"{units[-1]}\n\n{block.text}") <= MAX_TOKENS
        ):
            units[-1] = f"{units[-1]}\n\n{block.text}"
        else:
            units.append(block.text)
        previous = block.kind
    return units


def _split_lines(text: str) -> list[str]:
    pieces: list[str] = []
    for line in text.splitlines():
        joined = f"{pieces[-1]}\n{line}" if pieces else line
        if pieces and estimate_tokens(joined) <= TARGET_TOKENS:
            pieces[-1] = joined
        else:
            pieces.append(line)
    return pieces
