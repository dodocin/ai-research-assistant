"""The `radar` command-line tool.

Local-first entrypoint for background work. `radar ingest <file-or-url>` runs the
exact same ingestion path as the HTTP endpoint. `radar eval` arrives in M3.
"""

from pathlib import Path
from typing import Annotated

import httpx
import typer
from sqlalchemy import select

from radar import __version__

app = typer.Typer(help="AI Research Radar command-line tool.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """AI Research Radar command-line tool."""
    # A callback keeps subcommand-style invocation (`radar version`) even while
    # few commands exist.


@app.command()
def version() -> None:
    """Print the installed radar version."""
    typer.echo(__version__)


@app.command()
def ingest(source: str) -> None:
    """Ingest a PDF from a local file path or an http(s) URL."""
    # Import inside the command so `radar version` stays fast and DB-free.
    from radar.db.session import SessionLocal
    from radar.ingest.service import ingest_pdf

    if source.startswith(("http://", "https://")):
        typer.echo(f"Downloading {source} ...")
        resp = httpx.get(source, follow_redirects=True, timeout=30.0)
        resp.raise_for_status()
        data = resp.content
        label = source
    else:
        path = Path(source).expanduser()
        if not path.is_file():
            raise typer.BadParameter(f"No such file: {path}")
        data = path.read_bytes()
        label = path.name

    with SessionLocal() as session:
        result = ingest_pdf(session, data, source=label)

    doc = result.document
    verb = "Ingested" if result.created else "Already present"
    typer.echo(f"{verb}: #{doc.id} — {doc.title!r} ({doc.page_count} pages)")


@app.command()
def index(
    document_id: int | None = typer.Argument(
        None, help="Document id to index. Omit to index every document."
    ),
    replace: bool = typer.Option(
        False, "--replace", help="Re-embed from scratch (use after switching models)."
    ),
) -> None:
    """Chunk and embed a document so it can be searched.

    The first run downloads the local embedding model (~130 MB), then caches it.
    """
    from radar.db.models import Document
    from radar.db.session import SessionLocal
    from radar.embed import get_embedder
    from radar.index.service import index_document

    embedder = get_embedder()
    with SessionLocal() as session:
        if document_id is None:
            ids = list(session.scalars(select(Document.id).order_by(Document.id)))
        else:
            ids = [document_id]

        for doc_id in ids:
            document = session.get(Document, doc_id)
            if document is None:
                typer.echo(f"#{doc_id}: not found, skipping")
                continue
            result = index_document(session, document, embedder, replace=replace)
            verb = "Indexed" if result.created else "Already indexed"
            typer.echo(f"{verb}: #{doc_id} — {result.chunk_count} chunks")


@app.command()
def search(
    document_id: int,
    query: str,
    k: int = typer.Option(5, help="How many passages to return."),
) -> None:
    """Search a document for the passages closest to QUERY."""
    from radar.db.models import Document
    from radar.db.session import SessionLocal
    from radar.embed import get_embedder
    from radar.index.service import ensure_document_indexed
    from radar.search.service import search_document

    embedder = get_embedder()
    with SessionLocal() as session:
        document = session.get(Document, document_id)
        if document is None:
            raise typer.BadParameter(f"No document #{document_id}")
        ensure_document_indexed(session, document, embedder)
        hits = search_document(session, document_id, query, embedder, k=k)

    for rank, hit in enumerate(hits, start=1):
        preview = " ".join(hit.text.split())[:140]
        typer.echo(f"{rank}. p.{hit.page_number}  score={hit.score:.3f}  {preview}")


@app.command()
def chat(
    document_id: int,
    question: str,
    k: int = typer.Option(6, help="How many passages to ground the answer in."),
) -> None:
    """Ask a grounded question about a document (needs ANTHROPIC_API_KEY)."""
    from radar.chat.service import answer_question
    from radar.db.models import Document
    from radar.db.session import SessionLocal
    from radar.embed import get_embedder
    from radar.llm import get_chat_model

    embedder = get_embedder()
    chat_model = get_chat_model()
    with SessionLocal() as session:
        document = session.get(Document, document_id)
        if document is None:
            raise typer.BadParameter(f"No document #{document_id}")
        result = answer_question(session, document, question, embedder, chat_model, k=k)

    answer = result.answer
    typer.echo(f"\n{answer.text}\n")
    if answer.citations:
        typer.echo("Citations:")
        for c in answer.citations:
            typer.echo(f"  p.{c.page_number}: “{' '.join(c.quoted_text.split())[:90]}”")
    typer.echo(
        f"\n[{answer.model_name}] {answer.usage.input_tokens}+{answer.usage.output_tokens} tok "
        f"· ${answer.cost_usd:.4f} · {answer.latency_ms} ms · trace #{result.trace_id}"
    )


@app.command(name="search-eval")
def search_eval(
    k: int = typer.Option(5, help="Top-k results the right page must appear in."),
    threshold: int = typer.Option(16, help="Minimum passing questions (checkpoint)."),
    path: Annotated[Path | None, typer.Option(help="Golden-set YAML (defaults to evals/).")] = None,
) -> None:
    """Run the M2 search eval: is the right page in the top-k for the golden set?"""
    from radar.db.session import SessionLocal
    from radar.embed import get_embedder
    from radar.eval import format_report, load_questions, run_search_eval

    questions = load_questions(path)
    embedder = get_embedder()
    with SessionLocal() as session:
        report = run_search_eval(session, embedder, questions, k=k)

    typer.echo(format_report(report))
    if report.passed < threshold:
        typer.echo(f"\nBelow checkpoint: {report.passed} < {threshold}.")
        raise typer.Exit(code=1)
    typer.echo(f"\nCheckpoint met: {report.passed} ≥ {threshold}. ✓")


@app.command(name="chat-eval")
def chat_eval(
    path: Annotated[Path | None, typer.Option(help="Golden-set YAML (defaults to evals/).")] = None,
    min_accuracy: float = typer.Option(0.9, help="Minimum citation accuracy to pass."),
    min_declines: int = typer.Option(4, help="Minimum correct declines (of 5) to pass."),
) -> None:
    """Run the M3 chat eval: citation accuracy, decline rate, and cost/question."""
    from radar.db.session import SessionLocal
    from radar.embed import get_embedder
    from radar.eval.chat_eval import format_chat_report, load_chat_questions, run_chat_eval
    from radar.llm import get_chat_model

    questions = load_chat_questions(path)
    embedder = get_embedder()
    chat_model = get_chat_model()
    with SessionLocal() as session:
        report = run_chat_eval(session, embedder, chat_model, questions)

    typer.echo(format_chat_report(report))
    passed = report.citation_accuracy >= min_accuracy and report.declines_correct >= min_declines
    if not passed:
        typer.echo("\nBelow checkpoint.")
        raise typer.Exit(code=1)
    typer.echo("\nCheckpoint met. ✓")


if __name__ == "__main__":
    app()
