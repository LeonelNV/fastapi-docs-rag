# fastapi-docs-rag

A question-answering assistant over the official FastAPI documentation. The goal is a *measured* RAG: comparing text, vector and hybrid search on the same set of questions.

> This is an independent project. It is not affiliated with or endorsed by FastAPI.

**Status:** phase 1 of 5 (ingestion). There is no search or question answering yet.

## What works today

The ingestion reads 114 pages of the docs, pinned to [one commit](https://github.com/fastapi/fastapi/tree/0ec2409769f0e71e6e25d930ef9bd58bce56dd5c), and writes about 1,000 chunks to `data/chunks.jsonl`. Each chunk is a section of a page with its heading path, link and text.

- Code examples live outside the Markdown files, so they are inserted where the page includes them.
- Heading anchors are kept to link each citation to its exact section.
- Sections over about 800 tokens (estimated as 4 characters per token) are split by paragraph. Code blocks are never cut.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker.

```shell
cp .env.example .env
uv sync
docker compose up -d --wait
uv run python -m docs_rag.ingest --sample 10
```

The first run downloads the docs into `data/`. `--sample 10` prints 10 random chunks to read.

The database starts with an empty `chunks` table; loading it is part of phase 2. `db/schema.sql` runs only when the volume is created. After changing it, run `docker compose down -v` to start over. This deletes the local data.

## Tests

```shell
uv run pytest                     # everything; downloads the docs if needed
uv run pytest -m "not corpus"     # offline
uv run ruff check .
```

## License

The code is under the [MIT license](LICENSE). The FastAPI documentation belongs to its authors and is also [MIT licensed](https://github.com/fastapi/fastapi/blob/master/LICENSE). It is downloaded, not included in this repository.
