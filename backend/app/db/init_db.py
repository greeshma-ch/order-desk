"""backend/app/db/init_db.py

Initializes database schema, applies any missing column migrations,
and seeds minimal business and customer records for out-of-the-box reliability.
"""

import logging

from backend.app.db.base import Base
from backend.app.db.models import Business, Customer
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def init_db(engine) -> None:
    """Synchronizes database schema and default seeds for fresh or existing databases."""
    # 1. Ensure all defined tables exist
    Base.metadata.create_all(bind=engine)

    # 2. Check and apply lightweight column migrations for existing databases
    inspector = inspect(engine)
    if "orders" in inspector.get_table_names():
        columns = [c["name"] for c in inspector.get_columns("orders")]
        if "tracking_token" not in columns:
            logger.info("Migrating schema: adding tracking_token column to orders table")
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE orders ADD COLUMN tracking_token VARCHAR(255)"))

    # 3. Seed default Business and Customer if not present
    with Session(engine) as db:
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
