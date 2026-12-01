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


@app.command(name="think-eval")
def think_eval(
    min_f1: float = typer.Option(0.8, help="Minimum move-tag F1 to pass."),
    min_mode_rate: float = typer.Option(0.9, help="Minimum mode pass-rate to pass."),
) -> None:
    """Run the M6 Think evals: move-tag accuracy + per-mode grounding/structure."""
    from radar.db.session import SessionLocal
    from radar.eval.think_eval import (
        format_move_report,
        format_think_report,
        load_move_cases,
        load_think_cases,
        run_move_eval,
        run_think_eval,
    )
    from radar.think import get_think_engine

    engine = get_think_engine()

    passages, move_cases = load_move_cases()
    move_report = run_move_eval(engine, passages, move_cases)
    typer.echo("Move-tag eval")
    typer.echo(format_move_report(move_report))

    with SessionLocal() as session:
        think_report = run_think_eval(session, engine, load_think_cases())
    typer.echo("\nMode eval")
    typer.echo(format_think_report(think_report))

    passed = (
        move_report.f1 >= min_f1
        and move_report.all_quoted
        and think_report.pass_rate >= min_mode_rate
    )
    if not passed:
        typer.echo("\nBelow checkpoint.")
        raise typer.Exit(code=1)
    typer.echo("\nCheckpoint met. ✓")


@app.command()
def tag(
    document_id: int | None = typer.Argument(
        None, help="Document id to tag. Omit to tag all untagged documents."
    ),
    retag: bool = typer.Option(False, "--retag", help="Also re-tag already-tagged documents."),
) -> None:
    """Summarise and tag documents with the cheap model (needs ANTHROPIC_API_KEY)."""
    from radar.db.models import Document
    from radar.db.session import SessionLocal
    from radar.tag import get_tagger
    from radar.tag.service import tag_document

    tagger = get_tagger()
    with SessionLocal() as session:
        if document_id is not None:
            ids = [document_id]
        else:
            stmt = select(Document.id).order_by(Document.id)
            if not retag:
                stmt = stmt.where(Document.tags.is_(None))
            ids = list(session.scalars(stmt))

        for doc_id in ids:
            document = session.get(Document, doc_id)
            if document is None:
                continue
            tag_document(session, document, tagger)
            typer.echo(f"Tagged #{doc_id}: {document.title!r} → {document.tags}")
    typer.echo(f"Done — {len(ids)} document(s).")


@app.command()
def remove(document_id: int) -> None:
    """Remove a document from the library (returns any inbox item to pending)."""
    from radar.db.models import Document
    from radar.db.session import SessionLocal
    from radar.library import remove_document

    with SessionLocal() as session:
        doc = session.get(Document, document_id)
        if doc is None:
            raise typer.BadParameter(f"No document #{document_id}")
        title = doc.title
        remove_document(session, doc)
        typer.echo(f"Removed document #{document_id} — {title!r}")


source_app = typer.Typer(help="Manage curated sources (M5).", no_args_is_help=True)
app.add_typer(source_app, name="source")


@source_app.command("add")
def source_add(
    kind: str = typer.Argument(help="rss | arxiv | url"),
    config: str = typer.Argument(help="feed URL, arxiv query (e.g. cat:cs.CL), or page URL"),
    name: str = typer.Option("", help="A label for the source."),
    include: str = typer.Option("", help="Comma-separated keywords to require."),
    exclude: str = typer.Option("", help="Comma-separated keywords to exclude."),
) -> None:
    """Subscribe to a source. Nothing ingests until you poll and admit."""
    from radar.db.models import Source
    from radar.db.session import SessionLocal

    if kind not in {"rss", "arxiv", "url"}:
        raise typer.BadParameter("kind must be rss, arxiv, or url")
    with SessionLocal() as session:
        source = Source(
            name=name or config,
            kind=kind,
            config=config,
            enabled=True,
            include_keywords=include or None,
            exclude_keywords=exclude or None,
        )
        session.add(source)
        session.commit()
        typer.echo(f"Added source #{source.id}: {source.name} ({kind})")


@source_app.command("list")
def source_list() -> None:
    """List curated sources."""
    from radar.db.models import Source
    from radar.db.session import SessionLocal

    with SessionLocal() as session:
        sources = session.scalars(select(Source).order_by(Source.id)).all()
        if not sources:
            typer.echo("No sources yet. Add one with `radar source add`.")
            return
        for s in sources:
            flag = "on" if s.enabled else "off"
            typer.echo(f"#{s.id} [{flag}] {s.kind}: {s.name} — {s.config}")


@app.command()
def poll() -> None:
    """Check all enabled sources for new items (into the review inbox)."""
    from radar.db.session import SessionLocal
    from radar.sources import poll_all

    with SessionLocal() as session:
        results = poll_all(session)
    total = sum(r.new_items for r in results)
    typer.echo(f"Polled {len(results)} sources — {total} new item(s) queued for review.")
    for r in results:
        if r.error:
            typer.echo(f"  ! {r.name}: {r.error}")


@app.command()
def inbox() -> None:
    """List pending items awaiting your review."""
    from radar.db.session import SessionLocal
    from radar.inbox import pending_items

    with SessionLocal() as session:
        items = pending_items(session)
        if not items:
            typer.echo("Inbox empty. Run `radar poll` to check your sources.")
            return
        for it in items:
            typer.echo(f"#{it.id} [{it.kind}] {it.title or it.external_url}")
            typer.echo(f"      {it.external_url}")


@app.command()
def admit(item_id: int) -> None:
    """Ingest a pending inbox item into the library."""
    from radar.db.models import InboxItem
    from radar.db.session import SessionLocal
    from radar.inbox import admit_item

    with SessionLocal() as session:
        item = session.get(InboxItem, item_id)
        if item is None:
            raise typer.BadParameter(f"No inbox item #{item_id}")
        typer.echo(f"Fetching {item.external_url} …")
        doc = admit_item(session, item)
        typer.echo(f"Admitted: document #{doc.id} — {doc.title!r} ({doc.page_count} pages)")


@app.command()
def skip(item_id: int) -> None:
    """Skip a pending inbox item (it won't show up again)."""
    from radar.db.models import InboxItem
    from radar.db.session import SessionLocal
    from radar.inbox import skip_item

    with SessionLocal() as session:
        item = session.get(InboxItem, item_id)
        if item is None:
            raise typer.BadParameter(f"No inbox item #{item_id}")
        skip_item(session, item)
        typer.echo(f"Skipped #{item_id}.")


if __name__ == "__main__":
    app()
