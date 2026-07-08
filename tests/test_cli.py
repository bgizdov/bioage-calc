import pytest
import os
from click.testing import CliRunner
from phenoage_calc.cli import main


@pytest.fixture(autouse=True)
def setup_cli(monkeypatch):
    from phenoage_calc import db as db_module
    monkeypatch.setattr(db_module, "DB_PATH", "test_cli.db")
    if os.path.exists("test_cli.db"):
        os.remove("test_cli.db")
    db_module.init_db()
    yield
    if os.path.exists("test_cli.db"):
        os.remove("test_cli.db")


def test_info_command():
    runner = CliRunner()
    result = runner.invoke(main, ["info"])
    assert result.exit_code == 0
    assert "PhenoAge" in result.output


def test_serve_command():
    runner = CliRunner()
    result = runner.invoke(main, ["serve", "--help"])
    assert result.exit_code == 0
