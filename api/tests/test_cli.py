"""The CLI wiring is proven by `radar version`."""

from typer.testing import CliRunner

from radar import __version__
from radar.cli import app

runner = CliRunner()


def test_version_command() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
