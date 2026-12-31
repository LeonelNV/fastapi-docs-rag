"""Turn a FastAPI docs page into clean blocks: headings, text and code."""

import html
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# {* ../../docs_src/x.py ln[1:9,29] hl[2] *}
INCLUDE = re.compile(r"\{\*\s*(?P<path>\S+)(?P<options>.*?)\*\}")
# {!> ../../docs_src/x.js!}, always inside a code block
OLD_INCLUDE = re.compile(r"\{!>?\s*(?P<path>\S+?)\s*!\}")
LINE_RANGES = re.compile(r"\bln\[([^\]]+)\]")

FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
FENCE = re.compile(r"(?P<indent>\s*)(?P<marks>`{3,}|~{3,})\s*(?P<info>.*)")
HEADING = re.compile(r"(?P<marks>#{1,6})\s+(?P<text>.*?)\s*(?:\{\s*#(?P<anchor>[^\s}]+)\s*\})?\s*")
# "/// tip | Title", "//// tab | Title" and their closing lines
ADMONITION = re.compile(r"\s*/{3,}\s*(?:[\w-]+)?\s*(?:\|\s*(?P<title>.*?))?\s*")

INLINE_CODE = re.compile(r"((?<!`)(`+)(?!`).+?(?<!`)\2(?!`))", re.DOTALL)
ATTRIBUTES = r"(?:\"[^\"]*\"|'[^']*'|[^'\">])*"
HTML_TAG = re.compile(
    r"</?(?:a|abbr|b|br|dfn|details|div|em|i|img|p|small|span|strong|summary"
    rf"|table|tbody|td|th|thead|tr|u)\b{ATTRIBUTES}>",
    re.IGNORECASE,
)
CONSOLE_TAG = re.compile(rf"</?(?:a|b|font|span|u)\b{ATTRIBUTES}>", re.IGNORECASE)


class IncludeError(ValueError):
    pass


@dataclass(frozen=True)
class Block:
    kind: Literal["heading", "text", "code"]
    text: str
    level: int = 0
    anchor: str = ""


class FenceTracker:
    """Tell which lines belong to a fenced code block."""

    def __init__(self) -> None:
        self.marks = ""

    def feed(self, line: str) -> Literal["open", "inside", "close", "outside"]:
        match = FENCE.fullmatch(line)
        if not self.marks:
            if match:
                self.marks = match["marks"]
                return "open"
            return "outside"
        if match and match["marks"].startswith(self.marks) and not match["info"]:
            self.marks = ""
            return "close"
        return "inside"


def expand_includes(text: str, root: Path, page: str) -> tuple[str, int]:
    """Replace every include with the code it points to. Return the text and how many."""
    output: list[str] = []
    count = 0
    fence = FenceTracker()
    for number, line in enumerate(text.splitlines(), start=1):
        in_code = fence.feed(line) == "inside"
        match = (OLD_INCLUDE if in_code else INCLUDE).fullmatch(line.strip())
        if not match:
            output.append(line)
            continue
        count += 1
        code = _read_include(match, root, f"{page}:{number}")
        if in_code:
            output.append(code)
        else:
            marks = "````" if "```" in code else "```"
            language = Path(match["path"]).suffix.removeprefix(".").replace("py", "python")
            output += [f"{marks}{language}", code, marks]
    return "\n".join(output), count


def _read_include(match: re.Match[str], root: Path, where: str) -> str:
    # Paths are relative to docs/en/, not to the page.
    path = (root / "docs/en" / match["path"]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise IncludeError(f"{where}: included file not found: {match['path']}")
    lines = path.read_text(encoding="utf-8").splitlines()
    ranges = LINE_RANGES.search(match.groupdict().get("options") or "")
    if ranges:
        selected: list[str] = []
        for item in ranges[1].split(","):
            first, _, last = item.strip().partition(":")
            start, end = int(first), int(last or first)
            if not 1 <= start <= end <= len(lines):
                raise IncludeError(f"{where}: lines {item} out of range in {match['path']}")
            selected += lines[start - 1 : end]
        lines = selected
    return "\n".join(lines).strip("\n")


def parse_blocks(text: str) -> list[Block]:
    """Split a page with its includes already expanded into clean blocks."""
    blocks: list[Block] = []
    pending: list[str] = []

    def flush(kind: Literal["text", "code"]) -> None:
        content = "\n".join(pending)
        pending.clear()
        content = clean_text(content) if kind == "text" else clean_code(content)
        if content:
            blocks.append(Block(kind, content))

    fence = FenceTracker()
    for line in FRONT_MATTER.sub("", text).splitlines():
        state = fence.feed(line)
        if state != "outside":
            if state == "open":
                flush("text")
            pending.append(line)
            if state == "close":
                flush("code")
        elif heading := HEADING.fullmatch(line):
            flush("text")
            if not heading["anchor"]:
                raise ValueError(f"heading without anchor: {line}")
            level = len(heading["marks"])
            blocks.append(Block("heading", clean_text(heading["text"]), level, heading["anchor"]))
        elif marker := ADMONITION.fullmatch(line):
            flush("text")
            if marker["title"]:
                blocks.append(Block("text", clean_text(marker["title"])))
        elif line.strip():
            pending.append(line.rstrip())
        else:
            flush("text")
    if fence.marks:
        raise ValueError("code block never closed")
    flush("text")
    return blocks


def clean_text(text: str) -> str:
    """Remove HTML tags and images, leaving inline code untouched."""
    pieces = INLINE_CODE.split(text)
    # split() returns: text, whole code span, its backticks, text, ...
    output = []
    for index in range(0, len(pieces), 3):
        output.append(_clean_prose(pieces[index]))
        if index + 1 < len(pieces):
            output.append(pieces[index + 1])
    lines = (line.rstrip() for line in "".join(output).splitlines())
    return "\n".join(line for line in lines if line.strip())


def _clean_prose(text: str) -> str:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"(?<=\))\{[^}]*\}", "", text)  # [link](url){.internal-link}
    text = re.sub(r"</?code>", "`", text)
    text = re.sub(r"</t[dh]>\s*(?=<t[dh])", " | ", text)
    # Tables nested in a Markdown cell must stay on one line, so rows end with ";".
    text = re.sub(r"</summary>", ": ", text)
    text = re.sub(r"</tr>", "; ", text)
    return html.unescape(HTML_TAG.sub("", text))


def clean_code(text: str) -> str:
    """Drop highlighting options and, in console blocks, the tags that add colors."""
    first, _, rest = text.partition("\n")
    match = FENCE.fullmatch(first)
    info = match["info"].split()
    language = info[0].lower() if info else ""
    if language == "console":
        rest = html.unescape(CONSOLE_TAG.sub("", rest))
    return f"{match['indent']}{match['marks']}{language}\n{rest}"


def plain_heading(text: str) -> str:
    """Heading text without backticks or emphasis, for titles and heading paths."""
    text = re.sub(r"(?<![\w*])\*{1,2}(?=\S)([^*]+?)\*{1,2}(?![\w*])", r"\1", text)
    return text.replace("`", "")
