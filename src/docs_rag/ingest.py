"""Build data/chunks.jsonl from the docs: python -m docs_rag.ingest [--sample N]"""

import argparse
import json
import random
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from docs_rag.chunking import TARGET_TOKENS, Chunk, chunk_page, estimate_tokens
from docs_rag.markdown import expand_includes, parse_blocks
from docs_rag.source import COMMIT, DOCS_DIR, ensure_corpus, list_pages

EXPECTED_FILES = 114
DATA_DIR = Path("data")
# Both syntaxes. "{**kwargs}" and Jinja's "{{ x }}" do not match.
UNEXPANDED = re.compile(r"\{\*(?!\*).*?\*\}|\{!.*?!\}")


@dataclass(frozen=True)
class Result:
    files: int
    includes: int
    chunks: list[Chunk]

    @property
    def unexpanded(self) -> int:
        return sum(len(UNEXPANDED.findall(chunk.content)) for chunk in self.chunks)


def build_chunks(root: Path) -> Result:
    pages = list_pages(root)
    includes = 0
    chunks: list[Chunk] = []
    for page in pages:
        text = (root / DOCS_DIR / page).read_text(encoding="utf-8")
        text, count = expand_includes(text, root, page)
        includes += count
        chunks += chunk_page(page, parse_blocks(text))
    return Result(len(pages), includes, chunks)


def write_jsonl(chunks: list[Chunk], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for chunk in chunks:
            f.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")


def print_sample(chunks: list[Chunk], size: int, seed: int) -> None:
    print(f"\nsample of {size} chunks (repeat it with --seed {seed})")
    for chunk in random.Random(seed).sample(chunks, min(size, len(chunks))):
        print(f"\n{'=' * 80}\n{chunk.heading_path}\n{chunk.url}  (part {chunk.part})\n{'-' * 80}")
        print(chunk.content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int, default=0, metavar="N", help="print N random chunks")
    parser.add_argument("--seed", type=int, help="repeat a previous sample")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # the docs have emojis; Windows may not use UTF-8

    result = build_chunks(ensure_corpus(DATA_DIR))
    output = DATA_DIR / "chunks.jsonl"
    write_jsonl(result.chunks, output)

    tokens = [estimate_tokens(chunk.content) for chunk in result.chunks]
    print(f"commit: {COMMIT}")
    print(f"files: {result.files}")
    print(f"includes expanded: {result.includes}")
    print(f"unexpanded includes: {result.unexpanded}")
    print(f"chunks: {len(result.chunks)} -> {output.as_posix()}")
    print(
        f"estimated tokens: max {max(tokens)}, over {TARGET_TOKENS}: "
        f"{sum(t > TARGET_TOKENS for t in tokens)}"
    )

    if args.sample:
        seed = args.seed if args.seed is not None else random.randrange(10_000)
        print_sample(result.chunks, args.sample, seed)

    if result.files != EXPECTED_FILES or result.unexpanded:
        print(f"FAILED: expected {EXPECTED_FILES} files and 0 unexpanded includes", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
