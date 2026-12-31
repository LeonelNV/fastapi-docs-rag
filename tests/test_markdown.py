from pathlib import Path

import pytest

from docs_rag.markdown import (
    Block,
    IncludeError,
    clean_code,
    clean_text,
    expand_includes,
    parse_blocks,
    plain_heading,
)

ROOT = Path(__file__).parent / "fixtures"
APP = "../../docs_src/demo/app.py"


def expand(text):
    return expand_includes(text, ROOT, "tutorial/page.md")


# Format case 1: code lives in other files


def test_include_becomes_a_code_block():
    code = (ROOT / "docs_src/demo/app.py").read_text(encoding="utf-8").strip()
    text, count = expand(f"Before\n\n{{* {APP} hl[2] *}}\n\nAfter")
    assert count == 1
    assert text == f"Before\n\n```python\n{code}\n```\n\nAfter"


@pytest.mark.parametrize(
    ("ranges", "expected"),
    [
        ("1", "from fastapi import FastAPI"),
        ("6:7", '@app.get("/")\ndef root():'),
        ("1,3,7:7", "from fastapi import FastAPI\napp = FastAPI()\ndef root():"),
    ],
)
def test_include_keeps_only_the_requested_lines(ranges, expected):
    text, _ = expand(f"{{* {APP} ln[{ranges}] hl[1] *}}")
    assert text == f"```python\n{expected}\n```"


def test_old_include_does_not_add_a_second_fence():
    text, count = expand("```Javascript\n{!> ../../docs_src/demo/client.js!}\n```")
    assert count == 1
    assert text == '```Javascript\nconsole.log("hi")\n```'


@pytest.mark.parametrize("line", ['new = {**old_dict, "a": 1}', "Item ID: {{ id }}", "{% if x %}"])
def test_similar_syntax_is_not_an_include(line):
    assert expand(line) == (line, 0)


@pytest.mark.parametrize(
    "include",
    ["{* ../../docs_src/missing.py *}", f"{{* {APP} ln[5:99] *}}", "{* ../../../outside.py *}"],
)
def test_bad_include_reports_page_and_line(include):
    with pytest.raises(IncludeError, match=r"tutorial/page\.md:3"):
        expand(f"one\n\n{include}")


# Format case 2: headings with anchors


def test_heading_text_and_anchor_are_separated():
    assert parse_blocks("## Use the `scopes` { #use-the-scopes }") == [
        Block("heading", "Use the `scopes`", 2, "use-the-scopes")
    ]


def test_comment_in_code_is_not_a_heading():
    assert [b.kind for b in parse_blocks("```python\n# comment\n\n## other\n```")] == ["code"]


def test_front_matter_is_dropped():
    blocks = parse_blocks("---\nrender_macros: false\n---\n\n# Templates { #templates }\n")
    assert blocks == [Block("heading", "Templates", 1, "templates")]


def test_plain_heading_keeps_literal_asterisks():
    assert plain_heading("Scopes in *path operations* and `Depends`") == (
        "Scopes in path operations and Depends"
    )
    assert plain_heading("About `**kwargs`") == "About **kwargs"


# Format case 3: admonitions


def test_admonition_keeps_title_and_text():
    blocks = parse_blocks("/// note | Technical Details\n\nKeep `me`.\n\n///\n\nAfter")
    assert [b.text for b in blocks] == ["Technical Details", "Keep `me`.", "After"]


def test_admonition_nested_in_a_tab():
    page = "//// tab | Linux\n\n/// tip\n\nInside.\n\n///\n\n```bash\nls\n```\n\n////"
    assert [b.text for b in parse_blocks(page)] == ["Linux", "Inside.", "```bash\nls\n```"]


def test_slashes_in_code_are_not_admonitions():
    page = "```js\n/// tip\n```"
    assert parse_blocks(page) == [Block("code", page)]


# HTML


def test_html_tags_are_removed_but_inline_code_is_not():
    text = '<abbr title="a > b">CORS</abbr> &amp; `<div>` <img src="x.png"> `` a`<b> ``'
    assert clean_text(text) == "CORS & `<div>`  `` a`<b> ``"


def test_html_table_cells_and_rows_stay_separated():
    table = (
        "<details><summary>Fields</summary><table><tr><th>Name</th><th>Type</th></tr>"
        "<tr><td><code>url</code></td><td>str</td></tr></table></details>"
    )
    assert clean_text(table) == "Fields: Name | Type; `url` | str;"


def test_console_colors_are_removed_and_other_code_is_not():
    console = '```console\n$ <font color="#4E9A06">fastapi</font> dev &lt;x&gt;\n```'
    assert clean_code(console) == "```console\n$ fastapi dev <x>\n```"
    assert clean_code('```Python hl_lines="1"\n"<b>&lt;</b>"\n```') == (
        '```python\n"<b>&lt;</b>"\n```'
    )
