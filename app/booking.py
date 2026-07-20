from __future__ import annotations

import json
from datetime import datetime, timedelta

from twilio.rest import Client as TwilioClient

from app.config import (
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_PHONE_NUMBER,
    GOOGLE_CALENDAR_ID,
    GOOGLE_SERVICE_ACCOUNT_JSON,
    OWNER_CELL_NUMBER,
    BUSINESS_NAME,
)

_twilio = (
    TwilioClient(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN
    else None
)


def _get_calendar_service():
    if not GOOGLE_SERVICE_ACCOUNT_JSON or not GOOGLE_CALENDAR_ID:
        return None
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    info = json.loads(GOOGLE_SERVICE_ACCOUNT_JSON)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    return build("calendar", "v3", credentials=creds)


def create_booking(name: str, phone: str, reason: str, preferred_time: str, urgent: bool = False) -> str:
    """Creates a calendar event (if configured) and sends SMS confirmations. Returns a status string."""
    start = datetime.utcnow() + timedelta(hours=2)  # placeholder slot; refine parsing preferred_time later
    end = start + timedelta(hours=1)

    service = _get_calendar_service()
    if service is not None:
        event = {
            "summary": f"{BUSINESS_NAME}: {name} - {reason}",
            "description": f"Booked via AI receptionist.\nPhone: {phone}\nRequested time: {preferred_time}",
            "start": {"dateTime": start.isoformat() + "Z"},
            "end": {"dateTime": end.isoformat() + "Z"},
        }
        service.events().insert(calendarId=GOOGLE_CALENDAR_ID, body=event).execute()

    if _twilio is not None and TWILIO_PHONE_NUMBER:
        if phone:
            _twilio.messages.create(
                to=phone,
                from_=TWILIO_PHONE_NUMBER,
                body=(
                    f"{BUSINESS_NAME}: thanks {name}, we've got you down for '{reason}' "
                    f"around {preferred_time}. We'll confirm the exact time shortly."
                ),
            )
        if urgent and OWNER_CELL_NUMBER:
            _twilio.messages.create(
                to=OWNER_CELL_NUMBER,
                from_=TWILIO_PHONE_NUMBER,
                body=(
                    f"URGENT call booked: {name} ({phone}) - {reason}. "
                    f"Requested time: {preferred_time}"
                ),
            )

    return "booked"
