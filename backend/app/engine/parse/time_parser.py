"""backend/app/engine/parse/time_parser.py

Deterministic relative date and time parsing in Asia/Kolkata timezone.
"""

import re
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from backend.app.engine.lexicon_loader import get_lexicon
from backend.app.engine.normalizer import normalize_text

IST = ZoneInfo("Asia/Kolkata")


def parse_datetime(text: str, base_now: datetime | None = None) -> dict[str, Any]:
    """Extracts target delivery/pickup date and time from utterance.

    Returns dict containing:
      - 'target_datetime': datetime | None (in Asia/Kolkata)
      - 'date_offset_days': int | None
      - 'hour': int | None
      - 'minute': int | None
      - 'period': str | None
    """
    if base_now is None:
        base_now = datetime.now(IST)
    elif base_now.tzinfo is None:
        base_now = base_now.replace(tzinfo=IST)
    else:
        base_now = base_now.astimezone(IST)

    lex = get_lexicon()
    s = normalize_text(text)
    words = s.split()

    target_date = None
    date_offset = None

    # 1. Detect relative day (sort by length descending to match 'day after tomorrow' before 'tomorrow')
    all_days = []
    for day_canonical, day_info in lex.days.items():
        for alias in day_info.get("aliases", []):
            all_days.append((alias, day_info.get("offset_days", 0)))
    all_days.sort(key=lambda x: len(x[0]), reverse=True)

    for alias, offset in all_days:
        pattern = r"(?:^|\s)" + re.escape(alias) + r"(?:\s|$)"
        if re.search(pattern, s, re.IGNORECASE):
            date_offset = offset
            target_date = base_now.date() + timedelta(days=offset)
            break

    # 2. Detect period (morning, afternoon, evening, night)
    detected_period = None
    is_pm = False
    for period_name, p_info in lex.periods.items():
        for alias in p_info.get("aliases", []):
            pattern = r"(?:^|\s)" + re.escape(alias) + r"(?:\s|$)"
            if re.search(pattern, s, re.IGNORECASE):
                detected_period = period_name
                is_pm = p_info.get("is_pm", False)
                break
        if detected_period is not None:
            break

    # 3. Detect exact time (e.g. 5:00, 17:00, 5 pm, 5 baje, পাঁচটায়, 2টায়)
    hour: int | None = None
    minute: int = 0

    # Pattern A: '5:00' or '17:30'
    m_colon = re.search(r"\b(\d{1,2}):(\d{2})\b", s)
    if m_colon:
        h = int(m_colon.group(1))
        m = int(m_colon.group(2))
        if 0 <= h <= 23 and 0 <= m <= 59:
            hour = h
            minute = m

    # Pattern B: '5 pm', '11 am', '5 baje', '5টায়', '2টায়'
    if hour is None:
        # Check digit followed by am/pm/baje/টায়/টা
        m_marker = re.search(
            r"\b(\d{1,2})\s*(?:pm|am|baje|o'clock|oclock|बजे|টায়|টা)\b", s, re.IGNORECASE
        )
        if m_marker:
            cand_h = int(m_marker.group(1))
            if 0 <= cand_h <= 23:
                hour = cand_h
                if "pm" in m_marker.group(0).lower() and hour < 12:
                    hour += 12
                elif "am" in m_marker.group(0).lower() and hour == 12:
                    hour = 0

    # Pattern C: Word numbers followed by hour markers (e.g. 'paanch baje', 'gyarah baje', 'five pm')
    if hour is None:
        for i, w in enumerate(words):
            if w in lex.hour_markers and i > 0:
                prev = words[i - 1]
                cand_val = None
                if prev in lex.numbers:
                    cand_val = lex.numbers[prev]
                else:
                    try:
                        cand_val = int(prev)
                    except ValueError:
                        pass
                if cand_val is not None and 0 <= cand_val <= 23:
                    hour = cand_val
                    break

    # Adjust hour using detected period
    if hour is not None:
        if is_pm and hour < 12:
            hour += 12
        elif detected_period == "morning" and hour == 12:
            hour = 0
        elif detected_period is None and 1 <= hour <= 6:
            # Tier-3 bakery order default: 1-6 without period or am is usually afternoon/evening
            hour += 12

    # Final validation on hour and minute
    if hour is not None and not (0 <= hour <= 23):
        hour = None
    if not (0 <= minute <= 59):
        minute = 0

    target_dt = None
    if target_date is not None or hour is not None:
        d = target_date if target_date is not None else base_now.date()
        h = (
            hour
            if hour is not None
            else (
                17 if detected_period == "evening" else 14 if detected_period == "afternoon" else 10
            )
        )
        try:
            target_dt = datetime(d.year, d.month, d.day, h, minute, 0, tzinfo=IST)
        except (ValueError, OverflowError):
            target_dt = None

    return {
        "target_datetime": target_dt,
        "date_offset_days": date_offset,
        "hour": hour,
        "minute": minute,
        "period": detected_period,
    }
