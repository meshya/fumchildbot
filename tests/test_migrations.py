from pathlib import Path

from alembic.config import Config

from alembic import command


def test_alembic_upgrade_check_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    """Verify Alembic migrations upgrade cleanly, match models, and downgrade cleanly."""
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite+aiosqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    repo_root = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(repo_root / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    command.check(alembic_cfg)
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
    command.check(alembic_cfg)
