"""backend/app/engine/tracking.py

HMAC-signed expiring tracking tokens for customer order status links.
Token format: base64url(order_id:expiration_timestamp:hmac_signature)
"""

import base64
import hashlib
import hmac
import time

from fastapi import HTTPException


def mint_tracking_token(order_id: int, secret: str, expires_in_hours: int = 48) -> str:
    """Mints an HMAC-SHA256 signed tracking token with expiration."""
    exp = int(time.time()) + (expires_in_hours * 3600)
    payload = f"{order_id}:{exp}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    raw = f"{payload}:{sig}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def verify_tracking_token(token: str, secret: str) -> int:
    """Verifies HMAC signature and expiration of tracking token.

    Returns the order_id if valid, raises HTTPException otherwise.
    """
    if not token or not isinstance(token, str):
        raise HTTPException(status_code=400, detail="Invalid tracking token")

    # Add back base64 padding if stripped
    rem = len(token) % 4
    padded = token + ("=" * (4 - rem)) if rem else token

    try:
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        parts = decoded.split(":")
        if len(parts) != 3:
            raise ValueError("Malformed token parts")
        order_id_str, exp_str, sig = parts
        order_id = int(order_id_str)
        exp = int(exp_str)
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed tracking token")

    payload = f"{order_id}:{exp}"
    expected_sig = hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()[:32]

    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=401, detail="Invalid tracking token signature")

    if exp < int(time.time()):
        raise HTTPException(status_code=410, detail="Tracking token has expired")

    return order_id
