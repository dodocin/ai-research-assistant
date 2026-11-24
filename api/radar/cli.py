"""The `radar` command-line tool.

Local-first entrypoint for background work. Commands fill in over the
milestones: `radar ingest <file-or-url>` (M1/M5) and `radar eval` (M3).
For now it carries a `version` command so the wiring is proven end to end.
"""

import typer

from radar import __version__

app = typer.Typer(help="AI Research Radar command-line tool.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """AI Research Radar command-line tool."""
    # A callback keeps subcommand-style invocation (`radar version`) even while
    # only one command exists; `ingest` and `eval` join it in later milestones.


@app.command()
def version() -> None:
    """Print the installed radar version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
