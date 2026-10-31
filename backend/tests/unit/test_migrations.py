from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command


@pytest.mark.unit
def test_alembic_migrations_up_and_down(tmp_path: Path):
    test_db_file = tmp_path / "test_migration.db"
    backend_dir = Path(__file__).resolve().parents[2]
    ini_path = backend_dir / "alembic.ini"

    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{test_db_file}")

    # Upgrade to head
    command.upgrade(cfg, "head")
    assert test_db_file.exists()

    # Downgrade to base
    command.downgrade(cfg, "base")

    # Re-upgrade to head
    command.upgrade(cfg, "head")
