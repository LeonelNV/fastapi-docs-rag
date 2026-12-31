"""Download the FastAPI docs at a fixed commit and list the pages in the corpus."""

import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

COMMIT = "0ec2409769f0e71e6e25d930ef9bd58bce56dd5c"
ARCHIVE_URL = f"https://codeload.github.com/fastapi/fastapi/tar.gz/{COMMIT}"

DOCS_DIR = "docs/en/docs"
# One page includes code from the package itself instead of docs_src/.
NEEDED = (f"{DOCS_DIR}/", "docs_src/", "fastapi/openapi/docs.py", "LICENSE")

FOLDERS = ("tutorial", "advanced", "how-to", "deployment")
PAGES = (
    "async.md",
    "python-types.md",
    "environment-variables.md",
    "virtual-environments.md",
    "fastapi-cli.md",
)


def ensure_corpus(data_dir: Path) -> Path:
    """Return the local copy of the FastAPI repo files, downloading them the first time."""
    target = data_dir / f"fastapi-{COMMIT[:7]}"
    if target.exists():
        return target
    data_dir.mkdir(parents=True, exist_ok=True)
    # Extract aside and rename, so an interrupted download never looks complete.
    with tempfile.TemporaryDirectory(dir=data_dir) as tmp:
        archive = Path(tmp) / "repo.tar.gz"
        with urllib.request.urlopen(ARCHIVE_URL, timeout=60) as response, archive.open("wb") as f:
            shutil.copyfileobj(response, f)
        extracted = Path(tmp) / "repo"
        extract_needed(archive, extracted)
        extracted.rename(target)
    return target


def extract_needed(archive: Path, target: Path) -> None:
    with tarfile.open(archive) as tar:
        for member in tar:
            # Drop the "fastapi-<commit>/" folder that GitHub adds.
            _, _, name = member.name.partition("/")
            if member.isfile() and name.startswith(NEEDED):
                member.name = name
                tar.extract(member, target, filter="data")


def list_pages(root: Path) -> list[str]:
    """Corpus pages as paths relative to docs/en/docs, sorted."""
    docs = root / DOCS_DIR
    found = [path for folder in FOLDERS for path in (docs / folder).rglob("*.md")]
    found += [docs / page for page in PAGES]
    return sorted(path.relative_to(docs).as_posix() for path in found)
