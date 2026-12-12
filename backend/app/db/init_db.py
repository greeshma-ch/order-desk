"""backend/app/db/init_db.py

Initializes database schema via Alembic (dialect-safe), and idempotently
seeds minimal business, customer, and menu records for out-of-the-box reliability.
"""

import json
import logging
from pathlib import Path

from backend.app.db.base import Base
from backend.app.db.models import Business, Customer, MenuItem
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def _log_step(msg: str, *args: object) -> None:
    """Logs init_db steps to module logger and uvicorn logger when running under Uvicorn."""
    logger.info(msg, *args)
    uv_logger = logging.getLogger("uvicorn")
    if uv_logger.handlers:
        uv_logger.info(msg, *args)


def _run_alembic_upgrade(engine) -> bool:
    """Attempts to run `alembic upgrade head` using the given engine."""
    url_str = engine.url.render_as_string(hide_password=False)
    if ":memory:" in url_str:
        return False

    alembic_ini = Path(__file__).resolve().parents[2] / "alembic.ini"
    if not alembic_ini.exists():
        return False

    try:
        from alembic.config import Config

        from alembic import command

        cfg = Config(str(alembic_ini))
        cfg.attributes["configure_logger"] = False
        # Escape '%' for ConfigParser interpolation while passing the active connection
        cfg.set_main_option("sqlalchemy.url", url_str.replace("%", "%%"))
        with engine.connect() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
        return True
    except Exception as exc:
        logger.warning("Alembic upgrade head skipped/failed (%s); falling back to create_all", exc)
        return False


def _sync_postgres_sequence(db: Session, table_name: str, pk_col: str = "id") -> None:
    """Advances PostgreSQL serial/identity sequence after explicit-ID seed inserts."""
    db.execute(
        text(
            f"SELECT setval(pg_get_serial_sequence('{table_name}', '{pk_col}'), "
            f"COALESCE((SELECT MAX({pk_col}) FROM {table_name}), 1), true)"
        )
    )


def init_db(engine) -> None:
    """Synchronizes database schema and default seeds for fresh or existing databases."""
    dialect_name = engine.dialect.name
    _log_step("init_db: starting schema initialization (dialect=%s)", dialect_name)

    # 1. Prefer Alembic upgrade head for persistent databases; fall back to create_all
    _log_step("init_db: running alembic upgrade head")
    if not _run_alembic_upgrade(engine):
        _log_step("init_db: running Base.metadata.create_all fallback")
        Base.metadata.create_all(bind=engine)
    _log_step("init_db: schema migration step complete")

    # 2. SQLite-only legacy fallback for pre-migration dev.db files
    if dialect_name == "sqlite":
        inspector = inspect(engine)
        if "orders" in inspector.get_table_names():
            columns = [c["name"] for c in inspector.get_columns("orders")]
            if "tracking_token" not in columns:
                _log_step("init_db: migrating SQLite schema (adding orders.tracking_token)")
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE orders ADD COLUMN tracking_token VARCHAR(255)"))

    # 3. Idempotently seed default Business, Customer, and MenuItems
    _log_step("init_db: seeding default business, customer, and menu items")
    with Session(engine) as db:
        seeded_explicit_ids = False

        biz = db.get(Business, 1)
        if not biz:
            biz = Business(
                id=1,
                name="Order Desk Bakery",
                type="bakery",
                tz="Asia/Kolkata",
                config_json="{}",
                auto_send_json="{}",
            )
            db.add(biz)
            db.commit()
            seeded_explicit_ids = True

        cust = db.get(Customer, 1)
        if not cust:
            cust = Customer(
                id=1,
                business_id=1,
                wa_id_enc_or_hash="cust_default",
                display_name="Customer",
                lang_pref="hinglish",
            )
            db.add(cust)
            db.commit()
            seeded_explicit_ids = True

        if dialect_name == "postgresql" and seeded_explicit_ids:
            _log_step("init_db: syncing PostgreSQL sequences")
            _sync_postgres_sequence(db, "businesses")
            _sync_postgres_sequence(db, "customers")
            db.commit()

        # 4. Seed default bakery menu items if missing (idempotent)
        existing_items = (
            db.execute(select(MenuItem).where(MenuItem.business_id == 1)).scalars().all()
        )
        existing_names = {item.name.lower() for item in existing_items}
        if "chocolate cake" not in existing_names:
            db.add(
                MenuItem(
                    business_id=1,
                    name="Chocolate Cake",
                    category="bakery",
                    unit="kg",
                    aliases_json=json.dumps(
                        ["chocolate cake", "choc cake", "chocolate", "cake", "চকলেট কেক"]
                    ),
                    variants_json=json.dumps(["chocolate", "eggless", "truffle"]),
                    prep_minutes=60,
                    available=True,
                )
            )
        if "vanilla cake" not in existing_names:
            db.add(
                MenuItem(
                    business_id=1,
                    name="Vanilla Cake",
                    category="bakery",
                    unit="kg",
                    aliases_json=json.dumps(["vanilla cake", "vanilla", "वनीला केक", "cake"]),
                    variants_json=json.dumps(["vanilla", "eggless"]),
                    prep_minutes=60,
                    available=True,
                )
            )
        db.commit()
    _log_step("init_db: completed successfully")
