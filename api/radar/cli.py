"""The `radar` command-line tool.

Local-first entrypoint for background work. `radar ingest <file-or-url>` runs the
exact same ingestion path as the HTTP endpoint. `radar eval` arrives in M3.
"""

from pathlib import Path

import httpx
import typer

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


if __name__ == "__main__":
    app()
