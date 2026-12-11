"""backend/app/api/simulator.py

Simulator channel API for text order intake and multi-turn dialogue simulation.
"""

import json
from typing import Any

from backend.app.db.models import MenuItem
from backend.app.db.session import get_db
from backend.app.engine.dialogue import process_customer_message
from backend.app.engine.outbox import get_order_voice_urls
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter()


class SimulatorSendRequest(BaseModel):
    business_id: int = 1
    customer_id: int = 1
    text: str
    lang_pref: str = "hinglish"
    provider_msg_id: str | None = None


class SimulatorSendResponse(BaseModel):
    reply_text: str
    lang: str
    order_id: int | None = None
    state: str
    order_status: str | None = None
    summary: str | None = None
    missing_slot: str | None = None
    clarification_count: int | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str] = []


def get_business_menu(db: Session, business_id: int) -> list[dict[str, Any]]:
    """Loads menu items from database or returns default seed catalog."""
    rows = db.execute(select(MenuItem).where(MenuItem.business_id == business_id)).scalars().all()

    if rows:
        menu = []
        for r in rows:
            aliases = [r.name.lower()]
            if r.aliases_json:
                try:
                    parsed = json.loads(r.aliases_json)
                    if isinstance(parsed, list):
                        aliases.extend([str(x).lower() for x in parsed])
                    elif isinstance(parsed, dict):
                        for k, v in parsed.items():
                            if isinstance(v, list):
                                aliases.extend([str(x).lower() for x in v])
                            elif isinstance(v, str):
                                aliases.append(str(v).lower())
                except Exception:
                    pass
            menu.append(
                {
                    "name": r.name,
                    "category": r.category,
                    "aliases": list(dict.fromkeys(aliases)),
                    "unit": r.unit,
                    "variants": [],
                }
            )
        return menu

    # Default catalog
    return [
        {
            "name": "Chocolate Cake",
            "category": "bakery",
            "aliases": ["chocolate cake", "choc cake", "chocolate", "cake", "চকলেট কেক"],
            "unit": "kg",
            "variants": ["chocolate", "eggless", "truffle"],
        },
        {
            "name": "Vanilla Cake",
            "category": "bakery",
            "aliases": ["vanilla cake", "vanilla", "वनीला केक", "cake"],
            "unit": "kg",
            "variants": ["vanilla", "eggless"],
        },
        {
            "name": "Pastry",
            "category": "bakery",
            "aliases": ["pastry", "pastries", "पेस्ट्री"],
            "unit": "piece",
            "variants": ["chocolate", "pineapple"],
        },
        {
            "name": "Paneer Butter Masala",
            "category": "kitchen",
            "aliases": ["paneer butter masala", "paneer butter", "paneer"],
            "unit": "plate",
            "variants": [],
        },
        {
            "name": "Butter Chicken",
            "category": "kitchen",
            "aliases": ["butter chicken"],
            "unit": "plate",
            "variants": [],
        },
        {
            "name": "Roti",
            "category": "kitchen",
            "aliases": ["roti", "rotis", "chapati", "रोटी"],
            "unit": "piece",
            "variants": [],
        },
        {
            "name": "Butter Naan",
            "category": "kitchen",
            "aliases": ["butter naan", "naan", "बटर नान"],
            "unit": "piece",
            "variants": [],
        },
        {
            "name": "Momo",
            "category": "kitchen",
            "aliases": ["momo", "momos", "মোমো"],
            "unit": "plate",
            "variants": ["veg", "chicken"],
        },
        {
            "name": "Cold Drink",
            "category": "beverages",
            "aliases": ["cold drink", "coke"],
            "unit": "piece",
            "variants": [],
        },
    ]


@router.post("/simulator/send", response_model=SimulatorSendResponse)
def simulator_send(
    req: SimulatorSendRequest,
    db: Session = Depends(get_db),
):
    menu = get_business_menu(db, req.business_id)
    res = process_customer_message(
        db=db,
        business_id=req.business_id,
        customer_id=req.customer_id,
        text=req.text,
        menu=menu,
        lang_pref=req.lang_pref,
        provider_msg_id=req.provider_msg_id,
    )
    order_id = res.get("order_id")
    tracking_token = res.get("tracking_token")
    tracking_url = f"/api/track/{tracking_token}" if tracking_token else None
    voice_urls = get_order_voice_urls(db, order_id) if order_id else []
    return SimulatorSendResponse(
        reply_text=res["reply_text"],
        lang=res["lang"],
        order_id=order_id,
        state=res.get("state", "COLLECTING"),
        order_status=res.get("order_status"),
        summary=res.get("summary"),
        missing_slot=res.get("missing_slot"),
        clarification_count=res.get("clarification_count"),
        tracking_token=tracking_token,
        tracking_url=tracking_url,
        voice_message_urls=voice_urls,
    )
